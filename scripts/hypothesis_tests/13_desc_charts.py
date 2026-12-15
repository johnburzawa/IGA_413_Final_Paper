import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)
# Descriptive Figures 1-4 for the analysis section: the most frequent options of each coded field,
# with the rest gathered into an "Other" bar. Same 1990s textbook style as Figures 5-9.
import pandas as pd, numpy as np, json
from chart_style import *
OUT = ROOT + 'results/writeup/'
d = pd.read_pickle('d3.pkl'); N = len(d)
SHORT = {'Conservation, recreation or environmental group': 'Conservation or environmental group',
         'Neutral/question': 'Neutral or question', 'Organization representative': 'Organisation representative',
         'Outdoor recreationist or visitor': 'Recreationist or visitor', 'None (supports or neutral)': 'None (supports or neutral)',
         'Improve the environmental review': 'Improve environmental review', 'Reroute or use another corridor': 'Reroute or other corridor',
         'Landscape and Driftless character': 'Landscape and Driftless character', 'Tourism, recreation and local economy': 'Tourism, recreation, local economy',
         'Non-wires and named alternatives': 'Non-wires alternatives', 'Health, safety and well-being': 'Health, safety, well-being'}
OTHER = HATCH = dict(facecolor='white', edgecolor='black', hatch='////')

def freq(col, top=None, order=None, skip=()):
    """Share of filings (%) choosing each option. Options beyond `top` are pooled into Other:
    the share of filings that chose at least one of them (so a filing is counted once)."""
    lists = d[col].apply(lambda l: [v for v in l if v not in skip])
    s = lists.explode().dropna().value_counts()
    if order: s = s.reindex(order).dropna()
    rows = [(k, 100 * v / N, False) for k, v in s.items()]
    other = []
    if top and len(rows) > top + 1:
        keep = {k for k, _, _ in rows[:top]}; other = [k for k, _, _ in rows[top:]]
        oth = lists.apply(lambda l: any(v not in keep for v in l)).mean() * 100
        rows = rows[:top] + [(f'Other ({len(other)} options)', oth, True)]
    return rows, other

def panel(ax, rows, title, xmax=100):
    y = np.arange(len(rows))
    for i, (k, v, o) in enumerate(rows):
        ax.barh(i, v, height=0.62, linewidth=0.6, **(OTHER if o else SOLO))
        ax.text(v + 1.2, i, f'{v:.0f}' if v >= 1 else f'{v:.1f}', va='center', fontsize=8, color='black')
    ax.set_yticks(y, [SHORT.get(k, k) for k, _, _ in rows], fontsize=9); ax.invert_yaxis()
    ax.tick_params(axis='y', length=0); ax.set_xlim(0, xmax); ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_title(title, loc='left', fontsize=9.5, style='italic', pad=4)

def figure(panels, fname, xlabel='Share of filings (%)', width=6.0):
    nb = [len(r) for r, _ in panels]
    fig, axes = plt.subplots(len(panels), 1, figsize=(width, 0.24 * sum(nb) + 0.55 * len(panels) + 0.5), dpi=300,
                             gridspec_kw={'height_ratios': nb}, sharex=True)
    axes = np.atleast_1d(axes)
    for ax, (rows, title) in zip(axes, panels): panel(ax, rows, title)
    for ax in axes[:-1]: ax.tick_params(axis='x', labelbottom=False)
    axes[-1].set_xlabel(xlabel)
    fig.tight_layout(h_pad=0.8); fig.savefig(OUT + fname); plt.close()

others = {}
def F(col, top=None, **kw):
    rows, oth = freq(col + '_l' if col + '_l' in d else col, top=top, **kw); others[col] = oth; return rows

d['Specificity_l'] = d.Specificity.apply(lambda v: [v])
# Figure 1: who filed
figure([(F('Filer type', top=4), '(a) Filer type'),
        (F('Stance', order=['Oppose', 'Conditional', 'Neutral/question', 'Support']), '(b) Stance'),
        (F('Claimed identity', top=6), '(c) Identity the writer claims (several allowed)'),
        (F('Tie to the land', top=5), '(d) Tie to the land along the route (several allowed)')], 'fig1_who_filed.png')
# Figure 2: issues raised
figure([(F('Issues: mentioned', top=12), 'Issue codes raised (several allowed; twelve most common)')], 'fig2_issues.png')
# Figure 3: how filings argued
figure([(F('Justice frame', skip=('None',)), '(a) Justice frame (several allowed)'),
        (F('Evidence type', top=6), '(b) Evidence offered (several allowed)'),
        (F('Specificity', order=['High', 'Medium', 'Low']), '(c) Specificity')], 'fig3_how_argued.png')
# Figure 4: what filings objected to and asked for
figure([(F('Object of objection', top=4), '(a) What the filing objects to (several allowed)'),
        (F('Requested action', top=6), '(b) What the filing asks the commission to do (several allowed)')], 'fig4_objections_requests.png')
json.dump(others, open('desc_other.json', 'w'), indent=1)
for k, v in others.items(): print(k, '| Other =', v)
