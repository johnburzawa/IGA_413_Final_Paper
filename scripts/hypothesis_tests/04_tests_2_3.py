import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from scipy.stats import fisher_exact, spearmanr
import statsmodels.formula.api as smf, statsmodels.api as sm
pd.set_option('display.width',250)
d=pd.read_pickle('d.pkl'); z=pd.read_pickle('zcta.pkl')
iss=lambda c: d['Issues: mentioned_l'].apply(lambda l:c in l).astype(int)
F=lambda col,val: d[col+'_l'].apply(lambda l: val in l).astype(int)
# T5 follow-up: what do process-grievance filers ask for?
print('T5 follow-up: requests of filers with notice/scope/predetermined/responsiveness grievance')
print(d[d.proc_grievance==1]['Requested action_l'].explode().value_counts().to_string())
print('rest:'); print((d[d.proc_grievance==0]['Requested action_l'].explode().value_counts()/ (d.proc_grievance==0).sum()).round(2).head(6).to_string())
d['zip']=d['ZIP'].astype(str).str.extract(r'(\d{5})')[0]
g=d[d.web.eq(1)&d.zip.notna()].merge(z,left_on='zip',right_index=True,how='inner')
print('\nweb filings with ZIP matched to Census:',len(g),'of',d.web.sum(),'| WI:',(g.State=='WI').sum())
g=g[g.State.isin(['WI','IA'])].copy()
for c in ['Cost allocation','Utility profit','Generation source','Host-community benefits','Farms and agriculture','Property values','Landscape and Driftless character','Undergrounding','Existing corridors and alternate routes']:
    g[c]=g['Issues: mentioned_l'].apply(lambda l,c=c:c in l).astype(int)
g['distF']=g['Justice frame_l'].apply(lambda l:'Distributive' in l).astype(int)
g['dband']=pd.cut(g.d_route,[-1,5,15,40,1e9],labels=['<=5 mi','5-15','15-40','>40'])
print(g.dband.value_counts().sort_index().to_string())
# ---------- T2
print('\n========== TEST 2: corridor middle vs near endpoints (filings within 10 mi of route, opponents)')
c=g[(g.d_route<=10)&(g.Stance=='Oppose')].copy()
c['mid']=(c.d_end>15).astype(int)
print('near endpoint (<=15 mi of a substation end):',(c.mid==0).sum(),' mid-corridor:',c.mid.sum())
rows=[]
for y in ['distF','Cost allocation','Utility profit','Generation source','Host-community benefits','Landscape and Driftless character','Property values']:
    a=c[c.mid==1][y]; b=c[c.mid==0][y]; o,p=fisher_exact([[a.sum(),len(a)-a.sum()],[b.sum(),len(b)-b.sum()]])
    rows.append([y,round(100*a.mean(),1),round(100*b.mean(),1),round(o,2),round(p,3)])
print(pd.DataFrame(rows,columns=['outcome','mid %','end %','OR','p']).to_string(index=False))
print('\nall WI/IA web opponents by distance band (% with outcome):')
o=g[g.Stance=='Oppose']
print(o.groupby('dband')[['distF','Cost allocation','Utility profit','Landscape and Driftless character','Property values']].mean().mul(100).round(1).assign(n=o.dband.value_counts()).to_string())
# ---------- T3
print('\n========== TEST 3: place income / whiteness')
g['spec_hi']=(g.Specificity=='High').astype(int)
g['legal_expert']=g['Evidence type_l'].apply(lambda l:bool({'Legal or regulatory argument','Expert or official source','Data or studies'}&set(l))).astype(int)
g['legal']=g['Evidence type_l'].apply(lambda l:'Legal or regulatory argument' in l).astype(int)
g['tech_remedy']=g['Requested action_l'].apply(lambda l:bool({'Bury the line','Reroute or use another corridor'}&set(l))).astype(int)
g['linc']=np.log(g.inc); g['inc10']=g.inc/10000; g['white10']=g.white*10; g['ldens']=np.log(g.dens); g['near']=(g.d_route<=15).astype(int)
print(g[['inc','white','homeval']].describe().round(2).to_string())
print('ZIPs:',g.zip.nunique())
g['incq']=pd.qcut(g.inc,4,labels=['Q1 low','Q2','Q3','Q4 high'])
print(g.groupby('incq')[['spec_hi','legal_expert','legal','tech_remedy']].mean().mul(100).round(1).assign(n=g.incq.value_counts(),med_inc=g.groupby('incq').inc.median()).to_string())
g['wq']=pd.qcut(g.white.rank(method='first'),3,labels=['least white','mid','most white'])
print(g.groupby('wq')[['spec_hi','legal_expert','legal','tech_remedy']].mean().mul(100).round(1).assign(n=g.wq.value_counts(),white=g.groupby('wq').white.median().round(3)).to_string())
res=[]
for y in ['spec_hi','legal_expert','legal','tech_remedy']:
    m=smf.logit(f'{y} ~ inc10 + white10 + near + ldens',data=g).fit(disp=0,cov_type='cluster',cov_kwds={'groups':g.zip.astype('category').cat.codes})
    for v in ['inc10','white10','near','ldens']: res.append([y,v,round(np.exp(m.params[v]),3),round(m.pvalues[v],3)])
print(pd.DataFrame(res,columns=['outcome','term','OR','p']).to_string(index=False))
print('(inc10 = per $10k median household income; white10 = per 10 pts non-Hispanic white share; SEs clustered by ZIP)')
# Stokes-style: where do filings come from? ZIP-level rates, WI ZIPs within 40 mi of route
print('\n--- Stokes-style: filings per 1,000 residents by ZIP (WI/IA ZCTAs within 40 mi of route)')
zz=z[(z.d_route<=40)&(z['pop']>200)].copy(); zz=zz[zz.index.str[:2].isin(['53','54','52'])]
cnt=g.groupby('zip').size(); zz['n']=cnt.reindex(zz.index).fillna(0)
zz['inc10']=zz.inc/10000; zz['white10']=zz.white*10; zz['ldens']=np.log(zz.dens); zz['lpop']=np.log(zz['pop'])
zz=zz.dropna(subset=['inc10','white10','ldens'])
nb=smf.glm('n ~ inc10 + white10 + d_route + ldens',data=zz,family=sm.families.NegativeBinomial(alpha=1.0),offset=zz.lpop).fit()
print(pd.DataFrame({'rate ratio':np.exp(nb.params),'p':nb.pvalues}).round(3).to_string()); print('ZCTAs:',len(zz),' with >=1 filing:',(zz.n>0).sum())
zz['rate']=1000*zz.n/zz['pop']
print('spearman rate~inc',spearmanr(zz.rate,zz.inc), ' rate~white',spearmanr(zz.rate,zz.white),' rate~dist',spearmanr(zz.rate,zz.d_route))
g.to_pickle('g.pkl'); zz.to_pickle('zz.pkl')
