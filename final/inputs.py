"""Shared boundaries. Existing modules and inputs are read only."""
from pathlib import Path
import sys, json
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'potential'))
import core as old
TAB=HERE/'tables'
CACHE=HERE/'cache'
for f in [TAB,CACHE,HERE/'reports',HERE/'figures',HERE/'logs']: f.mkdir(exist_ok=True)
Y=old.IDX
D=old.m.d.reset_index(drop=True)
WEATHER=D.loc[D.DOY.between(100,268)]
ST=old.ST
BASE=old.BASE
HOT,COLD=(WEATHER[c].to_numpy().reshape(25,169) for c in ('T2M_MAX','T2M_MIN'))
legacy=pd.read_csv(HERE.parent/'potential/published/逐日灌溉对照.csv')
def prior(i):
    return legacy.iloc[:,i].values.reshape(25,-1)
def save(df,name):
    df.to_csv(TAB/(name+'.csv'),index=False,encoding='utf-8-sig',float_format='%.11g',lineterminator='\n')
def read(name):
    return pd.read_csv(TAB/(name+'.csv'))
def rounded(x):
    return np.diff(np.rint(np.cumsum(x,axis=-1)),axis=-1,prepend=0)
def field():
    rows=pd.read_csv(HERE/'data/trials.csv')
    dates=WEATHER.Date.dt.strftime('%m%d').values.reshape(25,169)
    x=np.zeros((len(rows),169))
    for k,r in rows.iterrows():
        x[k,np.isin(dates[r.year-2000],r.dates.split())]=r.dose
    assert np.allclose(x.sum(1),rows.I)
    return rows,x
def cases():
    out={'base':prior(6),'late':prior(9),'protect':prior(11),'B193':prior(7)}
    for j in range(4):
        x=prior(6).copy()
        x[:,ST==j]=0
        out['omit'+str(j+1)]=x
    for amount in [240,320,360,440,480]:
        out['I'+str(amount)]=prior(6)*amount/400
    return out
