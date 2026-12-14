"""
split_bundles.py: split the 11 "bundle" filings into one row per comment.

Eleven PSC filings are packets of many separate comments (hearing forms,
postal mail, emails, a petition). One set of codes for a whole packet would
be meaningless, so this script cuts each packet into its separate comments.
qual_coding.py --docket --bundles then codes each piece like any other filing.

How each packet is cut:
  - Hearing forms (372044, 372053-372056): every form starts with the same
    printed header ("Fill out this form and return it to the registration
    table"), so the script cuts at each header. No model needed.
  - Mail and email packets (358980, 359075, 359323, 363781, 364277): the
    letters have no consistent marker, so Claude Haiku reads each packet once
    and lists where each separate comment starts (run with --segment; uses the
    API key, about $0.05). The answers are saved in data/bundle_cuts/, so this
    is done once and the cuts can be checked and edited by hand.
  - The petition (372182): kept as ONE piece. Its text was stored in a
    shifted font encoding, which is decoded here. Signatures are not split.

Handwritten hearing forms: the scan's text-recognition output is mostly
garbled. They are NOT sent to the model (no images are uploaded); they get
"Reliable text (1/0)" = 0 and are left out of the coding.

Writes data/bundle_comments.xlsx (a new file; the docket workbook is not changed).

Usage:
    scripts/run_coding.sh --split-segment   # once: ask Haiku for letter cuts
    .venv/bin/python scripts/split_bundles.py   # build the pieces workbook
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import qual_coding as q   # paths, BUNDLES, load_docket

CUTS_DIR = q.DATA_DIR / "bundle_cuts"          # Haiku's cut lists, one JSON per packet
PIECES_WORKBOOK = q.DATA_DIR / "bundle_comments.xlsx"

FORM_BUNDLES = [372044, 372053, 372054, 372055, 372056]
LETTER_BUNDLES = [358980, 359075, 359323, 363781, 364277]
PETITION = 372182

# A form whose comment has fewer words than this has no written comment
# (e.g. a speaker's appearance slip: the spoken testimony is in the transcript).
MIN_COMMENT_WORDS = 15
# Share of words found in an English word list. Typed or printed text scores
# about 0.8-0.95; garbled handwriting recognition scores far lower.
MIN_READABLE_SHARE = 0.70
# Typed letters have many names and places the word list lacks, so they
# score lower than form text; a lower bar still excludes garbled scans.
MIN_READABLE_SHARE_LETTERS = 0.55
# Letter pieces shorter than this are a cut in the wrong place (a heading or
# a stray word): they are joined to the piece that follows.
MIN_PIECE_WORDS = 25

# Printed text of the hearing form itself: removed before judging whether the
# handwritten part is readable, so the form's own words don't count.
FORM_BOILERPLATE = r"""DOCKET PSC REF DATE PUBLIC SERVICE COMMISSION OF WISCONSIN RECEIVED
Fill out this form and return it to the registration table You can see all
documents in this docket at http psc wi gov This form is a public record PRINT
CLEARLY Personal Information Name Do you represent Self Employer name or
Organization Mailing address Address of any other property of concern affected
Contact number email Participation at the Hearing SPEAK NOW YOU MUST CHECK YES TO
SPEAK Yes OR If you do not wish to speak you may write a comment at the hearing in
the space below and on the back of this form Up to five additional pages may be
attached WRITE A COMMENT Submitting this form affirms that your comment is correct
and complete to the best of your knowledge"""
BOILERPLATE_WORDS = set(FORM_BOILERPLATE.lower().split())


# ---------------------------------------------------------------------------
# Readability check
# ---------------------------------------------------------------------------

_dictionary = None


def readable_share(text: str) -> tuple[float, int]:
    """(share of words that are real English words, number of words).

    Words of the printed form are left out, so only what the commenter wrote
    is judged.
    """
    global _dictionary
    if _dictionary is None:
        _dictionary = {w.strip().lower() for w in open("/usr/share/dict/words")}
        _dictionary |= {"i", "a", "psc", "atc", "itc", "emf", "wi", "kv", "eis",
                        "driftless", "dairyland", "transmission", "towers",
                        "powerlines", "ratepayers", "wisconsin", "dane", "iowa"}
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", text)]
    words = [w for w in words if w not in BOILERPLATE_WORDS]
    if not words:
        return 0.0, 0
    # Plurals and -ed/-ing forms: accept them if the stem is a word.
    def known(w):
        return (w in _dictionary or w.rstrip("s") in _dictionary
                or (w.endswith("ed") and w[:-2] in _dictionary)
                or (w.endswith("ing") and w[:-3] in _dictionary))
    long_words = [w for w in words if len(w) >= 3]   # short ones match by chance
    # A handful of words can all match by chance in garbled handwriting
    # ("kid", "citrus"): with fewer than 12 longer words, call it unreadable.
    if len(long_words) < 12:
        return 0.0, len(words)
    return sum(known(w) for w in long_words) / len(long_words), len(words)


# ---------------------------------------------------------------------------
# Hearing forms: cut at each printed form header
# ---------------------------------------------------------------------------

def split_forms(text: str) -> list[str]:
    """Cut a hearing-form packet into one piece per form (attachments included)."""
    anchors = [m.start() for m in re.finditer(r"registration\s*table", text, re.I)]
    cuts = [0]
    for pos in anchors[1:]:   # the first form starts at the top of the packet
        window_start = max(cuts[-1] + 1, pos - 400)
        window = text[window_start:pos]
        # Step back to where this form's header begins.
        header = re.search(r"DOCKET|PUBLIC SERVICE COMMISSION|[FP]ill\s+out", window, re.I)
        cuts.append(window_start + header.start() if header else pos)
    cuts.append(len(text))
    return [text[a:b].strip() for a, b in zip(cuts, cuts[1:])]


def comment_part(form_text: str) -> str:
    """The commenter's own words: everything after the form's printed text."""
    m = re.search(r"best\s+of\s+\w*\s*know\w*", form_text, re.I)
    return form_text[m.end():] if m else form_text


# ---------------------------------------------------------------------------
# Mail and email packets: Haiku lists where each comment starts
# ---------------------------------------------------------------------------

SEGMENT_INSTRUCTIONS = """You are helping split a PDF packet of public comments into its separate comments.
The packet was filed with the Wisconsin Public Service Commission (docket 5-CE-146,
Cardinal-Hickory Creek transmission line). It contains several separate comments from
different people: letters, emails, reports, newspaper letters-to-the-editor sent in by
the public, sometimes with cover sheets or PSC notices mixed in. The text came from
scanning, so it has recognition errors.

