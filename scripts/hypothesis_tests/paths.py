"""Folder locations for the hypothesis-test scripts, relative to the project folder."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")) + "/"
WORK = ROOT + "results/hypothesis_tests/work/"      # intermediate .pkl files (not committed)
CENSUS = ROOT + "data/census/"                      # Census downloads (get_census.sh; not committed)
os.makedirs(WORK, exist_ok=True)
