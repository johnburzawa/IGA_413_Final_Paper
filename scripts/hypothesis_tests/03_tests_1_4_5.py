import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from scipy.stats import fisher_exact, chi2_contingency
import statsmodels.formula.api as smf
exec(open(os.path.join(HERE,'base.py')).read())
pd.set_option('display.width',250)
iss=lambda c: d['Issues: mentioned_l'].apply(lambda l:c in l).astype(int)
def F(col,val): return d[col+'_l'].apply(lambda l: val in l).astype(int)
def cmp(mask,outs,label):
    rows=[]
    for name,y in outs.items():
        a,b=y[mask].sum(),mask.sum(); c,e=y[~mask].sum(),(~mask).sum()
        orr,p=fisher_exact([[a,b-a],[c,e-c]])
        rows.append([name,f'{a}/{b}',round(100*a/max(b,1),1),f'{c}/{e}',round(100*c/max(e,1),1),round(orr,2),p])
    t=pd.DataFrame(rows,columns=['outcome','grp n','grp %','rest n','rest %','OR','p']); t['p']=t.p.map(lambda v:f'{v:.3g}')
    print('\n###',label); print(t.to_string(index=False))
N=len(d); print('analysis base (form letters once):',N)
# ---------- T1
print('\n========== TEST 1: jurisdiction');
outs={k:iss(k) for k in ['Local land-use plans and local control','Democratic accountability','Regional planning','Scope of review']}
outs['any of these']=(sum(outs.values())>0).astype(int)
cmp(F('Filer type','Local government')|F('Filer type','Elected official')==1,outs,'Local govt + elected officials vs everyone else')
cmp(F('Filer type','Local government')==1,outs,'Local government only')
cmp(F('Tie to the land','Represents an affected area')==1,outs,'Tie: represents an affected area')
cmp(F('Tie to the land','Land on or next to the route')==1,outs,'Tie: land on/next to route')
print(d.loc[F('Filer type','Local government')==1,['Name / filer','Stance','Issues: primary']].to_string())
# ---------- T4
print('\n========== TEST 4: who raises place harms')
grp=np.select([F('Filer type','Agricultural organization')==1, F('Filer type','Conservation, recreation or environmental group')==1,
   (F('Filer type','Individual')==1)&((F('Claimed identity','Farmer')==1)), (F('Filer type','Individual')==1)&(F('Claimed identity','Landowner')==1),
   F('Filer type','Individual')==1],['Ag org','Conservation group','Indiv: farmer','Indiv: landowner (not farmer)','Indiv: other'],'Other org/govt')
d['grp']=grp
codes=['Farms and agriculture','Eminent domain and easement negotiation','Property values','Undergrounding','Landscape and Driftless character','Wildlife and habitat','Water, soil and karst','Need questioned']
t=pd.DataFrame({c:iss(c) for c in codes}).groupby(d.grp).mean().mul(100).round(1); t.insert(0,'n',d.grp.value_counts()); print(t.to_string())
cmp(d.grp.isin(['Indiv: farmer','Indiv: landowner (not farmer)','Ag org']),{c:iss(c) for c in codes},'Farmers+landowners+ag orgs vs rest')
cmp(d.grp=='Conservation group',{c:iss(c) for c in codes},'Conservation groups vs rest')
# ---------- T5
print('\n========== TEST 5: procedure -> radical demands')
proc_codes=['Notice and outreach','Scope of review','Predetermined outcome','Responsiveness to comments']
d['proc_grievance']=(sum(iss(c) for c in proc_codes)>0).astype(int)
d['procF']=F('Justice frame','Procedural')
d['radical']=(F('Requested action','Deny the line')|F('Requested action','Revoke or reconsider approval')|F('Requested action','Delay or re-study'))
d['negot']=(F('Requested action','Compensation or mitigation')|F('Requested action','Bury the line')|F('Requested action','Reroute or use another corridor'))
opp=d['Stance']=='Oppose'
d['onlyneg']=((d.negot==1)&(d.radical==0)).astype(int)
for m,lab in [(d.proc_grievance==1,'Predetermined/notice/scope/responsiveness grievance'),(d.procF==1,'Procedural justice frame')]:
    cmp(m,{'radical demand':d.radical,'negotiated demand':d.negot,'negotiated ONLY':d.onlyneg},lab+' (all)')
    dd=d; globals()['d']=dd[opp]; cmp((m[opp]),{'radical demand':d.radical,'negotiated demand':d.negot,'negotiated ONLY':d.onlyneg},lab+' (opponents only)'); globals()['d']=dd
d['spec_hi']=(d.Specificity=='High').astype(int); d['pdf']=1-d.web
for y in ['radical','negot']:
    r=smf.logit(f'{y} ~ procF + proc_grievance + spec_hi + pdf',data=d).fit(disp=0); print('\nlogit',y); print(pd.DataFrame({'OR':np.exp(r.params),'p':r.pvalues}).round(3).to_string())
d.to_pickle('d.pkl')
