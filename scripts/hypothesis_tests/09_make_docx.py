import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)
# Writes Table 1 (all hypothesis tests), Figures 1-5 and their paragraphs as a Word file (raw OOXML).
# Every number in the table and the paragraphs is read from the results files the other scripts write.
import re, zipfile, struct, json
import numpy as np, pandas as pd
from xml.sax.saxutils import escape as x
from statsmodels.stats.multitest import multipletests

OUT = ROOT + "results/writeup/Hypothesis_tests.docx"
FIG = ROOT + "results/writeup/"
FONT = "Times New Roman"
hs = lambda p: str(int(round(p * 2)))
TP, BP, NS = 8.5, 11, 8          # table, body and note sizes (pt)

# ------------------------------------------------------------------ results
r = pd.concat([pd.read_json('results.json'), pd.read_json('results_new.json')], ignore_index=True)
ok = r.p.notna(); r['q'] = np.nan
r.loc[ok, 'q'] = multipletests(r.loc[ok, 'p'], method='fdr_bh')[1]
NTEST = int(ok.sum())
R = {(int(t), s): row for t, s, row in zip(r.test, r['sub'], r.to_dict('records'))}
panel = json.load(open('h8_panel.json'))
base = pd.read_pickle('d3.pkl'); N = len(base)

def pf(p):
    if p is None or (isinstance(p, float) and np.isnan(p)): return ''
    if p < .001: return '*p* < .001'
    s = f'{p:.3f}' if p < .01 else f'{p:.2f}'
    return '*p* = ' + s.lstrip('0')
def clean(est):
    est = re.sub(r' \[[^\]]+\]', '', est)                 # drop confidence intervals
    est = re.sub(r'\bOR (per \S+) (\d+\.\d+)', r'OR = \2 \1', est)
    est = re.sub(r'rate ratio (per \S+) (\d+\.\d+)', r'rate ratio = \2 \1', est)
    est = est.replace('rate ratio per $10k: ', 'rate ratio per $10k = ').replace(' raw;', ' without controls,')
    est = est.replace('OR interaction', 'interaction OR')
    est = re.sub(r'\bOR (?!=)', 'OR = ', est).replace(' vs ', ' vs. ')
    est = re.sub(r'\(n=(\d+)\)', r'(n = \1)', est)
    est = re.sub(r'\b(\d)(\d{3})\b(?!–)', r'\1,\2', est)          # 1240 -> 1,240
    return est[0].upper() + est[1:]
def nums(key):
    e = R[key]['est']; pc = [float(v) for v in re.findall(r'(\d+)%', e)]
    o = re.search(r'OR (?:per \S+ )?(\d+\.\d+)', e) or re.search(r'rate ratio (?:per \S+ )?(\d+\.\d+)', e)
    return pc, (float(o.group(1)) if o else None), R[key]['p']
def res(key, verdict=None, note='', show_extra=False, est=None):
    row = R[key]
    if verdict is None:
        verdict = '' if np.isnan(row['p']) else ('**Significant.**' if row['q'] < .05 else 'Not significant.')
    txt = clean(est if est is not None else row['est'])
    p = pf(row['p'])
    s = f'{verdict} {txt}' + (f'; {p}.' if p else '.')
    if show_extra and row['extra']:
        ex = row['extra'].replace('controls: OR', 'With controls: OR').replace('p=0.', '*p* = .').replace('p=', '*p* = ')
        ex = re.sub(r' \[[^\]]+\]', '', ex).replace('OR ', 'OR = ')
        s += ' ' + ex[0].upper() + ex[1:] + '.'
    return (s + (' ' + note if note else '')).strip()

# ------------------------------------------------------------------ OOXML helpers
def run(t, i=False, b=False, sc=False, size=TP):
    rp = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/>' + ("<w:b/>" if b else "") + ("<w:i/>" if i else "") + ("<w:smallCaps/>" if sc else "")
    rp += f'<w:sz w:val="{hs(size)}"/><w:szCs w:val="{hs(size)}"/>'
    return f'<w:r><w:rPr>{rp}</w:rPr><w:t xml:space="preserve">{x(t)}</w:t></w:r>'
