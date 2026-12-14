"""
qual_coding.py — SKELETON for the qualitative coding step (CHC docket 5-CE-146)
=================================================================================

What this script is for
-----------------------
Give a first-pass ("provisional") code to every filing in the familiarization
sample, using codebook v3. A person then checks and corrects those codes.
The script does NOT do any analysis (no counts, no charts). It only:

    1. loads the codebook
    2. loads the filings to be coded
    3. builds one prompt per filing
    4. asks a language model to fill in the coding fields
    5. checks the answer against the codebook
    6. saves the answers to a NEW workbook (the original is never changed)

Which model?
------------
Two kinds of model work with this script; MODEL_NAME below picks one:
  - A Claude model through Anthropic's paid API (main run). The comments are
    sent to Anthropic. Names start with "claude".
  - A free, local model through Ollama (https://ollama.com), e.g. Phi-4 for
    the sensitivity run. Nothing leaves this Mac.

One-time setup (in Terminal):
    pip install pandas openpyxl anthropic   # the Python libraries we need
    # For the Claude API, sign in or set a key (never put a key in this file):
    ant auth login                          # or: export ANTHROPIC_API_KEY=...
    # For local models:
    brew install ollama && ollama serve     # then: ollama pull phi4

How to run:
    (from the project folder; see README.md)
    .venv/bin/python scripts/qual_coding.py --dry-run   # test the pipeline, no model needed
    scripts/run_coding.sh --limit 3          # code the first 3 filings only
    scripts/run_coding.sh                    # code the whole sample
    scripts/run_coding.sh --docket           # code all 1,308 docket filings
    .venv/bin/python scripts/qual_coding.py --export-only [--docket]
                                             # rebuild a results workbook from its
                                             # checkpoint file, no model calls

IMPORTANT: model output is a DRAFT. It must be reviewed by a human coder
before it is used as data (same rule as the "Fit check" tab).
"""

import argparse
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# STEP 0. SETTINGS — the only things you should normally need to change
# ---------------------------------------------------------------------------

# Folder layout: scripts/ (this file), data/ (inputs, never changed),
# results/ (coded workbooks) and results/checkpoints/ (progress files).
PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
RESULTS_DIR = PROJECT_DIR / "results"
CHECKPOINT_DIR = RESULTS_DIR / "checkpoints"

# Where the filings and the codebook live (both are in this one workbook).
INPUT_WORKBOOK = DATA_DIR / "Familiarization_Sample.xlsx"
SAMPLE_SHEET = "Sample"       # the 68 filings to code
CODEBOOK_SHEET = "Codebook"   # codebook v3, 46 issue codes

# Where results go. We write to NEW files so the original is never touched.
OUTPUT_WORKBOOK = RESULTS_DIR / "Familiarization_Sample_CODED.xlsx"
# A "checkpoint" file: one line per finished filing. If the script stops
# halfway (crash, laptop closed), re-running it skips filings already done.
CHECKPOINT_FILE = CHECKPOINT_DIR / "coding_checkpoint.jsonl"

# Full-docket mode (run with --docket): all 1,308 filings in the docket
# workbook instead of the 68-filing sample. Separate output files again.
DOCKET_WORKBOOK = DATA_DIR / "5-CE-146_Public_Comments_Analysis.xlsx"
DOCKET_SHEET = "Comments"
DOCKET_OUTPUT_WORKBOOK = RESULTS_DIR / "5-CE-146_CODED.xlsx"
DOCKET_CHECKPOINT_FILE = CHECKPOINT_DIR / "coding_checkpoint_docket.jsonl"
# The bundles cut into single comments by scripts/split_bundles.py. When this
# file exists, its pieces are added to the docket as extra rows.
BUNDLE_PIECES_WORKBOOK = DATA_DIR / "bundle_comments.xlsx"

# Which model codes the filings. Names starting with "claude" use the
# Anthropic API; anything else is treated as a local Ollama model.
MODEL_NAME = "claude-haiku-5-5"   # Claude Haiku 5.5: the cheapest Claude model

# --- Claude API settings ---------------------------------------------------
# How hard Claude thinks before answering: "low", "medium" (the default for
# this model) or "high". Higher = more careful but more tokens, so more cost.
CLAUDE_EFFORT = "medium"
# Spending guard: the run stops itself once its estimated cost passes this.
# Haiku should cost a few cents for the sample and about $1 for the full
# docket, so $5 leaves room without risking much if something goes wrong.
MAX_SPEND_USD = 5.00
# Prices in US$ per million tokens (Anthropic list prices, Nov 2026), used
# only to estimate the cost as the run goes. Check the Console for the bill.
PRICES = {
    "claude-opus-5-5":   {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50,  "cache_read": 0.01, "cache_write": 0.125},
}

