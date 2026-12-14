#!/bin/zsh
# ---------------------------------------------------------------------------
# run_coding.sh: run qual_coding.py with the Anthropic API key from the
# macOS Keychain.
#
# The key is never written to a file. It is read from the Keychain, given to
# this one run of the script, and gone when the run ends.
#
# One-time setup (run in your own Terminal, not in the Claude chat):
#     security add-generic-password -a "$USER" -s ANTHROPIC_API_KEY -T "" -w
# The command asks you to paste the key twice. Nothing shows on screen.
# -T "" trusts no app, so macOS shows a password dialog every time anything
# (including Claude Code) tries to read the key. Click "Allow", never
# "Always Allow".
#
# Usage (same options as qual_coding.py):
#     scripts/run_coding.sh --limit 3     # test on 3 filings
#     scripts/run_coding.sh               # code the whole sample
#     scripts/run_coding.sh --docket      # code the whole docket
#     scripts/run_coding.sh --split-segment   # split_bundles.py: Haiku finds letter cuts
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")/.."   # run from the project folder (one up from scripts/)

# Read the key from the Keychain entry named "ANTHROPIC_API_KEY".
if ! KEY="$(security find-generic-password -s ANTHROPIC_API_KEY -w 2>/dev/null)"; then
    echo "Could not read the key 'ANTHROPIC_API_KEY': it isn't saved yet, or access was denied."
    echo "Add it once with:  security add-generic-password -a \"\$USER\" -s ANTHROPIC_API_KEY -T \"\" -w"
    exit 1
fi

# Give the key to this process only, then hand over to the Python script.
export ANTHROPIC_API_KEY="$KEY"
unset KEY
if [[ "${1:-}" == "--split-segment" ]]; then
    exec .venv/bin/python scripts/split_bundles.py --segment
fi
exec .venv/bin/python scripts/qual_coding.py "$@"
