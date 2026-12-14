import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT=ROOT+'results/writeup/'
# 1990s statistics-textbook style: black and white, serif type, boxed plot with inward ticks,
# no background rules, series told apart by fill and hatching rather than colour.
plt.rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.linewidth':0.8,'axes.edgecolor':'black',
  'xtick.direction':'in','ytick.direction':'in','xtick.top':True,'ytick.right':True,'xtick.major.size':4,'ytick.major.size':4,
  'xtick.color':'black','ytick.color':'black','hatch.linewidth':0.6,'legend.fancybox':False,
  'legend.edgecolor':'black','legend.framealpha':1})
B=dict(facecolor='white',edgecolor='black',hatch='////')     # series 1
O=dict(facecolor='#8c8c8c',edgecolor='black')                # series 2
A=dict(facecolor='black',edgecolor='black')                  # series 3
SOLO=dict(facecolor='#bdbdbd',edgecolor='black')             # single series
INK='black'
def leg(ax,ncol=2):
    # framed key above the plot, so it never covers a bar; category axis gets no tick marks
    ax.tick_params(axis='y',length=0)
    L=ax.legend(frameon=True,fontsize=8,borderpad=0.5,handlelength=2.2,handleheight=1.0,ncol=ncol,columnspacing=1.5,
                loc='lower center',bbox_to_anchor=(0.5,1.03))
    L.get_frame().set_linewidth(0.6); return L
d=pd.read_pickle('d2.pkl'); s=pd.read_pickle('s40.pkl'); z=pd.read_pickle('zcta.pkl')
# ---- Fig 1: filings per 1,000 residents by distance from the route
c=pd.read_excel(ROOT+'data/5-CE-146_Public_Comments_Analysis.xlsx',sheet_name='Comments')
c=c[c.Format.astype(str).str.contains('Web',case=False)]; c['zip']=c.ZIP.astype(str).str.extract(r'(\d{5})')[0]
w=z[(z['pop']>200)&z.index.str[:2].isin(['53','54','52'])].copy(); w['n']=c.groupby('zip').size().reindex(w.index).fillna(0)
w['band']=pd.cut(w.d_route,[-1,5,10,15,25,40,80],labels=['0–5','5–10','10–15','15–25','25–40','40–80'])
t=w.groupby('band').agg(n=('n','sum'),pop=('pop','sum'),zips=('n','size')); t['rate']=1000*t.n/t['pop']; print(t)
fig,ax=plt.subplots(figsize=(6.0,2.9),dpi=300)
x=np.arange(len(t)); ax.bar(x,t.rate,width=0.6,linewidth=0.7,**SOLO)
for i,(r,n) in enumerate(zip(t.rate,t.n)): ax.text(i,r+0.12,(f'{r:.1f}' if r>=0.1 else f'{r:.2f}'),ha='center',va='bottom',fontsize=9,color=INK)
ax.set_xticks(x,t.index); ax.tick_params(axis='x',length=0); ax.set_xlabel('Distance from the route (miles, ZIP area centre)'); ax.set_ylabel('Web comments per 1,000 residents')
ax.set_ylim(0,t.rate.max()*1.18)
fig.tight_layout(); fig.savefig(OUT+'fig1_distance.png'); plt.close()
json_t1=t
# ---- Fig 2: who raises which place-based harm
grp=np.where(d.farm,'Farmers, landowners & farm groups',np.where(d.cons,'Conservation groups','All other filers'))
codes=[('Property values','Property values'),('Farms and agriculture','Farms & agriculture'),('Eminent domain and easement negotiation','Eminent domain & easements'),
       ('Wildlife and habitat','Wildlife & habitat'),('Water, soil and karst','Water, soil & karst'),('Undergrounding','Undergrounding')]
G=['Farmers, landowners & farm groups','Conservation groups','All other filers']; col=[O,A,B]
sh=pd.DataFrame({lab:[100*d.loc[grp==gg,'Issues: mentioned_l'].apply(lambda l:k in l).mean() for gg in G] for k,lab in codes},index=G); print(sh.round(1))
ns={gg:(grp==gg).sum() for gg in G}
fig,ax=plt.subplots(figsize=(6.0,3.6),dpi=300); h=0.26; y=np.arange(len(codes))
for j,(gg,cc) in enumerate(zip(G,col)):
    yy=y+(j-1)*h; ax.barh(yy,sh.loc[gg],height=h-0.03,linewidth=0.6,**cc,label=f'{gg} (n = {ns[gg]:,})')
    for v,yv in zip(sh.loc[gg],yy): ax.text(v+0.8,yv,f'{v:.0f}',va='center',fontsize=7.5,color=INK)