# --- Local (Ollama) settings -----------------------------------------------
OLLAMA_URL = "http://localhost:11434/api/chat"
# gpt-oss "thinks" before it answers. Speed test on this Mac, Dec 12 2026:
# default ("medium") took ~6.5 min per filing; "low" took ~1 min.
# Only used for gpt-oss models; other models (e.g. Phi-4) lack this setting.
REASONING_EFFORT = "low"

# Filings longer than this are left out of a normal run and marked "HAND".
# (The limit was set so the local Phi-4 model could code the same filings.)
# Run with --long to code them with Claude, which can read them in full;
# only the BUNDLES below then stay for hand coding.
MAX_TEXT_CHARS = 12_000

# Long PDFs that are packets of MANY separate comments, not one document.
# One stance or primary issue for a whole packet would be meaningless, so
# these are never sent to the model: split them or code them by hand.
# (PSC Ref -> what the packet is)
BUNDLES = {
    358980: "postal-mail scoping comments received after Jan 4, 2019",
    359075: "postal-mail scoping comments received by Jan 4, 2019 (Part 1)",
    359323: "scoping comments received by email",
    363781: "draft-EIS comments filed by April 9, 2019",
    364277: "draft-EIS comments received by email",
    372044: "appearance slips from hearing speakers",
    372053: "hearing comments from non-speakers, Part 1",
    372054: "hearing comments from non-speakers, Part 2",
    372055: "hearing comments from non-speakers, Part 3",
    372056: "hearing comments from non-speakers, Part 4",
    372182: "online petition (Driftless Defenders), mostly signatures",
}

# ---------------------------------------------------------------------------
# The coding fields: the yellow columns in the Sample tab.
# For each field we list the allowed values:
#   a list      = the model must pick from it (the API enforces this)
#   "CODEBOOK"  = issue codes from the Codebook tab
#   None        = free text
#
# DRAFT LISTS (Dec 12 2026): no methods doc with value lists was in the
# folder, so these lists were drafted from the README (filer types), the Fit
# check tab (Stance, incl. "Conditional") and common categories in the
# public-comment literature. Check them against the methods doc and edit
# here; both models and the comparison script read this one list.
# ---------------------------------------------------------------------------

CODING_FIELDS = {
    "Filer type": [
        "Individual", "Local government", "Elected official",
        "State or federal agency", "Conservation, recreation or environmental group",
        "Agricultural organization", "Clean-energy or business group",
        "Applicant or grid operator", "Other organization",
    ],
    "Speaks for org/office (web)": ["Yes", "No", "Not a web form"],
    "Formal intervenor": ["Yes", "No or not stated"],
    "Joins another filing (name)": None,      # free text: name of the filing it joins
    "Claimed identity": [
        "Resident", "Landowner", "Farmer", "Ratepayer", "Business owner",
        "Parent or grandparent", "Elected or local official",
        "Expert or professional", "Conservationist or volunteer",
        "Outdoor recreationist or visitor", "Organization representative",
        "None stated",
    ],
    "Tie to the land": [
        "Land on or next to the route", "Lives near the route",
        "Lives in the region", "Family history on the land",
        "Visits or recreates in the area", "Represents an affected area",
        "None stated",
    ],
    "Stance": ["Oppose", "Support", "Conditional", "Neutral/question"],
    "Object of objection": [
        "The line as a whole", "A specific route or segment", "The substation",
        "The review process", "The 2021 reopening", "None (supports or neutral)",
    ],
    "Issues: primary": "CODEBOOK",            # exactly one issue code from the codebook
    "Issues: mentioned": "CODEBOOK",          # issue codes the filing actually argues
    "Evidence type": [
        "Personal experience", "Local knowledge", "Data or studies",
        "Expert or official source", "Legal or regulatory argument",
        "Values or opinion only",
    ],
    "Specificity": ["Low", "Medium", "High"],
    "Justice frame": ["Distributive", "Procedural", "Recognition", "None"],
    "Winners named": None,                    # free text
    "Losers named": None,                     # free text
    "Requested action": [
        "Deny the line", "Approve the line", "Reroute or use another corridor",
        "Bury the line", "Delay or re-study", "Improve the environmental review",
        "Change the process or hearing", "Compensation or mitigation",
        "Revoke or reconsider approval", "No specific request",
    ],
    "Representative quote": None,             # free text: a VERBATIM sentence from the filing
    # "Memo" is deliberately left out: memos are written by the human coder.
}

# Fields where SEVERAL values may apply (written as "A; B" in the workbook).
# Every other list field takes exactly one value.
MULTI_SELECT = {
    "Claimed identity", "Tie to the land", "Object of objection",
    "Issues: mentioned", "Evidence type", "Justice frame", "Requested action",
}

