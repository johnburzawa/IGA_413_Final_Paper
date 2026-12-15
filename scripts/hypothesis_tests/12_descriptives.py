import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)
# Descriptive section: Figures 1-4 (drawn by 13_desc_charts.py) with paragraphs in the body, and the full
# descriptive tables as appendix Tables A.3-A.7. Writes results/writeup/Descriptives.docx.
import pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')
from docx_helpers import *

OUT = ROOT + "results/writeup/Descriptives.docx"
d = pd.read_pickle('d3.pkl'); N = len(d)
d['per'] = np.where(d.period21 == 1, 'B', 'A')            # A = 2018-19 review, B = 2021-22 reopening (incl. 2 filings from 2024)
nA, nB = int((d.per == 'A').sum()), int((d.per == 'B').sum())
pct = lambda v: f'{v:.0f}' if v >= 0.95 or v == 0 else f'{v:.1f}'
fmt = lambda n: f'{int(n):,}'

# ------------------------------------------------------------------ shared table builder
def table(num, cap, cols, widths, sections, notes):
    """sections: list of (subheading or None, rows); a row is a list of cell strings (first left-aligned)."""
    rws = [row([cell(w, para(run(h, b=True), jc=('left' if k == 0 else 'right')), bottom=4) for k, (w, h) in enumerate(zip(widths, cols))], header=True)]
    for sub, rows in sections:
        if sub: rws.append(row([cell(sum(widths), para(md(f'*{sub}*'), keep=True), span=len(widths), pad=70)]))
        for r in rows:
            rws.append(row([cell(w, para(md(str(v)), jc=('left' if k == 0 else 'right'))) for k, (w, v) in enumerate(zip(widths, r))]))
    return (caption(f'Table {num}.', cap) + mktable(widths, rws)
            + para(md('*Notes:* ' + notes, size=NS), size=NS, before=60, after=240))

# ------------------------------------------------------------------ Table 2: from filings to the analysis base
cod = pd.read_excel(ROOT + 'results/5-CE-146_CODED.xlsx', sheet_name=1)
a = pd.read_pickle('all.pkl')[['PSC Ref', 'Phase', 'Format']]; a['PSC Ref'] = a['PSC Ref'].astype(str)
cod['ref'] = cod['PSC Ref'].astype(str).str.extract(r'(\d+)')[0]
cod = cod.merge(a[['PSC Ref', 'Phase']].rename(columns={'PSC Ref': 'ref'}), on='ref', how='left')
P = ['2018–2019 review', '2021–2022 reopening', '2024']
def byp(s):   # counts for 2018-19, 2021-22 (incl. 2024), total
    v = [int(s.get(P[0], 0)), int(s.get(P[1], 0)) + int(s.get(P[2], 0))]; return v + [sum(v)]
dock = byp(a.Phase.value_counts()); web = byp(a[a.Format == 'web form'].Phase.value_counts()); pdf = byp(a[a.Format == 'PDF'].Phase.value_counts())
packets = byp(cod[cod['Coded by'] == 'SPLIT (bundle)'].Phase.value_counts())
pieces = byp(cod[cod['From bundle'].notna()].Phase.value_counts())
items = [x - y + z for x, y, z in zip(dock, packets, pieces)]
nocom = byp(cod[cod['Coded by'].isin(['NO COMMENT', 'NOT A COMMENT'])].Phase.value_counts())
notext = byp(cod[cod['Coded by'] == 'NO TEXT'].Phase.value_counts())
coded = byp(cod[cod['Coded by'] == 'claude-haiku-5-5'].Phase.value_counts())
sup = byp(cod[cod['Check notes'].astype(str).str.contains('Superseded')].Phase.value_counts())
base = [nA, nB, N]; forms = [c - s - b for c, s, b in zip(coded, sup, base)]
T2rows = [["Filings in the docket", *map(fmt, dock)], ["  Web forms", *map(fmt, web)], ["  PDF documents", *map(fmt, pdf)],
          ["Paper packets split into separate comments", *map(fmt, packets)], ["  Separate comments found in them", *map(fmt, pieces)],
          ["Separate items after splitting", *map(fmt, items)],
          ["  Hearing forms left blank, cover sheets", *[f'−{fmt(v)}' if v else '0' for v in nocom]],
          ["  No readable text (mostly unreadable scans)", *[f'−{fmt(v)}' if v else '0' for v in notext]],
          ["Coded by the language model", *map(fmt, coded)],
          ["  Superseded versions of a filing", *[f'−{fmt(v)}' if v else '0' for v in sup]],
          ["  Extra copies of form letters", *[f'−{fmt(v)}' if v else '0' for v in forms]],
          ["**Analysis base (form letters counted once)**", *[f'**{fmt(v)}**' for v in base]]]