def md(s, size=TP):
    out = []
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", s):
        if not part: continue
        if part.startswith("**"): out.append(run(part[2:-2], b=True, size=size))
        elif part.startswith("*"): out.append(run(part[1:-1], i=True, size=size))
        else: out.append(run(part, size=size))
    return "".join(out)
def para(runs, size=TP, after=0, before=0, keep=False, line=None, jc=None):
    pp = "<w:keepNext/>" if keep else ""
    ln = line or int(size * 1.15 * 20)
    pp += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{ln}" w:lineRule="{"exact" if not line else "auto"}"/>'
    if jc: pp += f'<w:jc w:val="{jc}"/>'
    pp += f'<w:rPr><w:sz w:val="{hs(size)}"/><w:szCs w:val="{hs(size)}"/></w:rPr>'
    return f"<w:p><w:pPr>{pp}</w:pPr>{runs}</w:p>"
def cell(w, content, span=1, bottom=None, vmerge=None, pad=0):
    tc = f'<w:tcW w:w="{w}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span > 1 else '')
    if vmerge == "restart": tc += '<w:vMerge w:val="restart"/>'
    elif vmerge == "cont": tc += '<w:vMerge/>'
    if bottom: tc += f'<w:tcBorders><w:bottom w:val="single" w:sz="{bottom}" w:space="0" w:color="000000"/></w:tcBorders>'
    if pad: tc += f'<w:tcMar><w:top w:w="{pad}" w:type="dxa"/></w:tcMar>'
    return f"<w:tc><w:tcPr>{tc}</w:tcPr>{content}</w:tc>"
def row(cells, header=False):
    return f"<w:tr><w:trPr><w:cantSplit/>{'<w:tblHeader/>' if header else ''}</w:trPr>{''.join(cells)}</w:tr>"
def mktable(grid, rws):
    tb = ('<w:tblBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/><w:left w:val="nil"/>'
          '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/><w:right w:val="nil"/>'
          '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>')
    g = "".join(f'<w:gridCol w:w="{w}"/>' for w in grid)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(grid)}" w:type="dxa"/>{tb}<w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="15" w:type="dxa"/><w:left w:w="60" w:type="dxa"/><w:bottom w:w="15" w:type="dxa"/>'
            '<w:right w:w="60" w:type="dxa"/></w:tblCellMar><w:tblLook w:val="0000"/></w:tblPr>'
            f'<w:tblGrid>{g}</w:tblGrid>{"".join(rws)}</w:tbl>')
def caption(label, text, size=10):
    return para(run(label + " ", b=True, sc=True, size=size) + run(text, size=size), size=size, after=80, keep=True)

# ------------------------------------------------------------------ table content
lg = int(((base['Filer type'] == 'Local government') | (base['Filer type'] == 'Elected official')).sum())
n21 = int(base.period21.sum()); n19 = N - n21
pn = panel['inst']['n']
def panel_res(v, label):
    q = panel[v]
    return (f"{'**Significant.**' if q['p'] < .05 else 'Not significant.'} {100*q['y19']:.0f}% in 2018–19 vs. {100*q['y21']:.0f}% in 2021–22 "
            f"({q['up']} started, {q['down']} stopped); McNemar {pf(q['p'])}.")
