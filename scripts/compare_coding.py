"""
compare_coding.py — where do the two models' codes differ?
==========================================================

Reads the two output workbooks:
    Familiarization_Sample_CODED.xlsx              (main run, Claude API)
    Familiarization_Sample_CODED_sensitivity.xlsx  (sensitivity run, Phi-4)

and writes ONE new workbook, Model_Comparison.xlsx, with four tabs:

    "Summary by field"  for each field: how many filings were compared and
                        the share where the two models agree.
    "Review queue"      every disagreement, for a human to decide (see the
                        protocol below). Fill in "Human decision".
    "Draft final codes" one row per filing: agreed values filled in,
                        disagreements shown as REVIEW.
    "By filing"         one row per filing x field, both answers side by side,
                        and whether they agree (the full detail).

DISAGREEMENT PROTOCOL
---------------------
1. Neither model has priority. Model A (Claude) is called the "main"
   run only because it ran first; it is not treated as more correct.
2. Where the two models AGREE, that value goes into the draft final codes.
   (Agreement is not proof of being right: the hand-coded calibration
   sample checks both models against a human.)
3. Where they DISAGREE, a human decides. The model answers are options,
   not defaults, and the human may choose neither.
   - Issue-code fields: codes BOTH models used are kept; only the codes
     just one model used go to review.
4. Review order: priority 1 = Stance and Issues: primary (they drive the
   main results); priority 2 = everything else.
5. Free-text fields (quote, winners, losers...) are not scored. The draft
   takes model A's text, marked as unreviewed; the human checks it while
   reviewing that filing.
6. Long filings (HAND) are coded by the human from the start.

How "agree" is decided
----------------------
- Fields with a fixed list of values (e.g. Stance): agree if the values are
  the same (ignoring capital letters and extra spaces).
- Issue-code fields: compared as SETS of codes, so order doesn't matter.
  We also show which codes only one model used, and an "overlap" score:
  shared codes / all codes used by either model (1 = identical, 0 = none
  in common).
- Free-text fields (quotes, winners, losers...): two models will almost
  never write the same words, so these are shown side by side but not
  scored. Read them yourself.

Filings marked HAND (too long for the models) and filings either model
hasn't coded yet are left out.

How to run:
    python3 compare_coding.py
"""

from pathlib import Path

import pandas as pd

from qual_coding import CODING_FIELDS, MULTI_SELECT  # the same field lists both runs used

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

PROJECT_DIR = Path(__file__).parent.parent / "results"   # the coded workbooks live here
RUN_A = PROJECT_DIR / "Familiarization_Sample_CODED.xlsx"
RUN_B = PROJECT_DIR / "Familiarization_Sample_CODED_sensitivity.xlsx"
OUTPUT = PROJECT_DIR / "Model_Comparison.xlsx"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def clean(value) -> str:
    """Turn a cell into tidy text: blanks become "", spaces trimmed."""
    if pd.isna(value):
        return ""
    return " ".join(str(value).split())


def code_set(value) -> set:
    """Split a "Code A; Code B" cell into a set of codes."""
    return {c.strip() for c in clean(value).split(";") if c.strip()}


def field_kind(field: str) -> str:
    """How a field is compared: 'codes', 'fixed' or 'free text'."""
    allowed = CODING_FIELDS[field]
    if allowed == "CODEBOOK" or field in MULTI_SELECT:
        return "codes"       # several values allowed: compare as sets
    if isinstance(allowed, list):
        return "fixed"       # exactly one value from a list
    return "free text"


# ---------------------------------------------------------------------------
# Step 1. Load both runs and keep the filings both models coded
# ---------------------------------------------------------------------------

def load_runs() -> pd.DataFrame:
    """Join the two runs on Sample ID; columns get suffixes ' A' and ' B'."""
    a = pd.read_excel(RUN_A)
    b = pd.read_excel(RUN_B)
    print(f"Run A: {RUN_A.name}  |  Run B: {RUN_B.name}")

    keep = ["Sample ID", "Name / filer", "Coded by"] + list(CODING_FIELDS)
    both = a[keep].merge(b[keep], on=["Sample ID", "Name / filer"],
                         suffixes=(" A", " B"))

    # Keep only filings that BOTH models actually coded.
    def model_coded(col):
        return both[col].notna() & ~both[col].isin(["HAND"])
    both = both[model_coded("Coded by A") & model_coded("Coded by B")]
    print(f"Filings coded by both models: {len(both)}")
    return both


# ---------------------------------------------------------------------------
# Step 2. Compare field by field
# ---------------------------------------------------------------------------