# Short coding rules for each field, given to the model with the lists.
FIELD_GUIDE = {
    "Filer type": "who filed it; individuals writing for themselves are 'Individual'",
    "Speaks for org/office (web)": "web forms only: does the writer say they speak for an organization or office?",
    "Formal intervenor": "'Yes' only if the filing says the filer is a party/intervenor in the case",
    "Joins another filing (name)": "name of another filing or group's comments this one endorses, else \"\"",
    "Claimed identity": "identities the writer claims for themselves",
    "Tie to the land": "the writer's stated connection to the land along the route",
    "Stance": "'Conditional' = accepts the line only with changes (e.g. buried, rerouted)",
    "Object of objection": "what the filing objects to; 'None' if it does not object",
    "Issues: primary": "the ONE issue the filing stresses most",
    "Issues: mentioned": ("primary issue first, then each other issue the filing makes a real point "
                          "about (at least a sentence of argument). Do NOT add codes for passing "
                          "words or lists of grievances; most filings have 1-6 codes"),
    "Evidence type": "kinds of support offered for the claims",
    "Specificity": ("Low = general statements only; Medium = some named places or facts; "
                    "High = named sites, figures, documents or studies throughout"),
    "Justice frame": ("Distributive = who bears costs/gets benefits; Procedural = fairness of the "
                      "process; Recognition = respect for a group's identity, culture or way of life"),
    "Winners named": "who the filing says gains, in a few words, else \"\"",
    "Losers named": "who the filing says loses, in a few words, else \"\"",
    "Requested action": "what the filing asks the PSC to do",
    "Representative quote": "ONE sentence copied word for word from the filing",
}


# ---------------------------------------------------------------------------
# STEP 1. Load the codebook
# ---------------------------------------------------------------------------

def load_codebook(path: Path) -> pd.DataFrame:
    """Read the Codebook tab into a table with columns Family, Code, Definition.

    The tab has a title line in row 1, so the real column headers are on row 2
    (header=1 in pandas, because pandas counts from 0).
    """
    codebook = pd.read_excel(path, sheet_name=CODEBOOK_SHEET, header=1)
    codebook = codebook[["Family", "Code", "Definition"]].dropna(subset=["Code"])
    print(f"Loaded codebook: {len(codebook)} issue codes")
    return codebook


# ---------------------------------------------------------------------------
# STEP 2. Load the filings to code
# ---------------------------------------------------------------------------

def load_sample(path: Path) -> pd.DataFrame:
    """Read the Sample tab: one row per filing, with its full text."""
    sample = pd.read_excel(path, sheet_name=SAMPLE_SHEET)
    sample["Full text"] = sample["Text"].fillna("").astype(str)
    sample["Reliable text (1/0)"] = 1   # the sample only drew reliable-text filings
    print(f"Loaded sample: {len(sample)} filings")
    return sample


def load_docket(path: Path) -> pd.DataFrame:
    """Read every filing in the docket workbook (Comments tab).

    Differences from the sample, handled here so the later steps are the same:
      - Long texts are split across "Text", "Text (cont. 2)", "Text (cont. 3)"
        ... because an Excel cell holds at most 32,767 characters. We join the
        pieces into one "Full text" (used for coding, never written back).
      - Filings have no Sample ID, so we make one from the PSC reference
        number, e.g. "PSC 352345".
    """
    docket = pd.read_excel(path, sheet_name=DOCKET_SHEET)
    text_columns = [c for c in docket.columns
                    if c == "Text" or str(c).startswith("Text (cont")]
    docket["Full text"] = (docket[text_columns].fillna("").astype(str)
                           .agg("".join, axis=1))
    docket.insert(0, "Sample ID", "PSC " + docket["PSC Ref"].astype(str))
    print(f"Loaded docket: {len(docket)} filings")

    # Add the single comments cut from the bundles (one row each), placed
    # right after their bundle. The bundle rows themselves stay, so the
    # docket's own 1,308 rows are all still there.
    if BUNDLE_PIECES_WORKBOOK.exists():
        pieces = pd.read_excel(BUNDLE_PIECES_WORKBOOK, sheet_name="Comments")
        piece_text = [c for c in pieces.columns
                      if c == "Text" or str(c).startswith("Text (cont")]
        pieces["Full text"] = (pieces[piece_text].fillna("").astype(str)
                               .agg("".join, axis=1))
        pieces = pieces.drop(columns=piece_text)
        docket["From bundle"] = pd.NA
        docket["_order"] = range(len(docket))
        parent_order = docket.set_index("PSC Ref")["_order"]
        pieces["_order"] = pieces["PSC Ref"].map(parent_order) + pieces["Piece"] / 10_000
        docket = (pd.concat([docket, pieces], ignore_index=True)
                  .sort_values("_order").drop(columns="_order").reset_index(drop=True))
        for c in ["From bundle", "Piece"]:
            docket[c] = docket[c].astype("Int64")   # whole numbers, blank if not a piece
        # Show the bundle columns next to the PSC Ref.
        cols = list(docket.columns)
        for c in ["Bundle contents", "Piece", "From bundle"]:
            cols.remove(c)
            cols.insert(cols.index("PSC Ref") + 1, c)
        docket = docket[cols]
        print(f"Added {len(pieces)} comments split from the bundles")
    return docket