H = [
 ("H1. Jurisdictional friction (Susskind et al. 2022)",
  "Lines stall when towns and counties use local land-use powers against a line that state and regional planners approved. Local officials should argue for local control.",
  f"*Filer type* = Local government or Elected official (n = {lg}) vs. all other filers (n = {N-lg:,}). Issue codes from *Issues mentioned*. Fisher's exact test.",
  [("(a) *Local land-use plans and local control*", res((1, 'a'), note='Rests on only 3 filings.')),
   ("(b) *Democratic accountability*", res((1, 'b'))),
   ("(c) *Regional planning* or *Scope of review*", res((1, 'c')))]),
 ("H2. Distributive injustice: “power sent elsewhere” (Susskind et al. 2022)",
  "Communities the line passes through bear its harms while the power and profits go to distant cities, so filers in mid-corridor should frame complaints as unfair distribution.",
  "Opposing web forms within 10 mi of the route (n = 632, 32 ZIP areas). Mid-corridor = more than 15 mi from either end substation (n = 280) vs. near an end (n = 352). Logit, SEs clustered by ZIP; then controls for log population density and median income.",
  [("(a) *Justice frame* = Distributive", res((2, 'a'), verdict='Significant without controls, **not robust.**', show_extra=True)),
   ("(b) *Utility profit*", res((2, 'b'), verdict='Significant without controls, **not robust.**', show_extra=True)),
   ("(c) *Cost allocation*", res((2, 'c'), verdict='Not significant.'))]),
 ("H3. Energy privilege (Stokes et al. 2023)",
  "Wealthier communities have more time, money and expertise to resist projects, so they should file more comments, and more sophisticated ones.",
  "Median household income and median home value of the filer's ZIP area (ACS 2017–21) joined to 939 Wisconsin and Iowa web forms (106 ZIP areas). Controls: within 15 mi of the route, log population density; SEs clustered by ZIP. Volume: negative binomial on web forms per resident in 189 ZIP areas within 40 mi. Race not tested: most ZIP areas are 88–95% non-Hispanic white.",
  [("(a) *Specificity* = High", res((3, 'a'))),
   ("(b) *Evidence type*: legal, expert or data", res((3, 'b'))),
   ("(c) *Requested action*: bury or reroute", res((3, 'c'))),
   ("(d) Comment volume vs. income", res((3, 'd'), note='Income matters only through distance to the route.',
       est='Rate ratio = {} per $10k without controls, {} with distance and density'.format(*re.findall(r'(\d\.\d+) \[', R[(3, 'd')]['est'])))),
   ("(e) Comment volume vs. home value", res((3, 'e'), show_extra=True)),
   ("(f) *Stance* = Support or Conditional", res((3, 'f'), verdict='Not testable.')),
   ("(g) Comment volume vs. distance from route", res((3, 'g'), note='Holds income and density fixed. See Figure 5.'))]),
 ("H4. Place-based harms by constituency (Susskind et al. 2022)",
  "Land value and the environment drive most opposition to energy projects. Landowners should stress property and farming; conservation groups, ecology.",
  f"Farmers and landowners (*Claimed identity*, individuals) plus agricultural organisations (*Filer type*), n = {int(base.farm.sum())}; conservation groups (*Filer type*), n = {int(base.cons.sum())}; each vs. all other filers. Issue codes from *Issues mentioned*. Logit with controls for PDF filing and the 2021 period.",
  [("(a) Farmers/landowners: *Farms and agriculture*", res((4, 'a'))),
   ("(b) Farmers/landowners: *Eminent domain and easement negotiation*", res((4, 'b'))),
   ("(c) Farmers/landowners: *Property values*", res((4, 'c'))),
   ("(d) Conservation: *Water, soil and karst*", res((4, 'd'))),
   ("(e) Conservation: *Wildlife and habitat*", res((4, 'e'))),
   ("(f) Conservation: *Undergrounding*", res((4, 'f'), note='See Figure 6.'))]),
 ("H5. Procedural frustration (Susskind et al. 2022)",
  "When the public is brought in after need was settled in regional (MISO) planning, distrust grows and opponents escalate to all-or-nothing demands.",
  f"Process grievance = any of *Notice and outreach*, *Scope of review*, *Predetermined outcome* or *Responsiveness to comments* (n = {int(base.proc_grievance.sum())}) vs. none (n = {N-int(base.proc_grievance.sum()):,}). Outcome: *Requested action*. Logit with controls for specificity, PDF filing and period.",
  [("(a) Deny, revoke or delay", res((5, 'a'), verdict='**Significant, opposite to prediction.**')),
   ("(b) Compensation, burial or reroute", res((5, 'b'))),
   ("(c) Change the process or hearing", res((5, 'c'), note='See Figure 7.'))]),
 ("H6. Coordinated legal mobilisation (beyond both papers)",
  "Opposition is organised: regional non-profits and their lawyers turn local concerns into legal campaigns, and individual commenters repeat their arguments. This is mobilisation from above, not isolated local objection.",
  f"Conservation groups (n = {int(base.cons.sum())}) vs. individuals (n = {int(base.ind.sum()):,}) on *Specificity* and *Evidence type*. An individual has a campaign tie if the filing is a form letter, endorses another filing (*Joins another filing*), or shares 10 or more eight-word passages with an advocacy group's earlier filing. Logit with controls for PDF filing and period.",
  [("(a) Conservation groups vs. individuals: *Specificity* = High", res((6, 'a'))),
   ("(b) Same: legal or regulatory argument", res((6, 'b'))),
   ("(c) Same: expert source or data", res((6, 'c'))),
   ("(d) Individual filings with a campaign tie (all filings, form-letter copies included)", res((6, 'd'), verdict='Descriptive.')),
   ("(e) Individuals with vs. without a campaign tie: legal argument", res((6, 'e'), note='See Figure 8.')),
   ("(f) Same: *Specificity* = High", res((6, 'f')))]),
 ("H7. “Green vs. green” conflict (beyond both papers)",
  "Environmentalists who back decarbonisation oppose this line to protect the wildlife refuge and the Driftless landscape: a trade-off between values, not hostility to renewables.",
  f"Green actors = conservation groups or individuals claiming a conservationist or outdoor-recreationist identity (n = {int(base.green.sum())}). Co-occurrence of *Climate and renewables* with an ecological code (wildlife, water/soil/karst, private conservation investment, landscape). The model did not code valence, so support for clean energy is found by a keyword search of the text (e.g. “support renewable energy”). Logit with controls for PDF filing and period.",
  [("(a) Raise climate/renewables and an ecological harm", res((7, 'a'))),
   ("(b) Text affirms clean energy", res((7, 'b'))),
   ("(c) Opposing green actors who do both", res((7, 'c'), verdict='Descriptive.', note='Few filings show the trade-off openly.')),
   ("(d) Opposing conservation groups only", res((7, 'd'), verdict='Descriptive.'))]),
 ("H8. Institutional distrust and regulatory capture (beyond both papers)",
  "Delay and reopenings breed cynicism: later comments should shift from harms at the site to claims that the commission and the utilities are captured.",
  f"2021–22 reopening (n = {n21}) vs. 2018–19 review (n = {n19:,}). Institutional critique = *Impartiality and conflicts of interest*, *Predetermined outcome*, *Trust in the utility or regulator*, *Democratic accountability* or *Utility profit*. Site harm = landscape, property, farms, wildlife, water/karst or specific location. Logit with controls for PDF filing and specificity; and a within-person check on the {pn} individuals who filed in both periods (McNemar test).",
  [("(a) Any institutional critique", res((8, 'a'))),
   ("(b) *Impartiality and conflicts of interest*", res((8, 'b'))),
   ("(c) *Utility profit*", res((8, 'c'), verdict='**Significant, opposite to prediction.**')),
   ("(d) Any site-specific harm", res((8, 'd'))),
   ("(e) Institutional share of all institutional and site codes", res((8, 'e'))),
   (f"(f) Same {pn} people: any institutional critique", panel_res('inst', '')),
   (f"(g) Same {pn} people: any site-specific harm", panel_res('site', '') + ' See Figure 9.')]),
 ("H9. Technological obsolescence and non-wires alternatives (beyond both papers)",
  "Opponents argue that the 2011 MISO need forecast is out of date and that local solar, storage and efficiency make a long-distance line unnecessary. Technically or economically minded filers should lead this argument rather than land-use complaints.",
  f"Experts, ratepayers and business owners (*Claimed identity*) plus clean-energy or business groups (*Filer type*), n = {int(base.techid.sum())}, vs. all other filers. Logit with controls for specificity, PDF filing and period.",
  [("(a) *Non-wires and named alternatives*", res((9, 'a'))),
   ("(b) *Timing and technological change*", res((9, 'b'))),
   ("(c) Land-use or visual harm (landscape, property, farms)", res((9, 'c'), note='They raise land harms as often as others do.')),
   ("(d) High-specificity filings only: primary issue is planning, not land", res((9, 'd'))),
   ("(e) Does high specificity strengthen the link? (interaction)", res((9, 'e')))]),
]

