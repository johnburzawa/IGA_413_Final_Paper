"""
perf_test.py — can this Mac run the two models at a sustainable speed?
======================================================================

Sends a few real filings to each model, times them, and estimates how long
the full runs would take. It saves NO coding results: it only measures.

For each model it reports:
  - seconds per filing (and how long the first load from disk took)
  - reading and writing speed, in tokens per second
  - how much of the model sits on the graphics chip (GPU). 100% is best;
    less means part of it runs on the slower main processor.
  - whether the answer came back as valid JSON
  - swap used: if this grows a lot, the Mac is short of memory
  - estimated time for the 65-filing sample and the ~1,190 short filings
    in the full docket

The test filings are chosen to cover the range: the shortest, a typical
one, and the longest that the models will be asked to code.

How to run (with "ollama serve" running and both models pulled):
    python3 perf_test.py
    python3 perf_test.py --models phi4      # test just one model
"""

import argparse
import json
import subprocess
import time
import urllib.request

import qual_coding as qc  # reuse the same prompt, so the test is realistic

MODELS = ["phi4"]   # local models only (the main run now uses the Claude API)
SAMPLE_FILINGS = 65                # short filings in the familiarization sample
DOCKET_FILINGS = 1190              # short filings in the full docket (approx.)


def ollama(path: str, body: dict | None = None) -> dict:
    """Call the local Ollama server and return its JSON reply."""
    url = qc.OLLAMA_URL.replace("/api/chat", path)
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as resp:
        return json.loads(resp.read())


def swap_used_mb() -> float:
    """How much swap macOS is using right now, in MB."""
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"],
                         capture_output=True, text=True).stdout
    # Looks like: "total = 2048.00M  used = 512.25M  free = ..."
    return float(out.split("used = ")[1].split("M")[0])


def pick_test_filings(sample):
    """The shortest, the median and the longest filing the models will code."""
    lengths = sample["Text"].astype(str).str.len()
    eligible = sample[lengths <= qc.MAX_TEXT_CHARS].assign(
        chars=lengths).sort_values("chars")
    picks = [eligible.iloc[0], eligible.iloc[len(eligible) // 2], eligible.iloc[-1]]
    return picks


def test_model(model: str, filings, codebook) -> None:
    effort = f" (reasoning: {qc.REASONING_EFFORT})" if model.startswith("gpt-oss") else ""
    print(f"\n=== {model}{effort} ===")
    swap_before = swap_used_mb()
    seconds = []

    for i, filing in enumerate(filings):
        prompt = qc.build_prompt(filing, codebook)
        start = time.time()
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192},
        }
        if model.startswith("gpt-oss"):            # same setting as the real run
            body["think"] = qc.REASONING_EFFORT
        reply = ollama("/api/chat", body)
        wall = time.time() - start

        # Ollama reports its timings in nanoseconds.
        load_s = reply.get("load_duration", 0) / 1e9
        read_tps = reply["prompt_eval_count"] / (reply["prompt_eval_duration"] / 1e9)
        write_tps = reply["eval_count"] / (reply["eval_duration"] / 1e9)
        try:
            json.loads(reply["message"]["content"])
            valid = "yes"
        except json.JSONDecodeError:
            valid = "NO"

        print(f"  {filing['Sample ID']} ({len(str(filing['Text'])):>6,} chars): "
              f"{wall:6.1f} s  (of which loading {load_s:4.1f} s) | "
              f"read {read_tps:5.0f} tok/s, wrote {reply['eval_count']} tokens "
              f"at {write_tps:4.1f} tok/s | valid JSON: {valid}")
        # Leave out the first filing's one-time loading cost from the average.
        seconds.append(wall - load_s if i == 0 else wall)

    # How much of the model is on the GPU?
    for running in ollama("/api/ps").get("models", []):
        if running["name"].startswith(model):
            share = running["size_vram"] / running["size"]
            print(f"  On GPU: {share:.0%} of {running['size'] / 1e9:.1f} GB")

    per_filing = sum(seconds) / len(seconds)
    print(f"  Swap growth during test: {swap_used_mb() - swap_before:+.0f} MB")
    print(f"  Average: {per_filing:.0f} s per filing")
    print(f"  Estimate: sample ({SAMPLE_FILINGS}) ≈ {per_filing * SAMPLE_FILINGS / 3600:.1f} h, "
          f"full docket ({DOCKET_FILINGS:,}) ≈ {per_filing * DOCKET_FILINGS / 3600:.0f} h")

    # Unload the model so the next one has all the memory.
    ollama("/api/generate", {"model": model, "keep_alive": 0})


def main() -> None:
    parser = argparse.ArgumentParser(description="Model speed test")
    parser.add_argument("--models", nargs="+", default=MODELS)
    args = parser.parse_args()

    codebook = qc.load_codebook(qc.INPUT_WORKBOOK)
    sample = qc.load_sample(qc.INPUT_WORKBOOK)
    filings = pick_test_filings(sample)
    for model in args.models:
        test_model(model, filings, codebook)


if __name__ == "__main__":
    main()