def load_checkpoint() -> dict:
    """Return the filings already coded on an earlier run, keyed by Sample ID."""
    done = {}
    if CHECKPOINT_FILE.exists():
        for line in CHECKPOINT_FILE.read_text().splitlines():
            record = json.loads(line)
            done[record["Sample ID"]] = record
    print(f"Already coded on a previous run: {len(done)}")
    return done


# ---------------------------------------------------------------------------
# STEP 3. Build the prompt for one filing
# ---------------------------------------------------------------------------

# The prompt has two parts:
#   - the INSTRUCTIONS (task, codebook, fields, rules): identical for every
#     filing. On the Claude API this part is cached, so after the first
#     filing it costs about 5% of the normal price.
#   - the FILING: the one comment being coded.

def build_instructions(codebook: pd.DataFrame) -> str:
    """The part of the prompt that is the same for every filing.

    TODO: refine the instructions once the methods doc's coding rules are in
    hand (e.g. how to choose the primary issue, what counts as "evidence").
    """
    # The codebook as a simple list the model can read.
    codebook_lines = "\n".join(
        f"- {row.Code} ({row.Family}): {row.Definition}"
        for row in codebook.itertuples()
    )

    # Describe each field and its allowed values.
    field_lines = []
    for field, allowed in CODING_FIELDS.items():
        how_many = "a list of one or more of" if field in MULTI_SELECT else "one of"
        if allowed == "CODEBOOK":
            choice = f"{how_many} the issue codes above"
        elif isinstance(allowed, list):
            choice = f"{how_many} {allowed}"
        else:
            choice = 'short free text, or "" if not present'
        field_lines.append(f'- "{field}": {choice}. {FIELD_GUIDE.get(field, "")}')

    return f"""You are helping code public comments filed with the Public Service
Commission of Wisconsin about the Cardinal-Hickory Creek transmission line.

ISSUE CODEBOOK:
{codebook_lines}

FIELDS TO FILL IN:
{chr(10).join(field_lines)}

Rules:
- Code only what the filing itself says; do not infer.
- "Issues: primary" is ONE code; "Issues: mentioned" lists the primary code
  first, then only issues the filing actually argues, not every topic it names.
- The quote must be copied word for word from the filing.
- Answer with a single JSON object whose keys are exactly the field names above.
"""


def build_filing_message(filing: pd.Series) -> str:
    """The part of the prompt that changes: the filing itself."""
    # Long filings never reach this point (see main), so the full text fits.
    return f"""FILING (format: {filing['Format']}; filer: {filing['Name / filer']}):
\"\"\"
{filing['Full text']}
\"\"\"
"""


def build_prompt(filing: pd.Series, codebook: pd.DataFrame) -> str:
    """Both parts as one block of text (what the local models receive)."""
    return build_instructions(codebook) + "\n" + build_filing_message(filing)


# ---------------------------------------------------------------------------
# STEP 4. Ask the model
# ---------------------------------------------------------------------------

def call_model(filing: pd.Series, codebook: pd.DataFrame,
               dry_run: bool = False) -> dict:
    """Ask the chosen model to code one filing; return its answer as a dict.

    With --dry-run we skip the model and return empty fields, so the rest
    of the pipeline can be tested without a model or an API key.
    """
    if dry_run:
        return {field: "" for field in CODING_FIELDS}
    if MODEL_NAME.startswith("claude"):
        return call_claude(filing, codebook)
    return call_ollama(build_prompt(filing, codebook))


# --- Claude API --------------------------------------------------------------

_claude_client = None     # created on first use, then reused
spent_usd = 0.0           # running cost estimate for this run


def json_key(field: str) -> str:
    """A safe JSON key for a field name: "Issues: primary" -> "Issues_primary"."""
    return re.sub(r"[^A-Za-z0-9]+", "_", field).strip("_")


