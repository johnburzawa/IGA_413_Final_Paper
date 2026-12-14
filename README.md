# IGA 413: Public comments on the Cardinal–Hickory Creek line (PSC docket 5-CE-146)

This folder holds the public comments filed with the Public Service Commission of
Wisconsin on the Cardinal–Hickory Creek 345 kV transmission line, and a first
pass of qualitative coding of those comments.

> **Status (December 14, 2026):** all codes in `results/` are **provisional**. A
> language model assigned them, and no person has reviewed them yet. Don't use
> them as final data until they have been checked.

## Start here

1. Open **`results/5-CE-146_CODED.xlsx`**: one row per filing (1,308), plus
   one row per comment cut from the 11 bundles (630), with the codes in the
   columns at the right. Filter on **From bundle** to see or hide the bundle rows. Its **About** tab explains every column.
2. To see what each issue code means, open the **Codebook** tab of
   `data/Familiarization_Sample.xlsx` (codebook v3, 46 codes in 7 families).
3. Start your review with the rows that have a **Check notes** entry. Those are
   the rows where the script found a possible problem.

## Folder layout

| Folder or file | What's in it |
|---|---|
| `results/` | **The coded workbooks** (see "Results" below). |
| `results/checkpoints/` | One line per coded filing, saved as the run went. The scripts rebuild the workbooks from these files; don't edit them by hand. |
| `data/` | The original inputs, never changed by any script. |
| `data/5-CE-146_Public_Comments_Analysis.xlsx` | Every filing in the docket (1,308), with metadata, the full text and earlier keyword counts. **Street addresses removed** (Town and ZIP kept); see "Privacy" below. |
| `data/bundle_comments.xlsx` | The 11 bundles cut into one row per comment by `scripts/split_bundles.py` (made from the docket workbook, which is not changed). |
| `data/bundle_cuts/` | Where Haiku said each letter starts in the five mail and email packets: one JSON file per packet, used by `split_bundles.py`. Edit a file to fix a cut, then re-run the script. |
| `data/Familiarization_Sample.xlsx` | A 68-filing sample drawn December 5, 2026 to test the codebook, plus the codebook itself and a fit check. Its README tab explains how the sample was drawn. |
| `data/Public Comment Characteristics.xlsx` | The PSC's index of filings. |
| `data/ERF Download 2026-11-16-115507/` | The raw filings (PDFs) from the PSC's Electronic Records Filing system. |
| `data/Wisconsin-Transmission-Backgrounder.pdf` | Background on Wisconsin transmission planning. |
| `Hand-coding sample/` | The project lead's own hand-coding calibration check. The scripts don't use it. |
| `scripts/` | The code that produced the results (see "How the codes were made"). |
| `archive/` | Superseded test output, kept for the record only. |
| `requirements.txt`, `.venv/` | Python libraries and the project's Python environment. |

## Results

### `results/5-CE-146_CODED.xlsx`: the full docket