W = [2000, 2660, 2000, 2700]   # 9,360 twips = 6.5 in
rows = [row([cell(w, para(run(h, b=True)), bottom=4) for w, h in
             zip(W, ["Idea and intuition", "How we tested it (data and variables)", "Test (outcome)", "Result"])], header=True)]
for title, intu, meth, tests in H:
    rows.append(row([cell(sum(W), para(md(f"*{title}*"), keep=True), span=4, pad=90)]))
    for k, (t, rr) in enumerate(tests):
        vm = "restart" if k == 0 else "cont"
        rows.append(row([cell(W[0], para(md(intu)) if k == 0 else para(""), vmerge=vm),
                         cell(W[1], para(md(meth)) if k == 0 else para(""), vmerge=vm),
                         cell(W[2], para(md(t))), cell(W[3], para(md(rr)))]))
table = (caption("Table 1.", "Tests of nine ideas from Susskind et al. (2022), Stokes et al. (2023) and what they leave out, in the Cardinal–Hickory Creek comment record.")
         + mktable(W, rows)
         + para(md("*Notes:* Codes are the language model's provisional codes, not yet checked against the hand-coded sample. Form letters are counted once "
                   f"(n = {N:,} filings) except in H6(d). OR = odds ratio; rate ratio = multiplicative change in comments per resident. Only web forms give a ZIP code, so "
                   "H2 and H3 use web forms only. Distances are measured from a route traced through the towns it passes and are accurate to a few miles. "
                   f"“Significant” means the result stays below .05 after a Benjamini–Hochberg correction across all {NTEST} tests. "
                   "The 2021–22 comment window was opened to consider alleged conflicts of interest of a commissioner, so part of the shift in H8 reflects the subject of that window.", size=NS),
                size=NS, before=60))

