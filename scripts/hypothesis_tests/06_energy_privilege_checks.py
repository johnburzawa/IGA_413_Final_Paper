import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
import statsmodels.formula.api as smf, statsmodels.api as sm
from scipy.stats import spearmanr
pd.set_option('display.width',250)
g=pd.read_pickle('g.pkl'); z=pd.read_pickle('zcta.pkl')
g['lhv']=np.log(g.homeval); g['hv100']=g.homeval/1e5
cl=lambda df:{'groups':df.zip.astype('category').cat.codes}
def run(df,y,terms):
    out=[]
    for t in terms:
        for ctrl in ['', ' + near + ldens']:
            m=smf.logit(f'{y} ~ {t}{ctrl}',data=df).fit(disp=0,cov_type='cluster',cov_kwds=cl(df))
            lo,hi=np.exp(m.conf_int().loc[t])
            out.append([y,t,'distance+density' if ctrl else 'none',round(np.exp(m.params[t]),2),f'{lo:.2f}-{hi:.2f}',round(m.pvalues[t],3)])
    return out
print('=== A. Filing-level, income only (WI/IA web forms, n=%d, %d ZIPs)'%(len(g),g.zip.nunique()))
rows=[]
for y in ['spec_hi','legal_expert','legal','tech_remedy']: rows+=run(g,y,['inc10','hv100'])
print(pd.DataFrame(rows,columns=['outcome','wealth measure','controls','OR','95% CI','p']).to_string(index=False))
print('inc10 = per $10k median household income; hv100 = per $100k median home value')
# ---- B. Volume: ALL web forms (form-letter copies included: each is a person filing)
c=pd.read_excel(ROOT+'data/5-CE-146_Public_Comments_Analysis.xlsx',sheet_name='Comments')
c=c[c.Format.astype(str).str.contains('Web',case=False)]
c['zip']=c.ZIP.astype(str).str.extract(r'(\d{5})')[0]
print('\n=== B. Volume: web forms',len(c),'with ZIP',c.zip.notna().sum())
zz=z[(z['pop']>200)&z.index.str[:2].isin(['53','54','52'])].copy()
zz['n']=c.groupby('zip').size().reindex(zz.index).fillna(0)
zz['inc10']=zz.inc/10000; zz['hv100']=zz.homeval/1e5; zz['ldens']=np.log(zz.dens); zz['lpop']=np.log(zz['pop'])
zz=zz.dropna(subset=['inc10','hv100','ldens'])
for R in [15,40]:
    s=zz[zz.d_route<=R]
    print(f'\n-- ZCTAs within {R} mi of route: {len(s)} ({(s.n>0).sum()} with a filing), filings {int(s.n.sum())}')
    q=pd.qcut(s.inc,4,labels=['Q1 low','Q2','Q3','Q4 high'])
    t=s.groupby(q).agg(zctas=('n','size'),filings=('n','sum'),pop=('pop','sum'),med_inc=('inc','median'),mean_dist=('d_route','mean'))
    t['per 1k residents']=(1000*t.filings/t['pop']).round(2); print(t.round(1).to_string())
    for f in ['n ~ inc10','n ~ inc10 + d_route + ldens','n ~ hv100','n ~ hv100 + d_route + ldens']:
        m=smf.glm(f,data=s,family=sm.families.NegativeBinomial(alpha=1.0),offset=s.lpop).fit()
        v=f.split('~')[1].split('+')[0].strip(); lo,hi=np.exp(m.conf_int().loc[v])
        print(f'  {f:32s} rate ratio {np.exp(m.params[v]):.2f} ({lo:.2f}-{hi:.2f}) p={m.pvalues[v]:.3f}')
    print('  any filing at all (logit) ~ inc10 + d_route + ldens:', end=' ')
    m=smf.logit('anyf ~ inc10 + d_route + ldens',data=s.assign(anyf=(s.n>0).astype(int))).fit(disp=0); print(f'OR {np.exp(m.params.inc10):.2f} p={m.pvalues.inc10:.3f}')
# ---- C. Stance by income
print('\n=== C. Stance (WI/IA web forms, form letters once)')
g['support']=g.Stance.isin(['Support','Conditional']).astype(int); g['oppose']=(g.Stance=='Oppose').astype(int)
print(g.Stance.value_counts().to_string())
g['incq']=pd.qcut(g.inc.rank(method='first'),4,labels=['Q1 low','Q2','Q3','Q4 high'])
print(g.groupby('incq').agg(n=('oppose','size'),oppose_pct=('oppose','mean'),support_or_cond_pct=('support','mean'),med_inc=('inc','median')).assign(oppose_pct=lambda x:(100*x.oppose_pct).round(1),support_or_cond_pct=lambda x:(100*x.support_or_cond_pct).round(1)).to_string())
rows=run(g,'oppose',['inc10','hv100'])+run(g,'support',['inc10','hv100'])
print(pd.DataFrame(rows,columns=['outcome','wealth measure','controls','OR','95% CI','p']).to_string(index=False))
