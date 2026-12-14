import pandas as pd, numpy as np, re
P=ROOT
d=pd.read_excel(P+'results/5-CE-146_CODED.xlsx',sheet_name=1)
d=d[(d['Coded by']=='claude-haiku-5-5')&~d['Check notes'].astype(str).str.contains('Superseded')].copy()   # drop superseded versions
a=pd.read_pickle('all.pkl')[['PSC Ref','Template group']]
a['PSC Ref']=a['PSC Ref'].astype(str)
d['ref']=d['PSC Ref'].astype(str).str.replace(r'\.0$','',regex=True)
d=d.merge(a.rename(columns={'PSC Ref':'ref'}),on='ref',how='left')
d=d.sort_values('Received')
d['tg']=d['Template group']
full=d.copy()                                   # every model-coded filing, form-letter copies included
d=d[d.tg.isna()|~d.duplicated('tg')]            # form letters counted once
def L(s): return [x.strip() for x in str(s).split(';') if x.strip() and str(s)!='nan']
for c in ['Filer type','Claimed identity','Tie to the land','Stance','Object of objection','Issues: mentioned','Evidence type','Justice frame','Requested action']:
    d[c+'_l']=d[c].apply(L)
def has(col,val): return d[col+'_l'].apply(lambda l: val in l).astype(int)
d['web']=(d['Format'].astype(str).str.contains('Web',case=False)).astype(int)