T2 = table('A.3', 'From docket filings to the analysis base, by comment period.', ['', '2018–19 review', '2021–22 reopening', 'Total'],
           [4560, 1600, 1600, 1600], [(None, T2rows)],
           'The 2021–22 column includes two filings from 2024. Paper packets are bundles of hearing comment forms and letters that the PSC filed as one '
           'document; each comment in them was cut out and treated as its own filing. Form letters are groups of web comments that share a sentence of '
           '15 or more words with at least two other comments; each group is counted once.')
P2 = (f"The docket for the Cardinal–Hickory Creek line holds {fmt(dock[2])} public filings: {fmt(web[2])} comments submitted through the commission's web form and "
      f"{fmt(pdf[2])} documents filed as PDFs. Most of them ({fmt(dock[0])}) came during the 2018–19 review of the application; {fmt(dock[1])} came after the "
      f"commission reopened the case in 2021. Eleven PDFs were packets of hearing forms and letters, which we cut into {fmt(pieces[2])} separate comments. "
      f"After setting aside blank forms, cover sheets and scans we could not read, and counting each form letter once, the analysis base is "
      f"{fmt(N)} filings: {fmt(nA)} from the review and {fmt(nB)} from the reopening. The median filing is short (about {int(d['Word count'].median())} words), "
      f"but the record also contains legal briefs of more than 40,000 words, so a few organised filers account for a large share of the text (Table A.3).")

# ------------------------------------------------------------------ Table 3: who filed, and their stance
ex = lambda col: d[[col + '_l', 'per']].explode(col + '_l').rename(columns={col + '_l': 'v'})
def share_rows(col, order=None, top=None, skip=()):
    e = ex(col); e = e[~e.v.isin(skip)]
    t = pd.crosstab(e.v, e.per).reindex(columns=['A', 'B']).fillna(0); t['All'] = t.sum(1); t = t.sort_values('All', ascending=False)
    if order: t = t.reindex(order).dropna(how='all')
    if top: t = t.head(top)
    return [[k, pct(100*r.A/nA), pct(100*r.B/nB), pct(100*r.All/N), fmt(r.All)] for k, r in t.iterrows()], t
ft, ftt = share_rows('Filer type')
st, stt = share_rows('Stance', order=['Oppose', 'Conditional', 'Neutral/question', 'Support'])
idr, idt = share_rows('Claimed identity', top=8)
tie, tiet = share_rows('Tie to the land')
opp_by = d.groupby('Filer type').Stance.apply(lambda s: (s == 'Oppose').mean())
supp = d[d.Stance == 'Support']; nsup = len(supp); sup_ind = int((supp['Filer type'] == 'Individual').sum())
sup_org = int(supp['Filer type'].isin(['Applicant or grid operator', 'Clean-energy or business group']).sum())
neartie = int(d['Tie to the land_l'].apply(lambda l: bool({'Land on or next to the route', 'Lives near the route'} & set(l))).sum())
WORDS = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
T3 = table('A.4', 'Who filed, what they claimed about themselves, and their stance (percent of filings).',
           ['', '2018–19', '2021–22', 'All', 'n'], [4560, 1200, 1200, 1200, 1200],
           [('Filer type', ft), ('Stance', st), ('Claimed identity (several allowed; eight most common)', idr), ('Tie to the land along the route (several allowed)', tie)],
           f'Analysis base, n = {fmt(nA)} (2018–19) and {fmt(nB)} (2021–22). Percentages of identity and tie add to more than 100 because a filing can state several.')
