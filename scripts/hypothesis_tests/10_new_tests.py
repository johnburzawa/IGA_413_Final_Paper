import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)
# Tests H6-H9: legal mobilisation, green vs. green, institutional distrust over time, non-wires alternatives.
import pandas as pd, numpy as np, re, collections, warnings, json
import statsmodels.formula.api as smf
from scipy.stats import fisher_exact
warnings.filterwarnings('ignore'); pd.set_option('display.width', 250, 'display.max_colwidth', 120)
d = pd.read_pickle('d2.pkl')
iss = lambda c: d['Issues: mentioned_l'].apply(lambda l: c in l).astype(int)
F = lambda col, v: d[col + '_l'].apply(lambda l: v in l).astype(int)
anyof = lambda col, vals: d[col + '_l'].apply(lambda l: bool(set(vals) & set(l))).astype(int)
tc = ['Text'] + [f'Text (cont. {i})' for i in range(2, 11)]
d['T'] = d[tc].fillna('').astype(str).agg(' '.join, axis=1)
ci = lambda m, v: f'{np.exp(m.params[v]):.2f} [{np.exp(m.conf_int().loc[v,0]):.2f}, {np.exp(m.conf_int().loc[v,1]):.2f}]'
R = []
def add(test, sub, desc, est, p, extra=''): R.append(dict(test=test, sub=sub, desc=desc, est=est, p=float(p), extra=extra)); print(test, sub, desc, '|', est, '| p =', f'{p:.3g}', '|', extra)
def fx(mask, y):
    a, b, c, e = y[mask].sum(), mask.sum(), y[~mask].sum(), (~mask).sum(); o, p = fisher_exact([[a, b-a], [c, e-c]]); return a, b, c, e, o, p
def logit(f, df=None):
    return smf.logit(f, data=d if df is None else df).fit(disp=0)

# ------------------------------------------------------------------ H6 legal mobilisation
print('\n==== H6 coordinated legal mobilisation')
d['ind'] = F('Filer type', 'Individual'); d['org'] = 1 - d.ind
d['cons'] = d['cons'].astype(int)
d['legal'] = F('Evidence type', 'Legal or regulatory argument'); d['expert'] = anyof('Evidence type', ['Expert or official source', 'Data or studies'])
d['personal'] = anyof('Evidence type', ['Personal experience', 'Local knowledge'])
for sub, y, lab in [('a', 'spec_hi', 'High specificity'), ('b', 'legal', 'Legal or regulatory argument'), ('c', 'expert', 'Expert source or data')]:
    m = logit(f'{y} ~ cons + pdf + period21', d[(d.ind == 1) | (d.cons == 1)])
    a, b, c, e, o, p = fx(d.cons[(d.ind == 1) | (d.cons == 1)] == 1, d[y][(d.ind == 1) | (d.cons == 1)])
    add(6, sub, lab, f'conservation groups {100*a/b:.0f}% vs individuals {100*c/e:.0f}%; OR {ci(m,"cons")}', m.pvalues['cons'], 'controls: PDF, period')
# endorsement of another filing (individuals)
d['joins'] = d['Joins another filing (name)'].notna().astype(int)
j = d[d.ind == 1]['Joins another filing (name)'].dropna()
dalc = j.str.contains('Driftless Area Land|DALC|Wildlife Federation|WWF', case=False).sum()
print('individuals endorsing a filing:', len(j), 'of', (d.ind == 1).sum(), '; naming DALC/WWF:', dalc)
# Text overlap, on ALL filings (form-letter copies included): an individual filing "mirrors" an organisation
# if it shares at least 10 eight-word runs (roughly two sentences) with an advocacy organisation's filing
# received on or before it. Stock phrases used in more than 60 filings are ignored.
ns = {'ROOT': ROOT}; exec(open(os.path.join(HERE, 'base.py')).read(), ns); full = ns['full'].copy()
full['T'] = full[tc].fillna('').astype(str).agg(' '.join, axis=1)
full['date'] = pd.to_datetime(full['Received'], errors='coerce')
ADV = ['Conservation, recreation or environmental group', 'Agricultural organization', 'Clean-energy or business group', 'Other organization']
full['ind'] = (full['Filer type'] == 'Individual').astype(int); full['adv'] = full['Filer type'].isin(ADV).astype(int)
norm = lambda s: re.sub(r'[^a-z0-9 ]', ' ', s.lower()).split()
def shingles(s, k=8):
    w = norm(s); return {' '.join(w[i:i+k]) for i in range(len(w) - k + 1)}
S = {i: shingles(t) for i, t in full['T'].items()}
cnt = collections.Counter(sh for s in S.values() for sh in s)
advsh = collections.defaultdict(list)
for i in full.index[full.adv == 1]:
    for sh in S[i]:
        if cnt[sh] <= 60: advsh[sh].append(i)
def mirrors(i):
    c = collections.Counter(j for sh in S[i] for j in advsh.get(sh, ()) if full.at[j, 'date'] <= full.at[i, 'date'])
    return int(any(v >= 10 for v in c.values())), (max(c, key=c.get) if c else None)