ax.set_yticks(y,[l for _,l in codes]); ax.invert_yaxis(); ax.set_xlabel('Share of filings raising the issue (%)')
ax.set_xlim(0,58)
leg(ax,ncol=2); fig.tight_layout(); fig.savefig(OUT+'fig2_place_harms.png'); plt.close()
# ---- Fig 3: what process complainants ask for
acts=[('radical','Deny, revoke or delay'),('chg','Change the process or hearing'),('negot','Compensation, burial or reroute')]
pg=d.proc_grievance==1; vals=pd.DataFrame({lab:[100*d.loc[pg,k].mean(),100*d.loc[~pg,k].mean()] for k,lab in acts},index=['Process grievance','No process grievance']); print(vals.round(1))
fig,ax=plt.subplots(figsize=(6.0,2.5),dpi=300); h=0.36; y=np.arange(len(acts))
for j,(row,cc) in enumerate(zip(vals.index,[O,B])):
    yy=y+(j-0.5)*h; n=pg.sum() if j==0 else (~pg).sum()
    ax.barh(yy,vals.loc[row],height=h-0.04,linewidth=0.6,**cc,label=f'{row} (n = {n:,})')
    for v,yv in zip(vals.loc[row],yy): ax.text(v+0.8,yv,f'{v:.0f}',va='center',fontsize=8,color=INK)
ax.set_yticks(y,[l for _,l in acts]); ax.invert_yaxis(); ax.set_xlabel('Share of filings making the request (%)'); ax.set_xlim(0,90)
leg(ax,ncol=2)
fig.tight_layout(); fig.savefig(OUT+'fig3_process_requests.png'); plt.close()

# ---- Fig 4: institutional critique replaces site-specific harms in the 2021-22 reopening (H8)
d3=pd.read_pickle('d3.pkl')
items=[('site','Any site-specific harm'),('uprofit','Utility profit'),('inst','Any institutional critique'),('impart','Impartiality and conflicts of interest')]
per=[(0,'2018–19 review',B),(1,'2021–22 reopening',O)]
fig,ax=plt.subplots(figsize=(6.0,2.9),dpi=300); h=0.36; y=np.arange(len(items))
for j,(pv,lab,cc) in enumerate(per):
    v=[100*d3.loc[d3.period21==pv,k].mean() for k,_ in items]; yy=y+(j-0.5)*h
    ax.barh(yy,v,height=h-0.04,linewidth=0.6,**cc,label=f'{lab} (n = {(d3.period21==pv).sum():,})')
    for a_,b_ in zip(v,yy): ax.text(a_+0.8,b_,f'{a_:.0f}',va='center',fontsize=8,color=INK)
ax.set_yticks(y,[l for _,l in items]); ax.invert_yaxis(); ax.set_xlabel('Share of filings raising the issue (%)'); ax.set_xlim(0,85)
leg(ax,ncol=2)
fig.tight_layout(); fig.savefig(OUT+'fig5_institutional_shift.png'); plt.close()

# ---- Fig 5: organised campaigns and the sophistication of filings (H6)
ind=d3[d3.ind==1]
G5=[('No campaign tie',ind[ind.coord==0],B),('Campaign tie',ind[ind.coord==1],O),('Conservation groups',d3[d3.cons==1],A)]
m5=[('spec_hi','High specificity'),('legal','Legal or regulatory argument'),('expert','Expert source or data')]
fig,ax=plt.subplots(figsize=(6.0,2.9),dpi=300); h=0.26; y=np.arange(len(m5))
for j,(lab,df,cc) in enumerate(G5):
    v=[100*df[k].mean() for k,_ in m5]; yy=y+(j-1)*h
    ax.barh(yy,v,height=h-0.03,linewidth=0.6,**cc,label=f'{lab} (n = {len(df):,})')
    for a_,b_ in zip(v,yy): ax.text(a_+0.8,b_,f'{a_:.0f}',va='center',fontsize=7.5,color=INK)
ax.set_yticks(y,[l for _,l in m5]); ax.invert_yaxis(); ax.set_xlabel('Share of filings (%)'); ax.set_xlim(0,85)
leg(ax,ncol=2)
fig.tight_layout(); fig.savefig(OUT+'fig4_campaigns.png'); plt.close()