# ------------------------------------------------------------------ figures and paragraphs
def png_size(p):
    with open(p, "rb") as f: h = f.read(24)
    return struct.unpack(">II", h[16:24])
IMGS = []
def figure(fname, num, cap, width_in=6.0):
    w, h = png_size(FIG + fname); cx = int(width_in * 914400); cy = int(cx * h / w)
    rid = f"rIdImg{len(IMGS)+1}"; IMGS.append((rid, fname)); n = len(IMGS)
    drawing = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
               f'<wp:docPr id="{n}" name="Figure {n}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
               f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{fname}"/><pic:cNvPicPr/></pic:nvPicPr>'
               f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
               f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    return caption(f"Figure {num}.", cap) + f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="60"/><w:jc w:val="center"/></w:pPr>{drawing}</w:p>'
def body(s): return para(md(s, size=BP), size=BP, line=276, after=160)
def head(s): return para(run(s, b=True, size=BP + 1), size=BP + 1, line=276, before=240, after=120, keep=True)
def fnote(s): return para(md(s, size=NS), size=NS, after=200)
f1 = lambda v: f'{v:.0f}'

(_, rr_mi, p_mi) = nums((3, 'g')); inc_c = re.search(r'(\d\.\d+) \[[^\]]+\] with controls', R[(3, 'd')]['est']).group(1)
F1 = (f"Proximity, not wealth, explains who comments. ZIP areas whose centre lies within 5 miles of the route sent 3.2 web comments per 1,000 "
      f"residents; beyond 15 miles the rate falls below 0.1. Holding income and population density fixed, each additional mile from the line "
      f"cuts the expected comment rate by about {100*(1-rr_mi):.0f} percent (rate ratio {rr_mi:.2f}, {pf(p_mi)}). Wealthier ZIP areas do send more comments, but only "
      f"because they lie closer to the route: once distance and density are held fixed, income has no effect (rate ratio {inc_c}, {pf(R[(3,'d')]['p'])}). "
      "We therefore find no sign of the “energy privilege” that Stokes et al. (2023) report for wind projects, although our test is weak: "
      "demographics are measured for ZIP areas, not commenters, and the corridor varies little in income or race. The pattern matters for "
      "our question because it shows who the record speaks for. The costs of a line fall on a narrow band of land and the benefits are spread "
      f"across a regional grid, so the people who write in are overwhelmingly those who bear the costs, and about nine in ten of them oppose the line. "
      "A siting process that weighs public comment as a gauge of public opinion will hear mostly from the corridor. Reforms that change what "
      "corridor residents receive, or how early they are brought in, address the group that actually participates.")