full['reuse_org'] = 0; full['src'] = None
for i in full.index[full.ind == 1]:
    full.at[i, 'reuse_org'], src = mirrors(i)
    if full.at[i, 'reuse_org']: full.at[i, 'src'] = full.at[j, 'Name / filer'] if (j := src) is not None else None
full['joins'] = full['Joins another filing (name)'].notna().astype(int); full['form'] = full.tg.notna().astype(int)
fi = full[full.ind == 1]
full['coord'] = ((full.reuse_org == 1) | (full.joins == 1) | (full.form == 1)).astype(int); fi = full[full.ind == 1]
print('  sources of mirrored wording:', fi[fi.reuse_org == 1].src.value_counts().head(6).to_dict())
dalc_all = fi['Joins another filing (name)'].dropna().str.contains('Driftless Area Land|DALC|Wildlife Federation|WWF', case=False).sum()
add(6, 'd', 'Share of individual filings tied to organised campaigns (all filings, form-letter copies included)',
    f'{fi.coord.sum()} of {len(fi)} ({100*fi.coord.mean():.0f}%): form letter {fi.form.sum()}, endorses another filing {fi.joins.sum()} '
    f'({dalc_all} name DALC/WWF), repeats an advocacy group\'s wording {fi.reuse_org.sum()}', np.nan)
# carry the flags to the analysis base (form letters once)
key = full.set_index('Sample ID')
d['reuse_org'] = d['Sample ID'].map(key.reuse_org).fillna(0).astype(int)
d['coord'] = ((d.reuse_org == 1) | (d.joins == 1) | d.tg.notna()).astype(int)
ii = d[d.ind == 1].copy()
for sub, y, lab in [('e', 'legal', 'legal argument'), ('f', 'spec_hi', 'high specificity')]:
    m = logit(f'{y} ~ coord + pdf + period21', ii)
    a, b, c, e, o, p = fx(ii.coord == 1, ii[y])
    add(6, sub, f'Individuals: {lab}, coordinated vs not', f'{100*a/b:.0f}% vs {100*c/e:.0f}%; OR {ci(m,"coord")}', m.pvalues['coord'], 'controls: PDF, period')

# ------------------------------------------------------------------ H7 green vs green
print('\n==== H7 green vs green')
d['green'] = ((d.cons == 1) | (F('Claimed identity', 'Conservationist or volunteer') == 1) | (F('Claimed identity', 'Outdoor recreationist or visitor') == 1)).astype(int)
d['clim'] = iss('Climate and renewables')
d['eco'] = ((iss('Wildlife and habitat') + iss('Water, soil and karst') + iss('Private conservation investment') + iss('Landscape and Driftless character')) > 0).astype(int)
# pro-clean-energy statement in the text (valence proxy; the model did not code valence)
PRO = re.compile(r"\b(support|favou?r|believe in|committed to|want|champion|advocate for|transition to|move to|embrace|invest(?:ment)? in|prioriti[sz]e)\w*\W+(?:\w+\W+){0,5}?"
                 r"(renewable|clean energy|wind|solar|decarboni|carbon[- ]free|green energy)", re.I)
ANTI = re.compile(r"\b(wind (farms|turbines) (are|is) (ugly|useless)|renewables? (are|is) (unreliable|a scam|a hoax)|climate (change )?(hoax|scam))", re.I)
d['pro_clean'] = d['T'].apply(lambda t: int(bool(PRO.search(t)))); d['anti_clean'] = d['T'].apply(lambda t: int(bool(ANTI.search(t))))
g = d[d.green == 1]
print('green actors:', len(g), ' oppose:', (g.Stance == 'Oppose').sum())
both = (d.clim == 1) & (d.eco == 1)
a, b, c, e, o, p = fx(d.green == 1, both.astype(int))
m = logit('both ~ green + pdf + period21', d.assign(both=both.astype(int)))
add(7, 'a', 'Raise climate/renewables AND an ecological place harm', f'green actors {100*a/b:.0f}% vs others {100*c/e:.0f}%; OR {ci(m,"green")}', m.pvalues['green'], 'controls: PDF, period')
a, b, c, e, o, p = fx(d.green == 1, d.pro_clean)
m = logit('pro_clean ~ green + pdf + period21')
add(7, 'b', 'Text affirms clean energy (keyword proxy)', f'green actors {100*a/b:.0f}% vs others {100*c/e:.0f}%; OR {ci(m,"green")}', m.pvalues['green'], 'controls: PDF, period')
go = d[(d.green == 1) & (d.Stance == 'Oppose')]
k = ((go.pro_clean == 1) & (go.eco == 1)).sum()
add(7, 'c', 'Opposing green actors who affirm clean energy and cite ecological harm', f'{k} of {len(go)} ({100*k/len(go):.0f}%); explicit anti-renewable language: {int(go.anti_clean.sum())}', np.nan)
cg = d[(d.cons == 1) & (d.Stance == 'Oppose')]
k2 = ((cg.pro_clean == 1) & (cg.eco == 1)).sum()
add(7, 'd', 'Conservation groups only (opposing)', f'{k2} of {len(cg)} ({100*k2/len(cg):.0f}%) affirm clean energy and cite ecological harm', np.nan)
# examples for a manual check
ex = go[(go.pro_clean == 1) & (go.eco == 1)].head(6)
for _, r in ex.iterrows():
    mm = PRO.search(r['T']); print('   ex:', r['Name / filer'], '|', r['T'][max(0, mm.start()-60):mm.end()+60].replace('\n', ' '))