def answer_schema(codebook: pd.DataFrame) -> dict:
    """A JSON schema for the answer. The API guarantees Claude's reply fits it,
    so issue codes and Stance can ONLY be values from the allowed lists."""
    codes = list(codebook["Code"])
    properties = {}
    for field, allowed in CODING_FIELDS.items():
        values = codes if allowed == "CODEBOOK" else allowed
        if isinstance(values, list) and field in MULTI_SELECT:
            prop = {"type": "array", "items": {"type": "string", "enum": values}}
        elif isinstance(values, list):
            prop = {"type": "string", "enum": values}
        else:
            prop = {"type": "string"}
        prop["description"] = field          # the original field name
        properties[json_key(field)] = prop
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def call_claude(filing: pd.Series, codebook: pd.DataFrame) -> dict:
    """Send one filing to the Claude API and return the coded fields."""
    global _claude_client, spent_usd
    import anthropic   # imported here so local-only runs don't need it
    if _claude_client is None:
        # No key in the code: the SDK finds the `ant auth login` sign-in or
        # the ANTHROPIC_API_KEY environment variable by itself.
        # Retry brief network drops (a full-docket run once stopped after
        # three time-outs in a row) and allow up to 10 minutes per request (long filings).
        _claude_client = anthropic.Anthropic(max_retries=6, timeout=600)

    response = _claude_client.messages.create(
        model=MODEL_NAME,
        max_tokens=16000,
        # The instructions are the same every time: mark them for caching.
        system=[{"type": "text", "text": build_instructions(codebook),
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": build_filing_message(filing)}],
        output_config={
            "effort": CLAUDE_EFFORT,
            "format": {"type": "json_schema", "schema": answer_schema(codebook)},
        },
    )

    # Add this call to the running cost estimate.
    usage, price = response.usage, PRICES.get(MODEL_NAME)
    if price:
        spent_usd += (
            usage.input_tokens * price["input"]
            + usage.output_tokens * price["output"]
            + (usage.cache_read_input_tokens or 0) * price["cache_read"]
            + (usage.cache_creation_input_tokens or 0) * price["cache_write"]
        ) / 1_000_000

    # Anything but a normal finish (e.g. a refusal, or running out of
    # tokens) counts as a failure; the filing is retried on the next run.
    if response.stop_reason != "end_turn":
        raise ValueError(f"model stopped early: {response.stop_reason}")

    text = next(block.text for block in response.content if block.type == "text")
    answer = json.loads(text)
    # Turn the safe JSON keys back into the original field names.
    return {field: answer.get(json_key(field), "") for field in CODING_FIELDS}


# --- Local model (Ollama) ------------------------------------------------------

def call_ollama(prompt: str) -> dict:
    """Send the prompt to a local Ollama model and return its answer."""
    request_body = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "format": "json",                 # ask Ollama to return valid JSON
        "stream": False,                  # wait for the whole answer
        "options": {
            "temperature": 0,             # as repeatable as possible
            "num_ctx": 8192,              # context window size, in tokens
        },
    }
    if MODEL_NAME.startswith("gpt-oss"):
        request_body["think"] = REASONING_EFFORT
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(request_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        reply = json.loads(response.read())

    # The model's answer is a JSON string inside reply["message"]["content"].
    # TODO: decide what to do when the model returns broken JSON (retry?).
    return json.loads(reply["message"]["content"])


# ---------------------------------------------------------------------------
# STEP 5. Check the answer
# ---------------------------------------------------------------------------

def normalize(text) -> str:
    """Text in a standard form for the quote check: straight quotes and
    dashes, PDF line-break hyphens removed, single spaces, lower case."""
    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"',
                                         "”": '"', "–": "-", "—": "-"}))
    text = re.sub(r"-\s*\n\s*", "", text)          # "trans-\nmission" -> "transmission"
    return re.sub(r"\s+", " ", text).strip().lower()