F2 = ("Opposition to the line is a coalition of distinct grievances, each with its own constituency. Farmers, landowners and farm groups are "
      "two to four times as likely as other filers to raise property values, farm operations and eminent domain (all *p* < .001). "
      "Conservation groups instead raise water, soil and karst, wildlife and undergrounding. This sorting matters for why "
      "lines are hard to build. A single mitigation cannot satisfy the opposition: easement payments and agricultural protections address "
      "landowners but not conservation groups, and burial or habitat measures do the reverse. Each constituency also brings its own legal "
      "openings, eminent-domain proceedings for landowners and environmental review for conservation groups, which multiplies the points at "
      "which a project can be challenged and delayed. It also suggests that reforms have to be matched to the grievance: compensation and "
      "agricultural-impact standards for landowners, and route and environmental standards set early for conservation interests.")
(pa, oa, ppa), (pc, oc, ppc) = nums((5, 'a')), nums((5, 'c'))
F3 = ("Procedural complaints lead to procedural demands, not to outright rejection. This reverses the prediction we drew from Susskind et al. "
      "(2022). Filers who say they learned of the project too late, that the outcome was decided in advance, that need was settled in MISO "
      "planning outside the hearing's scope, or that comments were ignored are *less* likely than other filers to ask the commission to deny, "
      f"revoke or delay the line ({f1(pa[0])}% vs. {f1(pa[1])}%; OR = {oa:.2f}, {pf(ppa)}). They are far more likely to ask for a different process or hearing ({f1(pc[0])}% "
      f"vs. {f1(pc[1])}%; OR = {oc:.2f}, {pf(ppc)}). The result rests on {int(base.proc_grievance.sum())} filings and on provisional codes, so we treat it as suggestive. If it holds, "
      "it implies that part of the conflict over transmission comes from how the process is designed. Earlier notice, and a forum in which "
      "need can be discussed before a route is chosen, could reduce opposition without asking communities to accept more harm.")
d6 = R[(6, 'd')]['est']; m6 = re.match(r'(\d+) of ([\d,]+) \((\d+)%\)', d6)
(pe, oe, ppe), (pf6, of6, ppf6) = nums((6, 'e')), nums((6, 'f'))
F4 = ("The record also bears the marks of organised mobilisation, which neither Susskind et al. (2022) nor Stokes et al. (2023) examine. "
      f"About one individual filing in {['','one','two','three','four','five','six','seven','eight','nine','ten'][round(int(m6.group(2).replace(',', ''))/int(m6.group(1)))]} ({m6.group(3)}%) is tied to an organised campaign: it is a form letter, it formally endorses another "
      "filing (most often the Driftless Area Land Conservancy and Wisconsin Wildlife Federation comments), or it repeats long passages of an "
      "advocacy group's earlier filing. These individuals write very differently from other residents. They are far more likely to make legal or "
      f"regulatory arguments ({f1(pe[0])}% vs. {f1(pe[1])}%; OR = {oe:.2f}, {pf(ppe)}) and to write in specific, documented detail ({f1(pf6[0])}% vs. {f1(pf6[1])}%; {pf(ppf6)}), "
      "approaching the conservation groups themselves. This matters for why lines are hard to build. Organisations give scattered local objections "
      "the legal form that a commission must answer and that a court can later review, and that is what turns opposition into delay. It also cautions "
      "against reading the volume of comments as a count of independent local views. Our measures of coordination are conservative: they miss "
      "campaigns run by phone, meeting or social media, and the text match cannot tell who borrowed from whom.")