# ------------------------------------------------------------------ H8 institutional distrust over time
print('\n==== H8 institutional distrust, 2018-19 vs 2021 reopening')
inst = ['Impartiality and conflicts of interest', 'Predetermined outcome', 'Trust in the utility or regulator', 'Democratic accountability', 'Utility profit']
site = ['Landscape and Driftless character', 'Property values', 'Farms and agriculture', 'Wildlife and habitat', 'Specific location', 'Water, soil and karst']
d['inst'] = (sum(iss(c) for c in inst) > 0).astype(int); d['site'] = (sum(iss(c) for c in site) > 0).astype(int)
d['impart'] = iss('Impartiality and conflicts of interest'); d['uprofit'] = iss('Utility profit')
d['n_inst'] = sum(iss(c) for c in inst); d['n_site'] = sum(iss(c) for c in site)
print(d.groupby('period21')[['inst', 'site', 'impart', 'uprofit']].mean().round(3), d.period21.value_counts().to_dict())
for sub, y, lab in [('a', 'inst', 'Any institutional critique'), ('b', 'impart', 'Impartiality and conflicts of interest'), ('c', 'uprofit', 'Utility profit'), ('d', 'site', 'Any site-specific harm')]:
    m = logit(f'{y} ~ period21 + pdf + spec_hi')
    add(8, sub, lab, f'2021–22 {100*d[d.period21==1][y].mean():.0f}% vs 2018–19 {100*d[d.period21==0][y].mean():.0f}%; OR {ci(m,"period21")}', m.pvalues['period21'], 'controls: PDF, specificity')
# share of each filing's issue codes that are institutional (shift in emphasis)
d['inst_share'] = d.n_inst / (d.n_inst + d.n_site).replace(0, np.nan)
m = smf.ols('inst_share ~ period21 + pdf', data=d.dropna(subset=['inst_share'])).fit()
add(8, 'e', 'Institutional share of institutional + site codes',
    f'2021–22 {d[d.period21==1].inst_share.mean():.2f} vs 2018–19 {d[d.period21==0].inst_share.mean():.2f}; difference {m.params["period21"]:+.2f}', m.pvalues['period21'], 'OLS, control: PDF')

# ------------------------------------------------------------------ H9 non-wires alternatives
print('\n==== H9 technical / economic challenge to planning')
d['techid'] = anyof('Claimed identity', ['Expert or professional', 'Ratepayer', 'Business owner']) | F('Filer type', 'Clean-energy or business group')
d['nwa'] = iss('Non-wires and named alternatives'); d['timing'] = iss('Timing and technological change')
d['plan'] = ((d.nwa + d.timing + iss('Regional planning')) > 0).astype(int)
d['landvis'] = ((iss('Landscape and Driftless character') + iss('Property values') + iss('Farms and agriculture')) > 0).astype(int)
for sub, y, lab in [('a', 'nwa', 'Non-wires and named alternatives'), ('b', 'timing', 'Timing and technological change'), ('c', 'landvis', 'Land-use or visual harm (landscape, property, farms)')]:
    m = logit(f'{y} ~ techid + spec_hi + pdf + period21')
    a, b, c, e, o, p = fx(d.techid == 1, d[y])
    add(9, sub, lab, f'experts/ratepayers/business {100*a/b:.0f}% vs others {100*c/e:.0f}%; OR {ci(m,"techid")}', m.pvalues['techid'], 'controls: specificity, PDF, period')
# among high-specificity filings: planning vs land/visual as the PRIMARY issue
famp = {'Non-wires and named alternatives': 'plan', 'Timing and technological change': 'plan', 'Regional planning': 'plan', 'Need questioned': 'plan',
        'Landscape and Driftless character': 'land', 'Property values': 'land', 'Farms and agriculture': 'land'}
d['prim'] = d['Issues: primary'].map(famp)
h = d[(d.spec_hi == 1) & d.prim.notna()].copy(); h['p_plan'] = (h.prim == 'plan').astype(int)
a, b, c, e, o, p = fx(h.techid == 1, h.p_plan)
add(9, 'd', 'High-specificity filings: primary issue is planning (vs land/visual)', f'experts/ratepayers/business {100*a/b:.0f}% (n={b}) vs others {100*c/e:.0f}% (n={e}); OR {o:.2f}', p, 'Fisher exact')
m = logit('nwa ~ techid * spec_hi + pdf + period21')
add(9, 'e', 'Does high specificity strengthen the link? (interaction)', f'OR interaction {ci(m,"techid:spec_hi")}', m.pvalues['techid:spec_hi'])

pd.DataFrame(R).to_json('results_new.json', orient='records'); d.to_pickle('d3.pkl')
