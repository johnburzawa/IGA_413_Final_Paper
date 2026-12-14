import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd,numpy as np,statsmodels.formula.api as smf,statsmodels.api as sm,warnings,json
from scipy.stats import fisher_exact
from statsmodels.stats.multitest import multipletests
warnings.filterwarnings('ignore')
d=pd.read_pickle('d.pkl'); g=pd.read_pickle('g.pkl'); z=pd.read_pickle('zcta.pkl')
iss=lambda df,c: df['Issues: mentioned_l'].apply(lambda l:c in l).astype(int)
F=lambda df,col,v: df[col+'_l'].apply(lambda l:v in l).astype(int)
R=[]
def add(test,sub,desc,est,p,extra=''): R.append(dict(test=test,sub=sub,desc=desc,est=est,p=float(p),extra=extra))
def fx(mask,y):
    a,b,c,e=y[mask].sum(),mask.sum(),y[~mask].sum(),(~mask).sum(); o,p=fisher_exact([[a,b-a],[c,e-c]])
    return a,b,c,e,o,p
ci=lambda m,v:f'{np.exp(m.params[v]):.2f} [{np.exp(m.conf_int().loc[v,0]):.2f}, {np.exp(m.conf_int().loc[v,1]):.2f}]'
d['period21']=d['Comment period'].astype(str).str.contains('2021|2022|2024').astype(int); d['pdf']=1-d.web
# ---- 1 jurisdiction
lg=(F(d,'Filer type','Local government')|F(d,'Filer type','Elected official'))==1
y=iss(d,'Local land-use plans and local control'); a,b,c,e,o,p=fx(lg,y); add(1,'a','local land-use',f'{a}/{b} ({100*a/b:.0f}%) vs {c}/{e} ({100*c/e:.1f}%); OR {o:.1f}',p)
y=iss(d,'Democratic accountability'); a,b,c,e,o,p=fx(lg,y); add(1,'b','dem acct',f'{a}/{b} ({100*a/b:.0f}%) vs {c}/{e} ({100*c/e:.0f}%)',p)
y=iss(d,'Regional planning')|iss(d,'Scope of review'); a,b,c,e,o,p=fx(lg,y); add(1,'c','regional/scope',f'{a}/{b} ({100*a/b:.0f}%) vs {c}/{e} ({100*c/e:.0f}%)',p)
# ---- 2 distributive mid corridor
c2=g[(g.d_route<=10)&(g.Stance=='Oppose')].copy(); c2['mid']=(c2.d_end>15).astype(int); c2['UP']=c2['Utility profit']; c2['CA']=c2['Cost allocation']
kw=dict(cov_type='cluster',cov_kwds={'groups':c2.zip.astype('category').cat.codes})
for sub,yv,lab in [('a','distF','distributive'),('b','UP','utility profit'),('c','CA','cost allocation')]:
    m0=smf.logit(f'{yv} ~ mid',data=c2).fit(disp=0,**kw); m1=smf.logit(f'{yv} ~ mid + ldens + inc10',data=c2).fit(disp=0,**kw)
    add(2,sub,lab,f'{100*c2[c2.mid==1][yv].mean():.0f}% vs {100*c2[c2.mid==0][yv].mean():.0f}%; OR {ci(m0,"mid")}',m0.pvalues['mid'],f'controls: OR {ci(m1,"mid")}, p={m1.pvalues["mid"]:.2f}')
# ---- 3 energy privilege
g['hv100']=g.homeval/1e5; g['oppose']=(g.Stance=='Oppose').astype(int); g['support']=g.Stance.isin(['Support','Conditional']).astype(int)
kw=dict(cov_type='cluster',cov_kwds={'groups':g.zip.astype('category').cat.codes})
for sub,yv,lab in [('a','spec_hi','high specificity'),('b','legal_expert','legal/expert/data evidence'),('c','tech_remedy','bury or reroute')]:
    m0=smf.logit(f'{yv} ~ inc10',data=g).fit(disp=0,**kw); m1=smf.logit(f'{yv} ~ inc10 + near + ldens',data=g).fit(disp=0,**kw); mh=smf.logit(f'{yv} ~ hv100 + near + ldens',data=g).fit(disp=0,**kw)
    add(3,sub,lab,f'OR per $10k {ci(m1,"inc10")}',m1.pvalues['inc10'],f'no controls p={m0.pvalues["inc10"]:.2f}; home value p={mh.pvalues["hv100"]:.2f}')
