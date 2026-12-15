# Hypothesis tests and descriptives (Table 1, Figures 1–9, Tables A.3–A.7)

Tests nine ideas from Susskind et al. (2022), Stokes et al. (2023) and what they leave out on the model-coded comments
(`results/5-CE-146_CODED.xlsx`), and writes `results/writeup/Hypothesis_tests.docx` (Figures 5–9) and `Descriptives.docx` (Figures 1–4, appendix Tables A.3–A.7).

Run everything: `scripts/hypothesis_tests/run_all.sh`. It needs the project's packages plus those in
this folder's `requirements.txt` (`.venv/bin/pip install -r scripts/hypothesis_tests/requirements.txt`).

| Script | What it does |
|---|---|
| `01_form_letters.py` | Finds form-letter groups (web forms sharing a 15+ word sentence with 2+ others) so each counts once. |
| `02_census_geo.py` | ZIP-area (ZCTA) income, race, home value and density; distance to an approximate route and to the end substations. |
| `03_tests_1_4_5.py` | Tests 1 (local control), 4 (place harms by filer) and 5 (procedure and requests). |
| `04_tests_2_3.py` | Tests 2 (mid-corridor distributive frame) and 3 (energy privilege), web forms with a ZIP code. |
| `05_all_tests_table.py` | The 22 tests in Table 1 with controls, clustered SEs and a Benjamini–Hochberg correction. |
| `06_`, `07_` | Energy-privilege checks with income and home value; robustness of the home-value result. |
| `10_new_tests.py` | H6 legal mobilisation, H7 green vs. green, H8 institutional distrust over time, H9 non-wires alternatives. |
| `11_h8_same_people.py` | H8 within-person check on people who commented in 2018–19 and 2021–22. |
| `08_charts.py`, `09_make_docx.py` | Figures 5–9 and the Word file; every number in it is read from the results files. Run after 10 and 11. |
| `13_desc_charts.py` | Figures 1–4: the most common answers to each descriptive question, with the rest pooled in a hatched “Other” bar (pooled options listed in `work/desc_other.json`). |
| `12_descriptives.py` | `results/writeup/Descriptives.docx`: Figures 1–4 with their paragraphs, and appendix Tables A.3–A.7 (the record, who filed, issues, framing and requests, geography). Run after 13. |
| `chart_style.py` | Shared 1990s-textbook chart style (black and white, hatching, Times). |
| `docx_helpers.py` | Shared Word (OOXML) helpers. |

Notes: the route is traced through the towns it passes (Hickory Creek substation, Cassville, Montfort, Dodgeville,
Barneveld, Mount Horeb, Cardinal substation), so distances are accurate only to a few miles. Census files go in
`data/census/` (from `get_census.sh`) and intermediate files in `results/hypothesis_tests/work/`; neither is committed.