P3 = (f"Individuals wrote {pct(100*ftt.loc['Individual','All']/N)}% of the filings; conservation, recreation and environmental groups wrote "
      f"{pct(100*ftt.loc['Conservation, recreation or environmental group','All']/N)}%, and local governments and elected officials together "
      f"{pct(100*(ftt.loc['Local government','All']+ftt.loc['Elected official','All'])/N)}%. Opposition is nearly universal (Figure 1): "
      f"{pct(100*stt.loc['Oppose','All']/N)}% of filings oppose the line, {pct(100*stt.loc['Conditional','All']/N)}% would accept it with changes such as "
      f"burial or a new route, and only {pct(100*stt.loc['Support','All']/N)}% support it. Of the {nsup} supporting filings, {sup_ind} come from individuals and "
      f"{sup_org} from the applicants and clean-energy or business groups; among individuals, {pct(100*opp_by['Individual'])}% oppose. Commenters most often present themselves as residents "
      f"({pct(100*idt.loc['Resident','All']/N)}%), landowners ({pct(100*idt.loc['Landowner','All']/N)}%) and ratepayers ({pct(100*idt.loc['Ratepayer','All']/N)}%). "
      f"About one filing in {WORDS[round(N/neartie)]} ({pct(100*neartie/N)}%) says the writer owns land on or next to the route or lives near it. "
      f"The reopening drew a different kind of filing: fewer individuals, more organisations and governments, and far fewer statements about "
      f"identity or land ({pct(100*tiet.loc['None stated','B']/nB)}% state no tie to the land, against {pct(100*tiet.loc['None stated','A']/nA)}% in 2018–19), "
      f"and more neutral filings and questions about the process (Table A.4).")

# ------------------------------------------------------------------ Table 4: what filings argued (issue codes)
cb = pd.read_excel(ROOT + 'data/Familiarization_Sample.xlsx', sheet_name='Codebook', header=1); cb.columns = ['Family', 'Code', 'Def', 'Ver']
fam = dict(zip(cb.Code, cb.Family))
e = d[['Issues: mentioned_l', 'per']].explode('Issues: mentioned_l').rename(columns={'Issues: mentioned_l': 'v'})
t = pd.crosstab(e.v, e.per).reindex(columns=['A', 'B']).fillna(0); t['All'] = t.sum(1)
prim = d['Issues: primary'].value_counts()
t['prim'] = prim.reindex(t.index).fillna(0); t = t.sort_values('All', ascending=False)
top = t.head(15).copy()
T4rows = [[k, fam.get(k, ''), pct(100*r.A/nA), pct(100*r.B/nB), pct(100*r.All/N), pct(100*r.prim/N)] for k, r in top.iterrows()]
# family totals: share of filings raising at least one code from each family
d['fams'] = d['Issues: mentioned_l'].apply(lambda l: sorted({fam.get(c) for c in l if fam.get(c)}))
fe = d[['fams', 'per']].explode('fams'); ftab = pd.crosstab(fe.fams, fe.per).reindex(columns=['A', 'B']).fillna(0); ftab['All'] = ftab.sum(1)
ftab = ftab.sort_values('All', ascending=False)
pf_ = d['Issues: primary'].map(fam).value_counts()
famrows = [[k, '', pct(100*r.A/nA), pct(100*r.B/nB), pct(100*r.All/N), pct(100*pf_.get(k, 0)/N)] for k, r in ftab.iterrows()]
T4 = table('A.5', 'What filings argued: issue families and the fifteen most common issue codes (percent of filings).',
           ['', 'Family', '2018–19', '2021–22', 'All', 'Primary'], [3100, 2060, 1050, 1050, 1050, 1050],
           [('Issue families (filing raises at least one code in the family)', famrows), ('Fifteen most common issue codes', T4rows)],
           f'“Primary” is the share of all filings for which the code (or family) is the one issue the filing stresses most. A filing raises '
           f'{d["Issues: mentioned_l"].str.len().mean():.1f} codes on average (median {int(d["Issues: mentioned_l"].str.len().median())}). Codes are defined in Table A.2.')