def validate(answer: dict, filing: pd.Series, valid_codes: set) -> dict:
    """Keep only allowed values and flag problems for the human reviewer.

    Returns the cleaned answer plus a "Check notes" field listing anything
    that was removed or looks wrong.
    """
    notes = []
    cleaned = {}

    for field, allowed in CODING_FIELDS.items():
        value = answer.get(field, "")

        if allowed == "CODEBOOK":
            # Accept either a single code or a list; keep only real codes.
            codes = value if isinstance(value, list) else [value] if value else []
            good = [c for c in codes if c in valid_codes]
            bad = [c for c in codes if c not in valid_codes]
            if bad:
                notes.append(f"{field}: dropped unknown code(s) {bad}")
            value = "; ".join(good)   # semicolon-separated, as the README asks

        elif isinstance(allowed, list) and field in MULTI_SELECT:
            # Several values allowed: keep only those on the list.
            values = value if isinstance(value, list) else [
                v.strip() for v in str(value).split(";") if v.strip()]
            bad = [v for v in values if v not in allowed]
            if bad:
                notes.append(f"{field}: dropped value(s) not on the list {bad}")
            value = "; ".join(v for v in values if v in allowed)

        elif isinstance(allowed, list) and value not in allowed:
            notes.append(f"{field}: '{value}' is not an allowed value")
            value = ""

        elif isinstance(value, list):
            value = "; ".join(str(v) for v in value)

        cleaned[field] = value

    # The quote must really appear in the filing text. Line breaks, curly
    # quotes and PDF hyphenation are ignored, since they caused false alarms.
    quote = cleaned.get("Representative quote", "")
    if quote and normalize(quote) not in normalize(filing["Full text"]):
        notes.append("Quote not found verbatim in the text")

    # Whether it is a web form is known from the metadata, so set it from
    # there rather than trusting the model (it got this wrong in testing).
    field = "Speaks for org/office (web)"
    is_web = str(filing.get("Format", "")).strip().lower() == "web form"
    if not is_web:
        cleaned[field] = "Not a web form"
    elif cleaned.get(field) == "Not a web form":
        notes.append(f"{field}: model said 'Not a web form'; set to 'No'")
        cleaned[field] = "No"

    # Very long code lists usually mean over-tagging: ask the reviewer to look.
    n_codes = len([c for c in cleaned.get("Issues: mentioned", "").split(";") if c.strip()])
    if n_codes > 8:
        notes.append(f"{n_codes} issue codes: check for over-tagging")
    cleaned["Check notes"] = " | ".join(notes)
    return cleaned


# ---------------------------------------------------------------------------
# STEP 6. Save
# ---------------------------------------------------------------------------

def save_checkpoint(record: dict) -> None:
    """Append one finished filing to the checkpoint file right away."""
    with CHECKPOINT_FILE.open("a") as f:
        f.write(json.dumps(record) + "\n")


def export_workbook(sample: pd.DataFrame, coded: dict,
                    sheet: str = "Sample (provisional codes)") -> None:
    """Write the sample with the model's codes filled in to a NEW workbook."""
    out = sample.drop(columns=["Full text"])   # internal column, not written out
    extra_columns = ["Check notes", "Coded by", "Reviewed by human"]
    for col in extra_columns:
        out[col] = ""
    # The coding columns are empty in the input, so pandas reads them as
    # numbers. Turn them into text columns so we can write codes into them.
    # (The docket workbook has no coding columns yet, so add them.)
    for field in CODING_FIELDS:
        if field not in out.columns:
            out[field] = ""
        out[field] = out[field].astype("object")

    for i, row in out.iterrows():
        record = coded.get(row["Sample ID"])
        if record is None:
            continue  # not coded yet
        for field in list(CODING_FIELDS) + ["Check notes", "Coded by"]:
            out.at[i, field] = record.get(field, "")

    with pd.ExcelWriter(OUTPUT_WORKBOOK) as writer:
        about_sheet(out).to_excel(writer, sheet_name="About", index=False)
        out.to_excel(writer, sheet_name=sheet, index=False)
        # Make the About tab readable: wide, wrapped columns.
        from openpyxl.styles import Alignment
        about = writer.sheets["About"]
        about.column_dimensions["A"].width = 30
        about.column_dimensions["B"].width = 110
        for row in about.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    print(f"Wrote {OUTPUT_WORKBOOK.name}")


