# IGA 413: Public comments on the Cardinal–Hickory Creek line (PSC docket 5-CE-146)

This folder holds the public comments filed with the Public Service Commission of
Wisconsin on the Cardinal–Hickory Creek 345 kV transmission line, and a first
pass of qualitative coding of those comments.

> **Status (December 12, 2026):** all codes in `results/` are **provisional**. A
> language model assigned them, and no person has reviewed them yet. Don't use
> them as final data until they have been checked.

## Start here

1. Open **`results/5-CE-146_CODED.xlsx`**: one row per filing (1,308), with the
   codes in the columns at the right. Its **About** tab explains every column.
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

| Coded by | Filings | Meaning |
|---|---|---|
| `claude-haiku-5-5` | 1,179 | Coded by the model |
| `HAND` | 84 | Over 12,000 characters: to be **coded by hand** |
| `NO TEXT` | 45 | No reliable text (mostly scanned PDFs): read the original |

First look at the model's codes, from the 1,179 coded filings:

| Field | Counts |
|---|---|
| **Stance** | 1,081 Oppose, 56 Neutral/question, 22 Conditional, 20 Support |
| **Filer type** | 1,082 Individual, 45 Conservation, recreation or environmental group, 16 Local government, 13 Elected official, 12 Other organization, 8 Agricultural organization, 2 Clean-energy or business group, 1 Applicant or grid operator |
| **Specificity** | 548 Low, 504 Medium, 127 High |

The most common primary issues:

| Primary issue | Filings |
|---|---|
| Need questioned | 367 |
| Landscape and Driftless character | 181 |
| Impartiality and conflicts of interest | 73 |
| Non-wires and named alternatives | 64 |
| Health, safety and well-being | 52 |
| Property values | 50 |
| Forum and procedure for reopening | 49 |

On average a filing has 4.0 issue codes. Organizations and governments mostly
filed PDFs, and 108 of the 197 PDFs are HAND or NO TEXT. As a result, 1,090 of
the 1,179 model-coded rows are web forms, mostly from individual residents.

### `results/Familiarization_Sample_CODED.xlsx`: the 68-filing sample

This is the same coding run on the familiarization sample: 65 filings coded by
the model and 3 marked HAND. It was coded first, as a test, and it is the file
to compare against the hand-coding calibration check.

### Known issues to check in review

- **Check notes:** 64 docket rows have one.
  - **More than 8 issue codes (38 rows):** possible over-tagging.
  - **Web-form field corrected (17 rows):** the model said a web form was not
    a web form, and the script fixed it from the Format column.
  - **Quote not found (11 rows):** the "Representative quote" doesn't match the
    text. In a few, the quote differs only slightly from the scanned text. The
    others may be paraphrases; replace them with a real quote.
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
- **Cost:** about $0.76 for the docket and about $0.05 for the sample.
- **Per filing:** the model received the codebook, the field rules and one
  filing, and returned an answer in a fixed format. The API only allows issue
  codes from the codebook and values from the answer lists.
- **Checks:** the script then checked each answer:
  - unknown values removed
  - quote matched against the filing text
  - too many issue codes flagged

  Each problem is written to **Check notes**.
- **What the model didn't see:** filings over 12,000 characters (marked HAND)
  and filings without reliable text (marked NO TEXT).

The method choices are explained in comments at the top of
`scripts/qual_coding.py`.

| Script | Purpose | Used for these results? |
|---|---|---|
| `scripts/qual_coding.py` | Main coding script | Yes |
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
scripts/run_coding.sh --docket      # full docket
```

**Recoding from scratch:** a run skips any filing already in its checkpoint
file. To recode everything (for example, after changing an answer list), move
the matching file in `results/checkpoints/` out of the way first. The script
stops itself if its estimated spend reaches $5 (`MAX_SPEND_USD`).
