import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from paths import ROOT, WORK, CENSUS
os.chdir(WORK)   # intermediate files (.pkl) live in WORK
import pandas as pd, numpy as np
C=CENSUS
def rd(t,cols):
    x=pd.read_csv(C+f'acsdt5y2021-{t}.dat',sep='|',usecols=['GEO_ID']+cols,dtype=str)
    x=x[x.GEO_ID.str.startswith('860Z200US')]; x['zcta']=x.GEO_ID.str[-5:]
    for c in cols: x[c]=pd.to_numeric(x[c],errors='coerce')
    return x.drop(columns='GEO_ID').set_index('zcta')
z=rd('b19013',['B19013_E001']).join(rd('b03002',['B03002_E001','B03002_E003']),how='outer').join(rd('b25077',['B25077_E001']),how='outer')
z.columns=['inc','pop','nhwhite','homeval']; z.loc[z.inc<0,'inc']=np.nan; z.loc[z.homeval<0,'homeval']=np.nan
z['white']=z.nhwhite/z['pop']
g=pd.read_csv(C+'2019_Gaz_zcta_national.txt',sep='\t',dtype={'GEOID':str}); g.columns=[c.strip() for c in g.columns]
g=g.set_index('GEOID')[['INTPTLAT','INTPTLONG','ALAND_SQMI']]; g.columns=['lat','lon','sqmi']
z=z.join(g,how='left'); z['dens']=z['pop']/z.sqmi
# Approximate CHC route through towns it passes (town-level precision only)
R=[('Hickory Creek sub, Dubuque Co IA',42.49,-90.78),('Cassville',42.714,-90.990),('Montfort',42.970,-90.434),
   ('Dodgeville',42.960,-90.130),('Barneveld',43.015,-89.896),('Mount Horeb',43.009,-89.738),('Cardinal sub, Middleton',43.090,-89.530)]
def xy(lat,lon): return np.c_[lon*69.0*np.cos(np.radians(43.0)), lat*69.0]
def segdist(P):
    best=np.full(len(P),np.inf)
    for (_,a1,o1),(_,a2,o2) in zip(R[:-1],R[1:]):
        A=xy(np.array([a1]),np.array([o1]))[0]; B=xy(np.array([a2]),np.array([o2]))[0]
        t=np.clip(((P-A)@(B-A))/((B-A)@(B-A)),0,1); Q=A+t[:,None]*(B-A)
        best=np.minimum(best,np.hypot(*(P-Q).T))
    return best
P=xy(z.lat.values,z.lon.values)
z['d_route']=segdist(P)
E=xy(np.array([R[0][1],R[-1][1]]),np.array([R[0][2],R[-1][2]]))
z['d_end']=np.minimum(np.hypot(*(P-E[0]).T),np.hypot(*(P-E[1]).T))
z.to_pickle('zcta.pkl'); print(z.loc[['53572','53533','53809','53818','53711','52001','53562']].round(2).to_string())
