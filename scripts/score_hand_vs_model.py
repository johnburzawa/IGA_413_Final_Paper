"""
score_hand_vs_model.py: how well do the two coders, and the model, agree?
==========================================================================

Reads the hand-coding workbooks for the 20-filing sample (H01-H20), one per
coder, made from "Hand-coding sample/CHC hand-coding template.xlsx", and the
model's codes in results/5-CE-146_CODED.xlsx. It writes one workbook,
results/Hand_vs_Model_Scores.xlsx, with these tabs:

    "Coder vs coder"   Krippendorff's alpha and % agreement for every coded
                       field in the template (issue codes pooled and one by
                       one, the primary issue, the M/P distinction, the
                       issue families, stance and the other fields).
    "Model vs hand"    The same scores for the model against each coder, or
                       against the consensus workbook if one is given.
                       Only fields with the same answer list in both are
                       scored: the 46 issue codes, the primary issue and
                       stance. The other fields use draft answer lists in
                       scripts/qual_coding.py that differ from the template.
    "Issue codes"      Per code: how many filings each coder (and the model)
                       marked, agreement and alpha. Use it for the merge rule:
                       merge or drop a code with alpha below 0.67 or found
                       in fewer than 2% of filings.
    "Disagreements"    Every filing x field where the two coders differ, to
                       talk through when you reconcile.

Reading alpha: 0.80 or above = accepted; 0.67 to 0.80 = tentative; below
0.67 = revise, merge or drop (O'Connor and Joffe 2020). With only 20 filings
(18 for the model: H07 and H18 were too long for it), alpha for a rare code is
unstable. Read per-code alphas alongside the counts, and lean on the pooled
figures.

How to run (from the project folder):
    .venv/bin/python scripts/score_hand_vs_model.py CODER_A.xlsx CODER_B.xlsx
    .venv/bin/python scripts/score_hand_vs_model.py CODER_A.xlsx CODER_B.xlsx CONSENSUS.xlsx
"""

import sys
from collections import Counter
from itertools import permutations
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent
MODEL = ROOT / "results" / "5-CE-146_CODED.xlsx"
CODEBOOK = ROOT / "data" / "Familiarization_Sample.xlsx"
OUTPUT = ROOT / "results" / "Hand_vs_Model_Scores.xlsx"

META = ["Coding ID", "PSC ref", "Received", "Phase", "Format", "Filer (as listed)",
        "Words", "Template group", "Template copies", "Open original"]
FREE_TEXT_HINTS = ("(name", "Claimed identity (own", "Winners", "Losers", "quote",
                   "notes", "Minutes", "P count")


# ---------------------------------------------------------------------------
# Krippendorff's alpha, nominal data, any number of coders, missing allowed
# ---------------------------------------------------------------------------

def kripp_alpha(units):
    """units: list of lists, one list of values per unit (None = missing)."""
    o = Counter()
    for vals in units:
        vals = [v for v in vals if v is not None]
        m = len(vals)
        if m < 2:
            continue
        for a, b in permutations(range(m), 2):
            o[(vals[a], vals[b])] += 1 / (m - 1)
    n_c = Counter()
    for (a, _b), w in o.items():
        n_c[a] += w
    n = sum(n_c.values())
    if n <= 1 or len(n_c) < 2:
        return None  # no variation: alpha is undefined
    d_o = sum(w for (a, b), w in o.items() if a != b) / n
    d_e = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b) / (n * (n - 1))
    return 1 - d_o / d_e if d_e else None


def pct_agree(units):
    pairs = [(u[0], u[1]) for u in units if u[0] is not None and u[1] is not None]
    return sum(a == b for a, b in pairs) / len(pairs) if pairs else None


# ---------------------------------------------------------------------------
# Reading the workbooks
# ---------------------------------------------------------------------------

def tidy(v):
    if pd.isna(v):
        return ""
    return " ".join(str(v).split())


def read_hand(path):
    w = pd.read_excel(path, sheet_name="Coding", header=1)
    w = w[w["Coding ID"].astype(str).str.match(r"H\d\d")].copy()
    w["PSC ref"] = w["PSC ref"].astype(int)
    return w.set_index("Coding ID")


def codebook():
    cb = pd.read_excel(CODEBOOK, sheet_name="Codebook", header=1)
    cb.columns = ["Family", "Code", "Definition", "Version"]
    cb = cb.dropna(subset=["Code"])
    return dict(zip(cb.Code, cb.Family))


