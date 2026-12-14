#!/bin/bash
# Download the Census files the place-based tests use (about 120 MB) into data/census/.
# ACS 2017-21 5-year table-based summary files (no API key needed) and the 2019 ZCTA gazetteer.
set -euo pipefail
cd "$(dirname "$0")/../.."; mkdir -p data/census; cd data/census
B=https://www2.census.gov/programs-surveys/acs/summary_file/2021/table-based-SF/data/5YRData
for t in b19013 b03002 b25077; do curl -sS -o "acsdt5y2021-$t.dat" "$B/acsdt5y2021-$t.dat"; done   # income, race/ethnicity, home value
curl -sS -o gaz.zip https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2019_Gazetteer/2019_Gaz_zcta_national.zip
python3 -c "import zipfile; zipfile.ZipFile('gaz.zip').extractall('.')"
ls -la
