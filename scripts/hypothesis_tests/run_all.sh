#!/bin/bash
# Run the hypothesis tests in order. Needs the packages in requirements.txt and data/census/ (get_census.sh).
# Usage: scripts/hypothesis_tests/run_all.sh [python]   (default: .venv/bin/python)
set -euo pipefail
cd "$(dirname "$0")"; PY="${1:-../../.venv/bin/python}"
[ -f ../../data/census/acsdt5y2021-b19013.dat ] || ./get_census.sh
for s in 01_form_letters 02_census_geo 03_tests_1_4_5 04_tests_2_3 05_all_tests_table 06_energy_privilege_checks 07_home_value_robustness 10_new_tests 11_h8_same_people 08_charts 09_make_docx 13_desc_charts 12_descriptives; do
  echo "=== $s"; "$PY" "$s.py"
done