def model_as_hand(refs, codes):
    """The model's codes, laid out like a hand-coding sheet (issues and stance)."""
    m = pd.read_excel(MODEL, sheet_name=1)
    m = m[m["Coded by"].astype(str).str.startswith("claude")]
    m = m.set_index(m["PSC Ref"].astype(int))
    rows = {}
    for cid, ref in refs.items():
        if ref not in m.index:
            continue
        r = m.loc[ref]
        mentioned = {c.strip() for c in tidy(r["Issues: mentioned"]).split(";") if c.strip()}
        primary = tidy(r["Issues: primary"])
        row = {c: ("P" if c == primary else "M" if c in mentioned else "") for c in codes}
        stance = tidy(r["Stance"]).replace("Neutral/question", "Neutral or question")
        row["Stance"] = stance
        rows[cid] = row
    return pd.DataFrame.from_dict(rows, orient="index")


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def issue_scores(a, b, ids, codes, fam):
    """Pooled and per-code scores for the issue columns."""
    out = []
    def val(df, i, c):
        return tidy(df.at[i, c]).upper() if c in df.columns and i in df.index else None
    pres = [[(val(a, i, c) or "") != "", (val(b, i, c) or "") != ""] for i in ids for c in codes]
    out.append(("Issues: present (pooled over 46 codes)", kripp_alpha(pres), pct_agree(pres), len(ids)))
    mp = [[val(a, i, c) or "absent", val(b, i, c) or "absent"] for i in ids for c in codes]
    out.append(("Issues: absent / M / P (pooled)", kripp_alpha(mp), pct_agree(mp), len(ids)))
    both = [u for u in mp if u[0] != "absent" and u[1] != "absent"]
    out.append(("M vs P, where both coded the issue", kripp_alpha(both), pct_agree(both), len(both)))
    def primary(df, i):
        ps = [c for c in codes if val(df, i, c) == "P"]
        return ps[0] if len(ps) == 1 else ("(none)" if not ps else "(several)")
    pr = [[primary(a, i), primary(b, i)] for i in ids]
    out.append(("Primary issue", kripp_alpha(pr), pct_agree(pr), len(ids)))
    fams = sorted(set(fam.values()))
    fp = [[any((val(a, i, c) or "") != "" for c in codes if fam[c] == f),
           any((val(b, i, c) or "") != "" for c in codes if fam[c] == f)] for i in ids for f in fams]
    out.append(("Issue families: present (pooled)", kripp_alpha(fp), pct_agree(fp), len(ids)))
    def fam_primary(df, i):
        p = primary(df, i)
        return fam.get(p, p)
    fpr = [[fam_primary(a, i), fam_primary(b, i)] for i in ids]
    out.append(("Primary issue family", kripp_alpha(fpr), pct_agree(fpr), len(ids)))
    return out


def per_code(a, b, ids, codes, fam, label_a, label_b):
    rows = []
    for c in codes:
        u = [[tidy(a.at[i, c]) != "" if i in a.index else None,
              tidy(b.at[i, c]) != "" if i in b.index else None] for i in ids]
        rows.append({"Family": fam[c], "Code": c,
                     f"Filings marked ({label_a})": sum(bool(x[0]) for x in u),
                     f"Filings marked ({label_b})": sum(bool(x[1]) for x in u),
                     "% agree": pct_agree(u), "Alpha (present)": kripp_alpha(u)})
    return pd.DataFrame(rows)


def other_fields(a, b, ids, codes):
    rows, dis = [], []
    cols = [c for c in a.columns if c not in META and c not in codes
            and not any(h in c for h in FREE_TEXT_HINTS) and not c.startswith("Unnamed")]
    for c in cols:
        is_y = set(a[c].dropna().astype(str)) | set(b[c].dropna().astype(str)) <= {"Y", "N"} \
            and (c.split(":")[0] in ("Identity", "Objects to", "Justice", "Evidence", "Requests"))
        u = []
        for i in ids:
            x, y = tidy(a.at[i, c]), tidy(b.at[i, c])
            if is_y:
                x, y = x == "Y", y == "Y"
            else:
                x, y = x or None, y or None
            u.append([x, y])
            if x != y:
                dis.append({"Coding ID": i, "Field": c, "Coder A": tidy(a.at[i, c]), "Coder B": tidy(b.at[i, c])})
        rows.append((c, kripp_alpha(u), pct_agree(u), sum(1 for x in u if x[0] is not None and x[1] is not None)))
    return rows, dis


def frame(rows):
    df = pd.DataFrame(rows, columns=["Field", "Alpha", "% agree", "Filings scored"])
    df["Verdict"] = df.Alpha.apply(lambda x: "undefined (no variation)" if x is None or pd.isna(x)
                                   else "accept" if x >= .8 else "tentative" if x >= .667 else "revise / merge / drop")
    return df


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    a, b = read_hand(sys.argv[1]), read_hand(sys.argv[2])
    cons = read_hand(sys.argv[3]) if len(sys.argv) > 3 else None
    fam = codebook()
    codes = [c for c in fam if c in a.columns]
    ids = sorted(set(a.index) & set(b.index))
    refs = dict(zip(a.index, a["PSC ref"]))

    cc = issue_scores(a, b, ids, codes, fam)
    other, dis = other_fields(a, b, ids, codes)
    coder = frame(cc + other)

    model = model_as_hand(refs, codes)
    mids = [i for i in ids if i in model.index]
    targets = {"consensus": cons} if cons is not None else {"coder A": a, "coder B": b}
    mrows = []
    for name, ref in targets.items():
        for f, al, pa, n in issue_scores(model, ref, mids, codes, fam):
            mrows.append((f"Model vs {name}: {f}", al, pa, n))
        st = [[tidy(model.at[i, "Stance"]) or None, tidy(ref.at[i, "Stance"]) or None] for i in mids]
        mrows.append((f"Model vs {name}: Stance", kripp_alpha(st), pct_agree(st), len(mids)))
    mv = frame(mrows)

    pc = per_code(a, b, ids, codes, fam, "coder A", "coder B")
    ref = cons if cons is not None else a
    pm = per_code(model, ref, mids, codes, fam, "model", "consensus" if cons is not None else "coder A")
    pc = pc.merge(pm[["Code", pm.columns[2], "Alpha (present)"]].rename(
        columns={"Alpha (present)": "Alpha, model vs " + ("consensus" if cons is not None else "coder A")}), on="Code")

    with pd.ExcelWriter(OUTPUT) as xw:
        coder.to_excel(xw, sheet_name="Coder vs coder", index=False)
        mv.to_excel(xw, sheet_name="Model vs hand", index=False)
        pc.to_excel(xw, sheet_name="Issue codes", index=False)
        pd.DataFrame(dis).to_excel(xw, sheet_name="Disagreements", index=False)
    print(coder.head(8).to_string(index=False))
    print(mv.to_string(index=False))
    print(f"\nFilings: {len(ids)} hand-coded by both; {len(mids)} also coded by the model.")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