c=pd.read_excel(ROOT+'data/5-CE-146_Public_Comments_Analysis.xlsx',sheet_name='Comments')
c=c[c.Format.astype(str).str.contains('Web',case=False)]; c['zip']=c.ZIP.astype(str).str.extract(r'(\d{5})')[0]
zz=z[(z['pop']>200)&z.index.str[:2].isin(['53','54','52'])].copy()
zz['n']=c.groupby('zip').size().reindex(zz.index).fillna(0)
zz['inc10']=zz.inc/1e4; zz['hv100']=zz.homeval/1e5; zz['ldens']=np.log(zz.dens); zz['lpop']=np.log(zz['pop'])
zz=zz.dropna(subset=['inc10','hv100','ldens']); s=zz[zz.d_route<=40].copy(); s3=s.drop(s.n.nlargest(3).index)
nb=lambda f,df: smf.negativebinomial(f,data=df,offset=df.lpop).fit(disp=0,maxiter=300)
m0=nb('n ~ inc10',s); m1=nb('n ~ inc10 + d_route + ldens',s)
add(3,'d','volume~income',f'rate ratio per $10k: {ci(m0,"inc10")} raw; {ci(m1,"inc10")} with controls',m1.pvalues['inc10'],f'raw p={m0.pvalues["inc10"]:.3g}')
m1=nb('n ~ hv100 + d_route + ldens',s); m3=nb('n ~ hv100 + d_route + ldens',s3)
add(3,'e','volume~home value',f'rate ratio per $100k {ci(m1,"hv100")}',m1.pvalues['hv100'],f'without 3 highest-filing ZIPs p={m3.pvalues["hv100"]:.2f}')
m1=smf.logit('support ~ inc10 + near + ldens',data=g).fit(disp=0,**kw)
add(3,'f','support share',f'{g.support.sum()} of {len(g)} support or conditional; OR per $10k {ci(m1,"inc10")}',m1.pvalues['inc10'])
# proximity (the driver)
m1=nb('n ~ d_route + inc10 + ldens',s)
add(3,'g','volume~distance',f'rate ratio per mile {ci(m1,"d_route")}',m1.pvalues['d_route'])
# ---- 4 place harms
d['farm']=((F(d,'Filer type','Individual')==1)&((F(d,'Claimed identity','Farmer')==1)|(F(d,'Claimed identity','Landowner')==1)))|(F(d,'Filer type','Agricultural organization')==1)
d['cons']=F(d,'Filer type','Conservation, recreation or environmental group')==1
for sub,grp,code in [('a','farm','Farms and agriculture'),('b','farm','Eminent domain and easement negotiation'),('c','farm','Property values'),('d','cons','Water, soil and karst'),('e','cons','Wildlife and habitat'),('f','cons','Undergrounding')]:
    d['y']=iss(d,code); m=smf.logit(f'y ~ {grp} + pdf + period21',data=d.assign(**{grp:d[grp].astype(int)})).fit(disp=0)
    a,b,cc,e,o,p=fx(d[grp].astype(bool),d.y)
    add(4,sub,f'{grp}:{code}',f'{100*a/b:.0f}% vs {100*cc/e:.0f}%; OR {ci(m,grp)}',m.pvalues[grp],'controls: PDF, 2021 period')
# ---- 5 procedure
d['chg']=F(d,'Requested action','Change the process or hearing')
for sub,yv,lab in [('a','radical','deny/revoke/delay'),('b','negot','compensation/bury/reroute'),('c','chg','change the process')]:
    m=smf.logit(f'{yv} ~ proc_grievance + spec_hi + pdf + period21',data=d).fit(disp=0)
    add(5,sub,lab,f'{100*d[d.proc_grievance==1][yv].mean():.0f}% vs {100*d[d.proc_grievance==0][yv].mean():.0f}%; OR {ci(m,"proc_grievance")}',m.pvalues['proc_grievance'],'controls: specificity, PDF, period')
r=pd.DataFrame(R); r['q']=multipletests(r.p,method='fdr_bh')[1]
pd.set_option('display.width',300,'display.max_colwidth',90); print(r.to_string())
r.to_json('results.json',orient='records'); d.to_pickle('d2.pkl'); s.to_pickle('s40.pkl')