def about_sheet(out: pd.DataFrame) -> pd.DataFrame:
    """A first tab explaining the workbook to someone opening it cold."""
    counts = out["Coded by"].replace("", "not coded yet").value_counts()
    rows = [
        ("What this is", "Provisional (first-pass) codes for public comments on PSC docket "
         "5-CE-146 (Cardinal-Hickory Creek line), assigned by a language model using "
         "codebook v3. NOT yet reviewed by a human: do not treat as final data."),
        ("Made by", "scripts/qual_coding.py; see README.md in the project folder."),
        ("Codebook", "Issue codes and definitions: Codebook tab of data/Familiarization_Sample.xlsx."),
        ("Rows", f"{len(out)} filings: " + "; ".join(f"{v} {k}" for k, v in counts.items())),
        ("Coded by", "Model name = coded by that model. SPLIT (bundle) = a packet of many "
         "separate comments, cut into one row per comment (the rows numbered "
         "'PSC <ref>-001' onward, with 'From bundle' filled in); do not count the packet row "
         "as well. HAND (bundle) = a packet not yet split. NO COMMENT = a hearing form "
         "with nothing written on it. NOT A COMMENT = a cover sheet or notice inside a "
         "packet. HAND = longer than "
         f"{MAX_TEXT_CHARS:,} characters and not yet coded (run with --long). NO TEXT = "
         "no reliable text (mostly scanned PDFs, and handwritten hearing forms whose scan "
         "is unreadable; no images were sent to the model): read the original filing. Check notes "
         "starting 'Long filing' mark codes that summarize a long document."),
        ("Check notes", "Problems the script found: values removed, a quote it could not "
         "find in the text, or more than 8 issue codes. Review these rows first."),
        ("Reviewed by human", "Blank until a person has checked the row."),
        ("Multiple values", "Fields that allow several values separate them with '; '. "
         "In 'Issues: mentioned' the primary issue comes first."),
        ("Answer lists", "DRAFT lists (Dec 2026), not yet checked against the methods doc."),
    ]
    for field, allowed in CODING_FIELDS.items():
        if allowed == "CODEBOOK":
            values = "issue codes from the codebook"
        elif isinstance(allowed, list):
            values = " / ".join(allowed)
        else:
            values = "free text"
        how = "several allowed" if field in MULTI_SELECT else "one value"
        if not isinstance(allowed, list) and allowed != "CODEBOOK":
            how = "free text"
        rows.append((f"Column: {field}", f"{FIELD_GUIDE.get(field, '')} [{how}: {values}]"))
    return pd.DataFrame(rows, columns=["Item", "Explanation"])