def compare(both: pd.DataFrame) -> pd.DataFrame:
    """One row per filing x field, with both answers and the verdict."""
    rows = []
    for _, filing in both.iterrows():
        for field in CODING_FIELDS:
            a_val, b_val = filing[f"{field} A"], filing[f"{field} B"]
            kind = field_kind(field)
            row = {
                "Sample ID": filing["Sample ID"],
                "Name / filer": filing["Name / filer"],
                "Field": field,
                "Compared as": kind,
                "Model A": clean(a_val),
                "Model B": clean(b_val),
                "Agree": "",          # Yes / No; blank for free text
                "Only in A": "",
                "Only in B": "",
                "Overlap": None,      # issue-code fields only
            }
            if kind == "codes":
                set_a, set_b = code_set(a_val), code_set(b_val)
                row["Agree"] = "Yes" if set_a == set_b else "No"
                row["Only in A"] = "; ".join(sorted(set_a - set_b))
                row["Only in B"] = "; ".join(sorted(set_b - set_a))
                union = set_a | set_b
                row["Overlap"] = len(set_a & set_b) / len(union) if union else 1.0
            elif kind == "fixed":
                same = clean(a_val).lower() == clean(b_val).lower()
                row["Agree"] = "Yes" if same else "No"
            rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Step 3. One summary line per field
# ---------------------------------------------------------------------------

def summarize(by_filing: pd.DataFrame) -> pd.DataFrame:
    """Share of filings where the two models agree, field by field."""
    scored = by_filing[by_filing["Agree"] != ""]
    summary = (
        scored.groupby("Field", sort=False)
        .agg(
            filings_compared=("Agree", "size"),
            agree=("Agree", lambda s: (s == "Yes").sum()),
            mean_overlap=("Overlap", "mean"),
        )
        .reset_index()
    )
    summary["% agree"] = (summary["agree"] / summary["filings_compared"]).round(2)
    summary["mean_overlap"] = summary["mean_overlap"].round(2)
    # TODO (later): a chance-corrected statistic such as Cohen's kappa.
    return summary


# ---------------------------------------------------------------------------
# Step 4. Disagreement protocol: the review queue and the draft final codes
# ---------------------------------------------------------------------------

# Fields reviewed first (priority 1). Everything else is priority 2.
PRIORITY_FIELDS = ["Stance", "Issues: primary"]


def review_queue(by_filing: pd.DataFrame) -> pd.DataFrame:
    """Every scored disagreement, in the order a human should review them."""
    queue = by_filing[by_filing["Agree"] == "No"].copy()
    queue["Priority"] = queue["Field"].apply(
        lambda f: 1 if f in PRIORITY_FIELDS else 2)

    # For issue codes: codes both models used are already settled.
    def agreed_codes(row):
        if row["Compared as"] != "codes":
            return ""
        both = code_set(row["Model A"]) & code_set(row["Model B"])
        return "; ".join(sorted(both))
    queue["Already agreed"] = queue.apply(agreed_codes, axis=1)

    # Blank columns for the human reviewer to fill in.
    queue["Human decision"] = ""
    queue["Reviewer notes"] = ""

    columns = ["Priority", "Sample ID", "Name / filer", "Field",
               "Model A", "Model B", "Already agreed", "Only in A",
               "Only in B", "Human decision", "Reviewer notes"]
    return queue.sort_values(["Priority", "Sample ID"])[columns]


def draft_final(by_filing: pd.DataFrame) -> pd.DataFrame:
    """One row per filing: agreed values, REVIEW for disagreements."""
    def final_value(row):
        if row["Compared as"] == "free text":
            return row["Model A"]          # unreviewed: checked by the human
        if row["Agree"] == "Yes":
            return row["Model A"]          # same as Model B
        return "REVIEW"

    by_filing = by_filing.assign(Final=by_filing.apply(final_value, axis=1))
    draft = by_filing.pivot(index=["Sample ID", "Name / filer"],
                            columns="Field", values="Final")
    draft = draft[list(CODING_FIELDS)].reset_index()   # original column order
    draft["Fields to review"] = (draft == "REVIEW").sum(axis=1)
    # TODO (later): a small script that copies "Human decision" from the
    # review queue back into these REVIEW cells to make the final dataset.
    return draft


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main() -> None:
    both = load_runs()
    by_filing = compare(both)
    summary = summarize(by_filing)
    queue = review_queue(by_filing)
    draft = draft_final(by_filing)

    with pd.ExcelWriter(OUTPUT) as writer:
        summary.to_excel(writer, sheet_name="Summary by field", index=False)
        queue.to_excel(writer, sheet_name="Review queue", index=False)
        draft.to_excel(writer, sheet_name="Draft final codes", index=False)
        by_filing.to_excel(writer, sheet_name="By filing", index=False)
    print(f"Wrote {OUTPUT.name}")
    print(f"Disagreements to review by hand: {len(queue)} "
          f"({(queue['Priority'] == 1).sum()} priority 1)")
    if len(summary):
        print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
