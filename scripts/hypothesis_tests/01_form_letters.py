import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd, re, collections
c=pd.read_excel(ROOT+'data/5-CE-146_Public_Comments_Analysis.xlsx',sheet_name='Comments')
c['PSC Ref']=c['PSC Ref'].astype(int)
tc=['Text']+[f'Text (cont. {i})' for i in range(2,11)]
c['T']=c[tc].fillna('').astype(str).agg(''.join,axis=1)
def period(p):
    if p.startswith('07/01/2021') or p.endswith('(2021)') or p.endswith('(2022)'): return '2021–2022 reopening'
    if p.endswith('(2024)'): return '2024'
    return '2018–2019 review'
c['Phase']=c['Comment period'].map(period)
# template groups among web forms: sentences of 15+ words shared by 3+ filings
w=c[c.Format=='web form']
norm=lambda s: re.sub(r'[^a-z0-9 ]','',s.lower()).strip()
sent2=collections.defaultdict(set)
for _,r in w.iterrows():
    for s in re.split(r'(?<=[.!?])\s+|\n+',r['T']):
        n=norm(s)
        if len(n.split())>=15: sent2[n].add(r['PSC Ref'])
parent={}
def f(x):
    while parent.setdefault(x,x)!=x: x=parent[x]
    return x
for s,refs in sent2.items():
    if len(refs)>=3:
        refs=list(refs)
        for r in refs[1:]: parent[f(r)]=f(refs[0])
groups=collections.defaultdict(list)
for r in parent: groups[f(r)].append(r)
groups={k:v for k,v in groups.items() if len(v)>=3}
gid={}
for i,(k,v) in enumerate(sorted(groups.items(),key=lambda kv:-len(kv[1])),1):
    for r in v: gid[r]=f'T{i:02d}'
c['Template group']=c['PSC Ref'].map(gid)
c['Template size']=c['Template group'].map(c['Template group'].value_counts())
c.to_pickle('all.pkl')
print('templates:',len(groups),'filings in templates:',sum(len(v) for v in groups.values()), 'sizes:',sorted([len(v) for v in groups.values()],reverse=True))
dedup=c[c['Template group'].isna() | ~c.duplicated('Template group')]
for name,df in [('All filings',c),('Templates counted once',dedup)]:
    t=df.groupby('Phase').size(); r=df[df['Reliable text (1/0)']==1].groupby('Phase').size()
    print(name, dict(t), 'reliable', dict(r), 'total',len(df))