# ---------------------------------------------------------------------------
# MAIN: run the steps in order
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Provisional qualitative coding")
    parser.add_argument("--dry-run", action="store_true",
                        help="test the pipeline without calling the model")
    parser.add_argument("--limit", type=int, default=None,
                        help="code only the first N uncoded filings")
    parser.add_argument("--docket", action="store_true",
                        help="code the whole docket instead of the 68-filing sample")
    parser.add_argument("--export-only", action="store_true",
                        help="rebuild the results workbook from the checkpoint; no model calls")
    parser.add_argument("--bundles", action="store_true",
                        help="code only the comments split from the bundles (split_bundles.py)")
    parser.add_argument("--long", action="store_true",
                        help="code the filings over MAX_TEXT_CHARS (except bundles)")
    args = parser.parse_args()

    # In docket mode, read and write the docket files instead.
    global OUTPUT_WORKBOOK, CHECKPOINT_FILE
    if args.docket:
        OUTPUT_WORKBOOK, CHECKPOINT_FILE = DOCKET_OUTPUT_WORKBOOK, DOCKET_CHECKPOINT_FILE
    # A dry run writes to its own workbook, so it never replaces real codes.
    if args.dry_run:
        OUTPUT_WORKBOOK = OUTPUT_WORKBOOK.with_name(OUTPUT_WORKBOOK.stem + "_DRYRUN.xlsx")

    # Steps 1-2: load everything.
    codebook = load_codebook(INPUT_WORKBOOK)
    valid_codes = set(codebook["Code"])
    sample = load_docket(DOCKET_WORKBOOK) if args.docket else load_sample(INPUT_WORKBOOK)
    coded = {} if args.dry_run else load_checkpoint()

    # Rows that are single comments cut from a bundle (split_bundles.py).
    if "From bundle" in sample.columns:
        is_piece = sample["From bundle"].notna()
    else:
        is_piece = pd.Series(False, index=sample.index)

    # Filings without reliable text (mostly scanned PDFs) can't be coded
    # from the text at all: mark them so they are not silently missing.
    # Bundle pieces left out (handwriting, blank forms, cover sheets) say why.
    no_text = sample["Reliable text (1/0)"] != 1
    for i, filing in sample[no_text].iterrows():
        if is_piece[i]:
            note = str(filing.get("Text quality note", ""))
            label = ("NOT A COMMENT" if note.startswith("Not a comment")
                     else "NO COMMENT" if note.startswith("Form has no")
                     else "NO TEXT")
            coded[filing["Sample ID"]] = {"Coded by": label, "Check notes": note}
        else:
            coded[filing["Sample ID"]] = {
                "Coded by": "NO TEXT",
                "Check notes": "No reliable text: read the original filing",
            }
    if no_text.any():
        print(f"Filings without reliable text: {no_text.sum()}")

    # Bundles of many comments are never coded as a whole. Once split, the
    # bundle row points to its pieces; until then it stays for hand coding.
    refs = sample["PSC Ref"] if "PSC Ref" in sample.columns else pd.Series(index=sample.index, dtype=object)
    bundle = ~no_text & ~is_piece & refs.isin(BUNDLES)
    for _, filing in sample[bundle].iterrows():
        n_pieces = int((is_piece & (refs == filing["PSC Ref"])).sum())
        if n_pieces:
            coded[filing["Sample ID"]] = {
                "Coded by": "SPLIT (bundle)",
                "Check notes": f"Packet of many comments ({BUNDLES[filing['PSC Ref']]}): "
                               f"split into {n_pieces} rows, {filing['Sample ID']}-001 onward. "
                               "Don't count this row as well",
            }
        else:
            coded[filing["Sample ID"]] = {
                "Coded by": "HAND (bundle)",
                "Check notes": f"Packet of many comments ({BUNDLES[filing['PSC Ref']]}): "
                               "split or code by hand",
            }
    if bundle.any():
        print(f"Bundle rows (never coded as a whole): {bundle.sum()}")

    # Long filings: coded only with --long; otherwise left for hand coding.
    # (A long filing coded on an earlier --long run keeps its codes.)
    # Bundle pieces are coded whatever their length, by --bundles.
    too_long = ~no_text & ~bundle & ~is_piece & (sample["Full text"].str.len() > MAX_TEXT_CHARS)
    if not args.long:
        for _, filing in sample[too_long].iterrows():
            if filing["Sample ID"] not in coded:
                coded[filing["Sample ID"]] = {
                    "Coded by": "HAND",
                    "Check notes": f"Longer than {MAX_TEXT_CHARS:,} characters: "
                                   "code by hand, or run with --long",
                }
        print(f"Long filings not coded in this run: {too_long.sum()}")

    # Work out which filings still need coding. --long and --bundles each
    # code ONLY their own group, so they never touch the other filings.
    if args.bundles:
        eligible = is_piece & ~no_text
    elif args.long:
        eligible = too_long
    else:
        eligible = ~no_text & ~bundle & ~too_long & ~is_piece
    to_do = sample[eligible & ~sample["Sample ID"].isin(coded)]
    if args.limit:
        to_do = to_do.head(args.limit)
    if args.export_only:
        to_do = to_do.head(0)   # code nothing; just write the workbook
    print(f"Filings to code this run: {len(to_do)}")

    # Steps 3-5 for each filing, saving as we go.
    failures_in_a_row = 0
    for _, filing in to_do.iterrows():
        # Budget guard (Claude API only; local models cost nothing).
        if spent_usd >= MAX_SPEND_USD:
            print(f"STOPPED: estimated spend ${spent_usd:.2f} reached the "
                  f"${MAX_SPEND_USD:.2f} limit. Raise MAX_SPEND_USD to continue.")
            break
        print(f"  coding {filing['Sample ID']} ({filing['Name / filer']}) ...")
        try:
            answer = call_model(filing, codebook, dry_run=args.dry_run)
        except Exception as error:      # e.g. no sign-in, Ollama down, bad JSON
            print(f"    FAILED: {type(error).__name__}: {error}")
            failures_in_a_row += 1
            # Three failures in a row usually means a setup problem (no
            # credentials, no credit, Ollama not running): stop and say so.
            if failures_in_a_row >= 3:
                print("STOPPED after 3 failures in a row: check the setup.")
                break
            continue                    # skip it; a re-run will try again
        failures_in_a_row = 0
        if MODEL_NAME.startswith("claude") and not args.dry_run:
            print(f"    estimated spend so far: ${spent_usd:.4f}")
        record = validate(answer, filing, valid_codes)
        # Flag long filings, and copies or superseded versions, for review.
        extra = []
        if len(filing["Full text"]) > MAX_TEXT_CHARS:
            extra.append(f"Long filing ({len(filing['Full text']):,} characters): "
                         "codes summarize the whole document")
        if is_piece[filing.name]:
            extra.append(str(filing.get("Text quality note", "")))
        if "replaced by PSC Ref" in str(filing.get("PSC description", "")) and not is_piece[filing.name]:
            extra.append("Superseded version (see PSC description): don't count twice")
        same_text = sample[(sample["Full text"] == filing["Full text"])
                           & (sample["Sample ID"] != filing["Sample ID"])]
        if len(same_text):
            extra.append("Same text as " + ", ".join(same_text["Sample ID"])
                         + ": don't count twice")
        record["Check notes"] = " | ".join([n for n in [record["Check notes"]] + extra if n])
        record["Sample ID"] = filing["Sample ID"]
        record["Coded by"] = "dry run" if args.dry_run else MODEL_NAME
        coded[filing["Sample ID"]] = record
        if not args.dry_run:
            save_checkpoint(record)

    # Step 6: write the output workbook.
    export_workbook(sample, coded, "Docket (provisional codes)" if args.docket
                    else "Sample (provisional codes)")

    # NOT done here (later scripts): comparing model vs human codes,
    # inter-coder agreement, and any counting or analysis.


if __name__ == "__main__":
    main()