fr = lambda k, c='All': pct(100*ftab.loc[k, c]/(N if c == 'All' else (nA if c == 'A' else nB)))
P4 = (f"The most common argument is that the line is not needed (Figure 2): {pct(100*t.loc['Need questioned','All']/N)}% of filings question the need for it, and it is the "
      f"primary issue in {pct(100*t.loc['Need questioned','prim']/N)}%. Many pair this with an alternative, such as local solar, storage, efficiency or upgrades to existing "
      f"lines ({pct(100*t.loc['Non-wires and named alternatives','All']/N)}%). Harms to the place come next: the Driftless landscape "
      f"({pct(100*t.loc['Landscape and Driftless character','All']/N)}%), property values ({pct(100*t.loc['Property values','All']/N)}%), tourism and recreation "
      f"({pct(100*t.loc['Tourism, recreation and local economy','All']/N)}%) and wildlife ({pct(100*t.loc['Wildlife and habitat','All']/N)}%). Cost is a third strand: "
      f"higher electricity bills ({pct(100*t.loc['Ratepayer bills','All']/N)}%) and utility profit ({pct(100*t.loc['Utility profit','All']/N)}%). Benefits of the line, "
      f"such as reliability or jobs, are almost absent ({fr('Benefits')}% of filings). The two periods differ sharply. In 2018–19, filings argued about "
      f"need ({fr('Need and planning','A')}% raised a need or planning issue) and place ({fr('Place-based harms','A')}%). In 2021–22 they argued about process: "
      f"{fr('Process and administration','B')}% raised a process issue, led by the commission's impartiality ({pct(100*t.loc['Impartiality and conflicts of interest','B']/nB)}%) "
      f"and the procedure for the reopening ({pct(100*t.loc['Forum and procedure for reopening','B']/nB)}%; Table A.5).")

# ------------------------------------------------------------------ Table 5: how they argued and what they asked
jf, jft = share_rows('Justice frame', skip=('None',))
ev, evt = share_rows('Evidence type')
sp = pd.crosstab(d.Specificity, d.per).reindex(['High', 'Medium', 'Low']).reindex(columns=['A', 'B']); sp['All'] = sp.sum(1)
sprows = [[k, pct(100*r.A/nA), pct(100*r.B/nB), pct(100*r.All/N), fmt(r.All)] for k, r in sp.iterrows()]
ob, obt = share_rows('Object of objection')
ra, rat = share_rows('Requested action')
T5 = table('A.6', 'How filings argued and what they asked the commission to do (percent of filings).',
           ['', '2018–19', '2021–22', 'All', 'n'], [4560, 1200, 1200, 1200, 1200],
           [('Justice frame (several allowed)', jf), ('Evidence offered (several allowed)', ev), ('Specificity', sprows),
            ('What the filing objects to (several allowed)', ob), ('Requested action (several allowed)', ra)],
           'Distributive = who bears the costs and who gets the benefits; procedural = fairness of the process; recognition = respect for a group’s '
           'identity, culture or way of life. Specificity: high = named sites, figures, documents or studies throughout; low = general statements only.')
P5 = (f"Most filings frame the line as unfair in who bears its costs (Figure 3; {pct(100*jft.loc['Distributive','All']/N)}%); fewer frame it as unfair in process "
      f"({pct(100*jft.loc['Procedural','All']/N)}%) or as a failure to respect a community’s identity and way of life ({pct(100*jft.loc['Recognition','All']/N)}%). "
      f"The typical filing rests on values or opinion ({pct(100*evt.loc['Values or opinion only','All']/N)}%) and personal experience "
      f"({pct(100*evt.loc['Personal experience','All']/N)}%); only {pct(100*sp.loc['High','All']/N)}% are specific throughout. Most objections are to the line as a whole "
      f"({pct(100*obt.loc['The line as a whole','All']/N)}%) rather than to a segment ({pct(100*obt.loc['A specific route or segment','All']/N)}%), and the most common "
      f"request is to deny it (Figure 4; {pct(100*rat.loc['Deny the line','All']/N)}%). Requests the commission could grant short of denial are rare: a new route "
      f"({pct(100*rat.loc['Reroute or use another corridor','All']/N)}%), burial ({pct(100*rat.loc['Bury the line','All']/N)}%) or compensation "
      f"({pct(100*rat.loc['Compensation or mitigation','All']/N)}%). In the reopening the frame turned procedural ({pct(100*jft.loc['Procedural','B']/nB)}%, up from "
      f"{pct(100*jft.loc['Procedural','A']/nA)}%), legal argument became common ({pct(100*evt.loc['Legal or regulatory argument','B']/nB)}%, up from "
      f"{pct(100*evt.loc['Legal or regulatory argument','A']/nA)}%), and requests moved from denial to changing the process "
      f"({pct(100*rat.loc['Change the process or hearing','B']/nB)}%) and revoking the approval ({pct(100*rat.loc['Revoke or reconsider approval','B']/nB)}%; Table A.6).")

