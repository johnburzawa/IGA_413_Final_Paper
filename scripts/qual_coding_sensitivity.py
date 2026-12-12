"""
qual_coding_sensitivity.py — SENSITIVITY CHECK: same coding, different model
============================================================================

What this script is for
-----------------------
Run the exact same coding exercise as qual_coding.py (which uses Claude
through the API), but with a second, independent open-source model that
runs locally, so we can see how much the codes depend on
which model did the coding.

To make it a fair check, ONLY the model changes. Everything else is reused
from qual_coding.py: the same codebook, the same filings, the same prompt,
the same checks, and the same long filings left for hand coding.

"Independent" means this run never sees the first model's answers: it has
its own output workbook and its own checkpoint file.

The second model: Microsoft Phi-4
---------------------------------
- Made by Microsoft (US). Released under the MIT license, a true
  open-source license.
- 14 billion parameters, about a 9 GB download. Fits in 16 GB of memory.
- Other American open models that would also work here: IBM Granite
  ("granite3.3:8b", Apache 2.0), Meta Llama ("llama3.1:8b", Meta's own
  license) or Google Gemma ("gemma3:12b", Google's own terms).

One-time setup (in Terminal, with "ollama serve" running):
    ollama pull phi4

How to run (same options as qual_coding.py):
    python3 qual_coding_sensitivity.py --dry-run
    python3 qual_coding_sensitivity.py --limit 3
    python3 qual_coding_sensitivity.py

Then compare the two runs with:
    python3 compare_coding.py
"""

import qual_coding  # the main script: all the steps live there

# ---------------------------------------------------------------------------
# The only settings that differ from the main run
# ---------------------------------------------------------------------------

# Which model to use.
qual_coding.MODEL_NAME = "phi4"

# Separate output files, so the two runs never mix.
qual_coding.OUTPUT_WORKBOOK = (
    qual_coding.RESULTS_DIR / "Familiarization_Sample_CODED_sensitivity.xlsx"
)
qual_coding.CHECKPOINT_FILE = (
    qual_coding.CHECKPOINT_DIR / "coding_checkpoint_sensitivity.jsonl"
)
# The same for a full-docket run (--docket).
qual_coding.DOCKET_OUTPUT_WORKBOOK = (
    qual_coding.RESULTS_DIR / "5-CE-146_CODED_sensitivity.xlsx"
)
qual_coding.DOCKET_CHECKPOINT_FILE = (
    qual_coding.CHECKPOINT_DIR / "coding_checkpoint_docket_sensitivity.jsonl"
)

# ---------------------------------------------------------------------------
# Run the same steps as the main script
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Sensitivity run with model: {qual_coding.MODEL_NAME}")
    qual_coding.main()