| Coded by | Rows | Meaning |
|---|---|---|
| `claude-haiku-5-5` | 1,406 | Coded by the model: 1,179 short filings, 73 long documents and 154 comments cut from the bundles |
| `SPLIT (bundle)` | 11 | The bundle rows themselves (packets of many comments). Their comments are the rows below each one; **don't count the bundle row as well** |
| `NO TEXT` | 308 | No reliable text: 45 filings (mostly scanned PDFs) and 263 handwritten or unreadable comments from the bundles. Read the original |
| `NO COMMENT` | 205 | Hearing forms with nothing written on them (mostly speakers' appearance slips) |
| `NOT A COMMENT` | 8 | Cover sheets and notices inside the bundles |

First look at the model's codes, from the 1,406 coded rows:

| Field | Counts |
|---|---|
| **Stance** | 1,253 Oppose, 93 Neutral/question, 32 Conditional, 28 Support |
| **Filer type** | 1,265 Individual, 60 Conservation, recreation or environmental group, 22 Local government, 21 Other organization, 16 Elected official, 8 Agricultural organization, 6 Clean-energy or business group, 4 Applicant or grid operator, 4 State or federal agency |
| **Specificity** | 599 Medium, 579 Low, 228 High |

The most common primary issues:

| Primary issue | Rows |
|---|---|
| Need questioned | 424 |
| Landscape and Driftless character | 211 |
| Impartiality and conflicts of interest | 81 |
| Non-wires and named alternatives | 77 |
| Health, safety and well-being | 65 |
| Property values | 59 |
| Wildlife and habitat | 54 |

On average a row has 4.2 issue codes. 1,111 of the coded rows are web forms,
mostly from individual residents, and 295 are PDFs or comments from PDFs.

**Long documents (73 rows, Check notes start with "Long filing"):** filings over
12,000 characters, such as long letters, town and county comments, and
intervenor, applicant and agency filings. One set of codes summarizes a whole
document, sometimes over 100 pages, so these deserve a closer look. They
average 6.2 issue codes, and 23 are Neutral/question, many of them comments on
the PSC's decision matrix.

### Bundles

Eleven PDF filings are packets of many separate comments. `scripts/split_bundles.py`
cut them into 630 rows (numbered `PSC <ref>-001` onward, with **From bundle**
and **Piece** filled in), and 154 of them were coded:

| Bundle | Pieces | Coded | How it was cut |
|---|---|---|---|
| Hearing forms (372044, 372053, 372055, 372056) | 470 | 8 | At each printed form header. Most forms are handwritten (unreadable scan, not coded) or blank |
| Hearing comments with typed attachments (372054) | 31 | 28 | Same |
| Postal mail (358980, 359075) | 104 | 98 | Haiku listed where each letter starts (`data/bundle_cuts/`) |
| Email and draft-EIS packets (359323, 363781, 364277) | 24 | 19 | Same |
| Online petition (372182) | 1 | 1 | The petition text only, coded once; about 798 signatures are not split |

Of the 154 coded comments: 129 Oppose, 14 Neutral/question, 7 Conditional and
4 Support. Things to know when reviewing them:

- **No images were sent to the model.** Handwritten forms whose scanned text is
  garbled are marked NO TEXT; their Check notes give the share of words
  recognized. A form counts as readable when at least 70% of its words (and at
  least 12 words) are real English words, and a typed letter at 55%.
- **Newspaper letters to the editor (48 rows):** 358980 is mostly newspaper
  clippings sent in as comments. Scanned newspaper columns can mix lines from
  neighbouring letters, so these codes are rougher. This is also why **61 of
  the 154** have "Quote not found".
- **Cuts in the mail packets** were made from Haiku's list of where each letter
  starts. Neighbouring pieces by the same author were joined (for example a
  cover letter and its attached essays), and fragments under 25 words were
  joined to the next piece. Check the cut if a row starts or ends mid-letter.
  To fix it, edit the packet's file in `data/bundle_cuts/` and re-run
  `split_bundles.py`.
- **Same letter twice:** Paul Jadin's letter appears in both 359075 and
  359323. Other near-copies (e.g. the Lacy letter in 372054) may exist, since
  only exact copies are flagged.

### `results/Familiarization_Sample_CODED.xlsx`: the 68-filing sample

This is the same coding run on the familiarization sample: 65 filings coded by
the model and 3 marked HAND. It was coded first, as a test, and it is the file
to compare against the hand-coding calibration check.

### Known issues to check in review

- **Check notes:** besides the 73 "Long filing" markers, the main flags are:
  - **More than 8 issue codes (51 rows):** possible over-tagging.
  - **Quote not found (89 rows: 61 bundle comments, 17 long documents):** the
    "Representative quote" doesn't match the text. In a few, the quote differs
    only slightly from the scanned text. The others may be paraphrases; replace
    them with a real quote.
  - **Web-form field corrected (20 rows):** the model said a web form was not
    a web form, and the script fixed it from the Format column.
  - **Superseded version (2 rows):** earlier versions of the Driftless Area
    Land Conservancy and Wisconsin Wildlife Federation scoping comments, later
    replaced by PSC Ref 356845. Don't count them twice.
- **Bundles:** see "Bundles" below.
- **Draft answer lists:** the allowed values for fields such as Filer type,
  Evidence type, Justice frame and Requested action are a draft (in
  `scripts/qual_coding.py`). They have not yet been checked against the methods
  document. If a list changes, recode the affected fields before reviewing.
- **Stance "Conditional":** this value was added to the original three. It means
  the filer accepts the line only with changes, such as burying it or
  rerouting it.

## Privacy

The filings are public records, but this repository leaves out the **street
addresses** of the 1,111 web-form commenters. They have been removed from the
Address column of the docket workbook and from the coded results; Town and ZIP
are kept. The project lead keeps the full version privately, outside the
repository. Comment texts are kept exactly as filed, so a commenter who wrote
an address into their own comment still shows it there.

The raw PDF filings (`data/ERF Download …/`, 722 MB) and the hand-coding
calibration check are not in the repository either. The raw filings can be
downloaded from the PSC's Electronic Records Filing system, docket 5-CE-146.

## How the codes were made

- **Model:** Anthropic's Claude Haiku 5.5 (`claude-haiku-5-5`), through the paid
  API, at "medium" effort. Run on December 12, 2026.
- **Cost:** about $0.76 for the short docket filings, $0.18 for the long
  ones (December 13), $0.04 to find the letter cuts in the bundles and $0.14
  to code the bundle comments (December 14), and $0.05 for the sample.
- **Per filing:** the model received the codebook, the field rules and one
  filing, and returned an answer in a fixed format. The API only allows issue
  codes from the codebook and values from the answer lists.
- **Checks:** the script then checked each answer:
  - unknown values removed
  - quote matched against the filing text
  - too many issue codes flagged

  Each problem is written to **Check notes**.
- **Long filings:** filings over 12,000 characters were coded in a separate
  run (`--long`), reading each document in full.
- **Bundles:** cut into single comments by `scripts/split_bundles.py`, then
  coded like any other filing (`--bundles`, December 14). See "Bundles" above.
- **What the model didn't see:** filings and bundle comments without reliable
  text (NO TEXT), blank forms and cover sheets. No page images were sent.

The method choices are explained in comments at the top of
`scripts/qual_coding.py`.

| Script | Purpose | Used for these results? |
|---|---|---|
| `scripts/qual_coding.py` | Main coding script | Yes |
| `scripts/split_bundles.py` | Cuts the 11 bundles into single comments | Yes |
| `scripts/run_coding.sh` | Runs the main script with the API key from the macOS Keychain | Yes |
| `scripts/compare_coding.py` | Compares two coding runs field by field and builds a review queue | Not yet |
| `scripts/qual_coding_sensitivity.py` | Re-runs the coding with a local open-weight model (Phi-4) as a check | No: dropped; the model is no longer installed |
| `scripts/perf_test.py` | Speed test for local models | No: kept for the record |

## Re-running

Run every command below from this folder.

```bash
# one-time setup
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# rebuild the result workbooks from the checkpoints (free, no API key needed)
.venv/bin/python scripts/qual_coding.py --export-only
.venv/bin/python scripts/qual_coding.py --export-only --docket

# test the pipeline without calling the model
.venv/bin/python scripts/qual_coding.py --dry-run
```

**Coding with the API** needs an Anthropic API key stored in the macOS
Keychain under the name `ANTHROPIC_API_KEY`. Save it once, in Terminal:

```bash
security add-generic-password -a "$USER" -s ANTHROPIC_API_KEY -T "" -w
```

macOS will then ask for permission each time a script reads the key. Never put
the key in a file. To run:

```bash
scripts/run_coding.sh --limit 3     # sample: first 3 uncoded filings
scripts/run_coding.sh               # sample: all
scripts/run_coding.sh --docket      # full docket (filings up to 12,000 characters)
scripts/run_coding.sh --docket --long   # the longer filings, except bundles

# bundles: cut them into single comments, then code the pieces
scripts/run_coding.sh --split-segment   # once: Haiku finds where letters start
.venv/bin/python scripts/split_bundles.py   # rebuild the pieces (free) after editing a cut
scripts/run_coding.sh --docket --bundles
```

**Recoding from scratch:** a run skips any filing already in its checkpoint
file. To recode everything (for example, after changing an answer list), move
the matching file in `results/checkpoints/` out of the way first. The script
stops itself if its estimated spend reaches $5 (`MAX_SPEND_USD`).
