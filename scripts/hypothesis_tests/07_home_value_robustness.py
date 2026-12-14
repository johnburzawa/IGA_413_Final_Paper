import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd,numpy as np,statsmodels.formula.api as smf,warnings;warnings.filterwarnings('ignore')
z=pd.read_pickle('zcta.pkl')
c=pd.read_excel(ROOT+'data/5-CE-146_Public_Comments_Analysis.xlsx',sheet_name='Comments')
c=c[c.Format.astype(str).str.contains('Web',case=False)]; c['zip']=c.ZIP.astype(str).str.extract(r'(\d{5})')[0]
zz=z[(z['pop']>200)&z.index.str[:2].isin(['53','54','52'])].copy()
zz['n']=c.groupby('zip').size().reindex(zz.index).fillna(0)
zz['inc10']=zz.inc/1e4; zz['hv100']=zz.homeval/1e5; zz['ldens']=np.log(zz.dens); zz['lpop']=np.log(zz['pop'])
zz=zz.dropna(subset=['inc10','hv100','ldens'])
for R in [15,40]:
  s=zz[zz.d_route<=R]
  print(R,'mi: corr', s[['homeval','inc','ldens','d_route']].corr().round(2).loc[['homeval','inc']].to_dict('index'))
  for lab,ss in [('all',s),('excl >1000/sqmi',s[s.dens<1000]),('excl top-3 filing ZIPs',s.drop(s.n.nlargest(3).index))]:
    for f in ['n ~ hv100 + d_route + ldens','n ~ inc10 + d_route + ldens','n ~ inc10 + hv100 + d_route + ldens']:
      m=smf.negativebinomial(f,data=ss,offset=ss.lpop).fit(disp=0,maxiter=200)
      print(f'  {lab:22s} {f:38s}',' '.join(f'{v} RR {np.exp(m.params[v]):.2f} p={m.pvalues[v]:.3f}' for v in ['inc10','hv100'] if v in f))
print(zz[zz.d_route<=15].nlargest(5,'n')[['n','pop','inc','homeval','d_route','dens']].round(0))