# ------------------------------------------------------------------ Table 6: where web comments came from
z = pd.read_pickle('zcta.pkl')
c = pd.read_excel(ROOT + 'data/5-CE-146_Public_Comments_Analysis.xlsx', sheet_name='Comments')
c = c[c.Format.astype(str).str.contains('Web', case=False)].copy(); c['zip'] = c.ZIP.astype(str).str.extract(r'(\d{5})')[0]
st_ = c.State.fillna('Not given').value_counts()
w = z[(z['pop'] > 200) & z.index.str[:2].isin(['53', '54', '52'])].copy()
w['n'] = c.groupby('zip').size().reindex(w.index).fillna(0)
w['band'] = pd.cut(w.d_route, [-1, 5, 15, 40, 1e9], labels=['0–5 miles', '5–15 miles', '15–40 miles', 'More than 40 miles'])
g = w.groupby('band').apply(lambda s: pd.Series({'zips': len(s), 'with': (s.n > 0).sum(), 'pop': s['pop'].sum(), 'n': s.n.sum(),
                                               'inc': np.average(s.inc.fillna(s.inc.median()), weights=s['pop'])}))
outside = len(c) - int(w.n.sum())
T6rows = [[k, fmt(r.zips), fmt(r['with']), fmt(r.n), f"{1000*r.n/r['pop']:.2f}", f"${r.inc/1000:.0f}k"] for k, r in g.iterrows()]
T6state = [[k, '', '', fmt(v), '', ''] for k, v in st_.items() if v >= 5] + [['Other states (fewer than 5 each)', '', '', fmt(st_[st_ < 5].sum()), '', '']]
T6 = table('A.7', 'Where the web comments came from.',
           ['', 'ZIP areas', 'With a comment', 'Web comments', 'Per 1,000 residents', 'Median income'], [3000, 1100, 1260, 1260, 1400, 1340],
           [('Distance of the ZIP area’s centre from the route (Wisconsin and eastern Iowa)', T6rows), ('State given on the form', T6state)],
           f'All {fmt(len(c))} web forms, form-letter copies included. Distance bands cover ZIP areas (ZCTAs) in Wisconsin and eastern Iowa (ZIP codes 52xxx–54xxx) with more than 200 residents; '
           f'{fmt(outside)} web comments came from elsewhere or gave no usable ZIP code. Median income is the population-weighted average of ZIP-area median '
           'household income (ACS 2017–21). PDF filings give no address in the public record and are not included.')
near = g.loc['0–5 miles']; mid = g.loc['5–15 miles']
P6 = (f"Web comments came overwhelmingly from Wisconsin (Table A.7; {pct(100*st_.get('WI',0)/len(c))}%), and within the region from the corridor itself. ZIP areas whose centre "
      f"lies within 5 miles of the route (Figure 5) sent {fmt(near.n)} comments ({pct(100*near.n/len(c))}% of all web comments), although they are home to only "
      f"{pct(100*near['pop']/w['pop'].sum())}% of residents of Wisconsin and eastern Iowa: a rate of {1000*near.n/near['pop']:.1f} per 1,000 residents. Beyond 15 miles the rate falls below 0.1 per 1,000. "
      f"Only {fmt(g['with'].sum())} of {fmt(g.zips.sum())} ZIP areas sent any comment at all. ZIP areas near the route are somewhat better off than the rest "
      f"of the region (a median household income of ${near.inc/1000:.0f}k within 5 miles, against ${g.loc['More than 40 miles'].inc/1000:.0f}k beyond 40 miles), "
      "mainly because the eastern end of the route reaches Madison’s western suburbs. That is why a raw comparison suggests that wealthier places comment more; "
      "once distance from the route is held fixed, income has no effect (Table 1, H3).")