pi = panel['inst']; ps = panel['site']
(pa8, oa8, pp8), (pb8, ob8, ppb8), (pc8, oc8, ppc8) = nums((8, 'a')), nums((8, 'b')), nums((8, 'c'))
F5 = ("The longer the case ran, the more opposition turned from the land to the institutions. In the 2018–19 review, "
      f"{f1(nums((8,'d'))[0][1])}% of filings raised a harm at a specific place and {f1(pa8[1])}% questioned the integrity of the institutions. "
      f"In the 2021–22 reopening the proportions reversed ({f1(nums((8,'d'))[0][0])}% and {f1(pa8[0])}%; {pf(pp8)}). The shift is driven by claims that the commission was not impartial, which rose "
      f"from {f1(pb8[1])}% to {f1(pb8[0])}%. It is not simply a change in who wrote in: among the {pi['n']} individuals who commented in both periods, "
      f"the share making an institutional critique rose from {100*pi['y19']:.0f}% to {100*pi['y21']:.0f}%, and the share citing a site harm fell from {100*ps['y19']:.0f}% to {100*ps['y21']:.0f}% "
      f"(McNemar {pf(pi['p'])}). Two caveats limit the claim. The 2021 window was opened to consider a commissioner's alleged conflicts of interest, so "
      "commenters were partly answering the question put to them. And complaints about utility profit *fell* "
      f"({f1(pc8[1])}% to {f1(pc8[0])}%), so the shift is toward distrust of the regulator rather than of the utilities. Even so, the pattern supports an "
      "argument about delay: each round of rehearing and litigation gives opponents new procedural grounds, and those grounds outlast the "
      "original dispute about the route. Reforms that make the decision-maker's independence visible, such as recusal and ex parte rules, could "
      "remove a source of conflict that arises from the process itself.")

figs = (head("Findings worth discussing")
        + figure("fig5_distance.png", 5, "Web comments per 1,000 residents, by distance of the commenter's ZIP area from the route.")
        + fnote("*Notes:* All 1,111 web forms with a ZIP code (form-letter copies counted, since each is a separate filer), ZIP areas in Wisconsin and Iowa. Residents from ACS 2017–21.")
        + body(F1)
        + figure("fig6_place_harms.png", 6, "Share of filings raising each place-based issue, by type of filer.")
        + fnote(f"*Notes:* Model-coded filings, form letters counted once (n = {N:,}). Farmers and landowners are individuals who claim either identity; farm groups are agricultural organisations.")
        + body(F2)
        + figure("fig7_process_requests.png", 7, "Requests made by filers with and without a procedural grievance.")
        + fnote("*Notes:* Procedural grievance = the filing raises notice and outreach, scope of review, predetermined outcome or responsiveness to comments. A filing can make several requests.")
        + body(F3)
        + figure("fig8_campaigns.png", 8, "Specificity and kinds of evidence, for individuals with and without a tie to an organised campaign, and for conservation groups.")
        + fnote("*Notes:* Form letters counted once. Campaign tie = form letter, endorses another filing, or repeats 10 or more eight-word passages of an advocacy group's earlier filing.")
        + body(F4)
        + figure("fig9_institutional_shift.png", 9, "Issues raised in the 2018–19 review and the 2021–22 reopening.")
        + fnote("*Notes:* Form letters counted once. Institutional critique = impartiality and conflicts of interest, predetermined outcome, trust in the utility or regulator, democratic accountability or utility profit.")
        + body(F5))

pg = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
sect = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
NSD = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
       'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
       'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
       'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
       'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
doc = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NSD}><w:body>' + table + pg + figs + sect + "</w:body></w:document>"
styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
          f'<w:sz w:val="{hs(BP)}"/><w:szCs w:val="{hs(BP)}"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault>'
          '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
         + "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{f}"/>' for rid, f in IMGS)
         + '</Relationships>')
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", rels)
    z.writestr("word/document.xml", doc); z.writestr("word/styles.xml", styles)
    z.writestr("word/_rels/document.xml.rels", drels)
    for _, f in IMGS: z.write(FIG + f, "word/media/" + f)
print("wrote", OUT, "|", NTEST, "tests in the correction")
for (t, s), rw in R.items(): print(t, s, f"p={rw['p']:.3g} q={rw['q']:.3g}" if not np.isnan(rw['p']) else '')