List every separate item in the packet, in the order they appear. An item is one
person's (or one organization's) submission, including its attachments. Do not split
one letter into several items; do split two letters by different people even if they
are on the same page. Each email message is one item; an attachment belongs to its email.

For each item give:
- first_words: the first 8 to 15 words of the item, copied EXACTLY as they appear in
  the text (same spelling, same recognition errors, same punctuation). These are used
  to find the item in the text, so they must be an exact copy and unique.
- author: the person or organization who wrote it, if stated; otherwise "".
- kind: "Comment" for a comment from the public or an organization, or "Not a comment"
  for cover sheets, PSC notices, forms with nothing written, or other filler.
"""

SEGMENT_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "first_words": {"type": "string"},
            "author": {"type": "string"},
            "kind": {"type": "string", "enum": ["Comment", "Not a comment"]},
        },
        "required": ["first_words", "author", "kind"],
        "additionalProperties": False,
    }}},
    "required": ["items"],
    "additionalProperties": False,
}


def ask_for_cuts(ref: int, text: str) -> list[dict]:
    """Ask Haiku where each comment in a packet starts (one call per packet)."""
    import anthropic
    client = anthropic.Anthropic(max_retries=6, timeout=600)
    response = client.messages.create(
        model=q.MODEL_NAME,
        max_tokens=32000,
        system=SEGMENT_INSTRUCTIONS,
        messages=[{"role": "user", "content": f'PACKET (PSC Ref {ref}):\n"""\n{text}\n"""'}],
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": SEGMENT_SCHEMA}},
    )
    if response.stop_reason != "end_turn":
        raise ValueError(f"model stopped early: {response.stop_reason}")
    u, p = response.usage, q.PRICES[q.MODEL_NAME]
    cost = (u.input_tokens * p["input"] + u.output_tokens * p["output"]) / 1e6
    print(f"  {ref}: {u.input_tokens:,} tokens in, {u.output_tokens:,} out, about ${cost:.3f}")
    text_out = next(b.text for b in response.content if b.type == "text")
    return json.loads(text_out)["items"]


def find_start(text: str, first_words: str, after: int) -> int | None:
    """Where first_words occurs in text (after position `after`), ignoring
    differences in spaces, line breaks and punctuation."""
    words = re.findall(r"\w+", first_words)
    if not words:
        return None

    def search(ws):
        pattern = r"\W*".join(re.escape(w) for w in ws)
        return re.compile(pattern, re.I).search(text, after)

    # 1. The full phrase, then its first 8 or 5 words.
    for n in (len(words), 8, 5):
        if n <= len(words) and (m := search(words[:n])):
            return m.start()
    # 2. Scanning junk or a headline the model tidied up can break the phrase:
    #    look for any 4 words in a row from it, earliest in the phrase first.
    for k in range(1, max(1, len(words) - 3)):
        m = search(words[k:k + 4])
        if m:
            # Step back to the phrase's first word if it is just before.
            back = text.rfind(words[0], max(after, m.start() - 200), m.start())
            return back if back >= 0 else m.start()
    return None


def split_letters(ref: int, text: str) -> list[tuple[str, str, str]]:
    """Cut a mail/email packet using Haiku's saved cut list.
    Returns (text, author, kind) for each piece."""
    cuts_file = CUTS_DIR / f"{ref}.json"
    if not cuts_file.exists():
        raise SystemExit(f"No cut list for {ref}: run scripts/run_coding.sh --split-segment first")
    items = json.loads(cuts_file.read_text())
    # Haiku does not always list the items in page order, so find each one
    # anywhere in the packet, then sort by position. A phrase that appears
    # several times (e.g. repeated petition pages) takes its next unused spot.
    found, missing, used = [], [], set()
    for item in items:
        start = find_start(text, item["first_words"], 0)
        while start is not None and start in used:
            start = find_start(text, item["first_words"], start + 1)
        if start is None:
            missing.append(item["first_words"][:60])
            continue      # not found: this text stays with the piece before it
        used.add(start)
        # Signed petition pages are comments (coded once per petition page).
        if item["first_words"].lower().startswith("petition to the public service"):
            item = {**item, "kind": "Comment"}
        found.append((start, item))
    if missing:
        print(f"  {ref}: {len(missing)} start(s) not found, merged into the piece before: {missing}")
    if not found:
        return [(text, "", "Comment")]
    found.sort(key=lambda pair: pair[0])
    starts = [pos for pos, _ in found]
    starts[0] = 0     # anything before the first item belongs to it
    ends = starts[1:] + [len(text)]
    pieces = [(text[a:b].strip(), it["author"], it["kind"])
              for a, b, (_, it) in zip(starts, ends, found)]
    return tidy_pieces(pieces)


def tidy_pieces(pieces: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """Fix two kinds of bad cut:
      - a tiny piece (a heading or stray word) is joined to the next piece;
      - neighbouring pieces by the same author are one submission (e.g. a
        letter with several attached essays), so they are joined.
    """
    def same_author(a, b):
        a, b = a.strip().lower(), b.strip().lower()
        return a != "" and a == b

    # 1. Tiny pieces go forward into the next piece.
    merged, carry = [], ""
    for k, (t, author, kind) in enumerate(pieces):
        t = (carry + "\n" + t).strip() if carry else t
        carry = ""
        if len(t.split()) < MIN_PIECE_WORDS and k < len(pieces) - 1:
            carry = t
            continue
        merged.append((t, author, kind))
    # 2. Same author back to back: one piece.
    result = []
    for t, author, kind in merged:
        if result and same_author(result[-1][1], author):
            pt, pa, pk = result[-1]
            result[-1] = (pt + "\n" + t, pa, "Comment" if "Comment" in (pk, kind) else pk)
        else:
            result.append((t, author, kind))
    return result


# ---------------------------------------------------------------------------
# The petition: decode its shifted font encoding
# ---------------------------------------------------------------------------

def decode_petition(text: str) -> str:
    """The petition pages were stored with every letter shifted by 29 places
    in the character table ("23326(" = "OPPOSE"). Undo that shift."""
    start = text.find("23326(")
    if start < 0:
        return text
    head, body = text[:start], text[start:]
    decoded = "".join(chr(ord(c) + 29) if 33 <= ord(c) <= 93 else c for c in body)
    return head + decoded


# ---------------------------------------------------------------------------
# Build the pieces workbook
# ---------------------------------------------------------------------------

# Columns copied from the parent filing to each piece.
COPY_COLUMNS = ["Received", "Comment period", "Period source", "Format", "PSC description", "Pages"]


def build_pieces() -> pd.DataFrame:
    docket = q.load_docket(q.DOCKET_WORKBOOK)
    rows = []
    for ref, what in q.BUNDLES.items():
        parent = docket[docket["PSC Ref"] == ref].iloc[0]
        text = parent["Full text"]
        if ref in FORM_BUNDLES:
            pieces = [(t, "", "Comment") for t in split_forms(text)]
        elif ref in LETTER_BUNDLES:
            pieces = split_letters(ref, text)
        else:
            # Code the petition's own text once; the signature list (with
            # short signer comments) stays in the original docket row.
            body = decode_petition(text)
            n_sig = len(re.findall(r"^\s*\d{1,3}\s+\d{1,2}/\d{1,2}/\d{2}", body, re.M))
            first_sig = re.search(r"^\s*1\s+\d{1,2}/\d{1,2}/\d{2}", body, re.M)
            statement = body[body.find("OPPOSE"):first_sig.start() if first_sig else None]
            pieces = [(statement.strip(), "Driftless Defenders (online petition)", "Comment")]
        for n, (piece, author, kind) in enumerate(pieces, start=1):
            share, n_words = readable_share(comment_part(piece) if ref in FORM_BUNDLES else piece)
            if kind == "Not a comment":
                reliable, note = 0, "Not a comment (cover sheet, notice or filler): left out"
            elif ref in FORM_BUNDLES and n_words < MIN_COMMENT_WORDS:
                reliable, note = 0, "Form has no written comment: left out"
            elif share < (MIN_READABLE_SHARE if ref in FORM_BUNDLES else MIN_READABLE_SHARE_LETTERS):
                reliable, note = 0, (f"Handwritten or unreadable scan ({share:.0%} of words "
                                     "recognized): left out, read the original")
            else:
                reliable, note = 1, f"Split from bundle {ref} ({share:.0%} of words recognized)"
            if ref == PETITION:
                reliable = 1   # decoded text, readable (signer names lower the word score)
                note = (f"Split from bundle {ref}: petition text only, about {n_sig} "
                        "signatures (signer comments are in the original filing's text)")
            elif re.search(r"dear\s+editor|letter\s+to\s+the\s+editor", piece[:400], re.I):
                note += ("; newspaper letter to the editor sent in as a comment (scanned "
                         "newspaper columns may mix in lines from a neighbouring letter)")
            row = {
                "Sample ID": f"PSC {ref}-{n:03d}",
                "PSC Ref": ref,
                "From bundle": ref,
                "Piece": n,
                "Bundle contents": what,
                "Name / filer": author or "unknown (in bundle)",
                "Reliable text (1/0)": reliable,
                "Text quality note": note,
                "Word count": len(piece.split()),
                "Full text": piece,
            }
            for col in COPY_COLUMNS:
                row[col] = parent.get(col, "")
            rows.append(row)
    pieces = pd.DataFrame(rows)
    return pieces


def write_pieces(pieces: pd.DataFrame) -> None:
    """Write the pieces; texts longer than an Excel cell go in extra columns,
    the same way as the docket workbook."""
    out = pieces.copy()
    limit = 32_000
    n_parts = int((out["Full text"].str.len() // limit).max()) + 1
    out["Text"] = out["Full text"].str.slice(0, limit)
    for k in range(2, n_parts + 1):
        out[f"Text (cont. {k})"] = out["Full text"].str.slice((k - 1) * limit, k * limit)
    out = out.drop(columns=["Full text"])
    out.to_excel(PIECES_WORKBOOK, sheet_name="Comments", index=False)
    print(f"Wrote {PIECES_WORKBOOK.relative_to(q.PROJECT_DIR)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Split bundle filings into single comments")
    parser.add_argument("--segment", action="store_true",
                        help="ask Haiku for the letter cuts (needs the API key; run via run_coding.sh)")
    args = parser.parse_args()

    if args.segment:
        CUTS_DIR.mkdir(exist_ok=True)
        docket = q.load_docket(q.DOCKET_WORKBOOK)
        for ref in LETTER_BUNDLES:
            out = CUTS_DIR / f"{ref}.json"
            if out.exists():
                print(f"  {ref}: cut list already saved, skipping")
                continue
            text = docket.loc[docket["PSC Ref"] == ref, "Full text"].iloc[0]
            items = ask_for_cuts(ref, text)
            out.write_text(json.dumps(items, indent=1, ensure_ascii=False))
            print(f"  {ref}: {len(items)} items")

    pieces = build_pieces()
    summary = (pieces.groupby("From bundle")
               .agg(pieces=("Piece", "size"), codable=("Reliable text (1/0)", "sum")))
    print(summary.to_string())
    print(f"Total: {len(pieces)} pieces, {int(pieces['Reliable text (1/0)'].sum())} to code")
    write_pieces(pieces)


if __name__ == "__main__":
    main()