# ------------------------------------------------------------------ figures for the body (drawn by 13_desc_charts.py)
import docx_helpers; docx_helpers.IMGS.clear(); docx_helpers.FIG = ROOT + 'results/writeup/'
oth = json.load(open('desc_other.json'))
def pooled(label, col): return f"{label}: {'; '.join(oth[col])}." if oth[col] else ''
MULTI = ('For questions that allow several answers, the bars add to more than 100% and “Other” is the share of filings that chose '
         'at least one of the pooled options.')
F1 = (figure('fig1_who_filed.png', 1, 'Who filed, their stance, and what they said about themselves (percent of filings).')
      + fnote(f'*Notes:* Analysis base, n = {fmt(N)}. The hatched “Other” bar pools the less common options. {MULTI} '
              + ' '.join(filter(None, [pooled('Filer type', 'Filer type'), pooled('Identity', 'Claimed identity'), pooled('Tie to the land', 'Tie to the land')]))
              + ' Full shares by period are in Table A.4.'))
F2 = (figure('fig2_issues.png', 2, 'Issues raised in the filings: the twelve most common of the 46 issue codes (percent of filings).')
      + fnote(f'*Notes:* Analysis base, n = {fmt(N)}. {MULTI} The “Other” bar pools the remaining {len(oth["Issues: mentioned"])} codes, in order of frequency: '
              + '; '.join(oth['Issues: mentioned']) + '. Codes are defined in Table A.2; shares by period and by issue family are in Table A.5.'))
F3 = (figure('fig3_how_argued.png', 3, 'How filings argued: justice frame, evidence and specificity (percent of filings).')
      + fnote(f'*Notes:* Analysis base, n = {fmt(N)}. Filings with no justice frame are left out of panel (a). Distributive = who bears the costs and gets the benefits; '
              'procedural = fairness of the process; recognition = respect for a group’s identity, culture or way of life. Specificity: high = named sites, '
              'figures, documents or studies throughout; low = general statements only. Shares by period are in Table A.6.'))
F4 = (figure('fig4_objections_requests.png', 4, 'What filings objected to and what they asked the commission to do (percent of filings).')
      + fnote(f'*Notes:* Analysis base, n = {fmt(N)}. {MULTI} '
              + ' '.join(filter(None, [pooled('Objects to', 'Object of objection'), pooled('Requests', 'Requested action')]))
              + ' Shares by period are in Table A.6.'))

intro = para(run('Descriptive overview of the comment record', b=True, size=BP + 1), size=BP + 1, line=276, after=120)
note0 = body("This section describes the comment record that the hypothesis tests in Table 1 draw on. Unless stated otherwise, it uses the analysis base "
             f"of {fmt(N)} filings coded by the language model, with each form letter counted once. Each figure shows the most common answers to one "
             "question in the codebook, with the rest pooled in a hatched “Other” bar; the full tables, split by comment period, are in the appendix "
             "(Tables A.3–A.7). The codes are provisional until they are checked against the hand-coded sample.")
pg = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
app = (pg + para(run('Appendix: descriptive tables', b=True, size=BP + 1), size=BP + 1, line=276, after=120)
       + body('Tables A.3–A.7 give the full distributions behind Figures 1–5, split by comment period. They follow the coding instrument (Table A.1) and the codebook (Table A.2).'))
body_xml = (intro + note0 + body(P2) + F1 + body(P3) + F2 + body(P4) + F3 + F4 + body(P5) + body(P6)
            + app + T2 + T3 + T4 + T5 + T6)
write_docx(OUT, ROOT + 'results/writeup/', body_xml)
print('wrote', OUT)
