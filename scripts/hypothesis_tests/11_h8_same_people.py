import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)
# H8 check: do the SAME people shift toward institutional critique between 2018-19 and 2021-22?
import pandas as pd, numpy as np, re, json
from scipy.stats import binomtest
d = pd.read_pickle('d3.pkl')
d = d[d['Filer type'] == 'Individual'].copy()
d['person'] = d['Name / filer'].astype(str).str.lower().str.replace(r'[^a-z ]', '', regex=True).str.split().apply(lambda w: ' '.join(w[:1] + w[-1:]) if len(w) >= 2 else None)
d = d.dropna(subset=['person'])
both = d.groupby('person').period21.nunique(); both = both[both == 2].index
p = d[d.person.isin(both)].groupby(['person', 'period21'])[['inst', 'site', 'impart', 'uprofit']].max().unstack('period21')
print('individuals who filed in both periods:', len(p))
out = {}
for v in ['inst', 'impart', 'uprofit', 'site']:
    up = ((p[(v, 0)] == 0) & (p[(v, 1)] == 1)).sum(); down = ((p[(v, 0)] == 1) & (p[(v, 1)] == 0)).sum()
    pv = binomtest(int(up), int(up + down), 0.5).pvalue if up + down else np.nan   # McNemar exact
    out[v] = dict(n=len(p), y19=float(p[(v, 0)].mean()), y21=float(p[(v, 1)].mean()), up=int(up), down=int(down), p=float(pv))
    print(f'{v:7s} 2018-19 {100*p[(v,0)].mean():.0f}%  2021-22 {100*p[(v,1)].mean():.0f}%  started {up}, stopped {down}, McNemar p={pv:.3g}')
json.dump(out, open('h8_panel.json', 'w'))
