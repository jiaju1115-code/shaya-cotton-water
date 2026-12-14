"""Paired day-step engine. All depths in mm unless labelled; rows are independent seasons."""
from pathlib import Path
import hashlib, json, sys, os
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent
REF=ROOT/'reference' if (ROOT/'reference/member_a').exists() else ROOT.parent
sys.path.insert(0,str(REF))
from member_b.adapter import model,weather,originals
from member_b.common import ST,DAY
from member_b.audit import check_inputs
CFG=json.loads((ROOT/'design.json').read_text(encoding='utf8'))
RES=ROOT/'results'; C=ROOT/'cache'
for folder in [RES,C,ROOT/'figures',ROOT/'reports']:folder.mkdir(exist_ok=True)
YRS=np.arange(2000,2025);L=np.array(CFG['limits_pct']); T=169
m=model(); assert m.YEARS==list(YRS)
O=originals()
CAP=max(float(v.max()) for v in O.values())
BASE=O['I400_N12'][DAY]
J=np.eye(4)[ST];Q=BASE@J; W=(J*BASE[:,None]/Q).T
QMAX=CAP/W.max(1)
B193=np.array([24.,39.42857142857145,261.0612244897956,71.51020408163268])@W
cc=np.array([min(m.cc_curve(t),m.CCX) for t in range(T)])
Z=np.minimum(1,.3+.7*np.arange(T)/60)
ET0=np.stack([m.d.loc[m.d.Year==y,'ET0'].values[DAY-1] for y in YRS])
RAW=np.array([m.d.loc[m.d.Year==y,'PRECTOTCORR'].values[:270] for y in YRS])
P=RAW[:,DAY-1]; PE=np.stack([weather(y)[0][DAY-1] for y in YRS])
def causal(raw):
    x=raw.reshape(len(raw),-1,10)
    c=m.eff_rain(x.cumsum(2))
    assert np.all(x.sum(2)<83)
    pe=np.diff(c,axis=2,prepend=0)
    assert pe.min()>-1e-12 and np.all(pe<=x+1e-12)
    return pe.reshape(len(raw),-1)[:,DAY-1]
PC=causal(RAW)
TT=ET0*(1.1*cc)
EE=ET0*((1.10-1.10*cc)*(1-.70))
U=.086/np.maximum(ET0,.1)
COLS=['I','B','G','Y','S1','DP','E','T','BE','BT','GE','GT','initET','rainET','greenDP','WF','BWF','GWF','resid']
def save(df,name):
    path=RES/name
    df.to_csv(path,index=False,float_format='%.12g',encoding='utf-8-sig',lineterminator='\n',compression={'method':'gzip','compresslevel':3,'mtime':0} if name.endswith('.gz') else None)
def read(name):return pd.read_csv(RES/name)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(x,years,*,causal_rain=False,e=1.,g0=.5,d0=0.,wp=.13,raw=.35,wpm=1.,penalty=0.,detail=False,tape=False,controller=None,override=None,stages=False):
    """x is (n,169) calendar. A controller replaces it using yesterday's state before weather is applied."""
    y=np.asarray(years,dtype=int);n=len(y)
    xt=np.broadcast_to(np.asarray(x,float),(n,T)).T.copy(order='C')
    if np.min(xt)<-1e-9 or not np.isfinite(xt).all():raise ValueError('negative or missing I')
    xt=np.maximum(0.,xt)
    # Arrays stored day-major for contiguous vector operations.
    pe,vt,ve,u=(np.ascontiguousarray(a[y].T) for a in ([PC if causal_rain else PE,TT,EE,U] if override is None else override))
    taw=1000*(.30-wp)*Z
    assert d0<=taw[0]
    d=np.full(n,d0,float);h=np.zeros(n);f=np.full(n,g0,float);tag=np.ones(n)
    r=np.zeros((19,n));peak=np.zeros(n)
    if detail:days=[]
    if stages:means=np.zeros((n,4))
    if tape:hist=[]
    stress=np.zeros(n)
    for t in range(T):
        if controller is not None:xt[t]=controller(t,d,h,taw[t])
        a=xt[t];p=pe[t];z=taw[t];c=a+p
        # Track provenance over the fixed 1 m column, not the expanding root zone.
        old=300-d;vol=old+c
        gf=(f*old+p)/vol
        D=np.maximum(0.,d-c);dp=D-(d-c)
        ks=np.minimum(1.,(z-D)/((1-raw)*z))
        tr=vt[t]*ks
        H=np.maximum(0.,h-c)
        kr=np.minimum(1.,(26-H)/17)
        ev=np.minimum(ve[t]*e*kr,.5*(z-D))
        et=ev+tr;nd=D+et;nh=H+ev
        peak=np.maximum(peak,nd-z)
        if tape:hist.append((D,H,nd,nh,gf,f,vol,old,et,vt[t],ve[t]*e,ks,kr,ev))
        if detail:days.append(np.stack([a,p,ev,tr,ev*(1-gf),tr*(1-gf),ev*gf,tr*gf,ks,d,nd,nh,dp,300-nd,et*tag*old/vol,et*gf-g0*et*tag*old/vol,dp*gf,tr*u[t]*wpm]))
        r[0]+=a;r[1]+=et*(1-gf);r[2]+=et*gf;r[3]+=tr*u[t]*wpm
        r[5]+=dp;r[6]+=ev;r[7]+=tr;r[8]+=ev*(1-gf);r[9]+=tr*(1-gf)
        r[10]+=ev*gf;r[11]+=tr*gf
        tag=tag*old/vol
        r[12]+=et*tag;r[14]+=gf*dp
        if ST[t]==2:stress+=1-ks
        if stages:means[:,ST[t]]+=ks
        d=nd;h=np.minimum(26.,nh);f=gf
    # Refuse any implicit A clip that creates water, instead of counting it as a saving.
    if peak.max()>1e-8:raise ArithmeticError(('root clip',peak.max()))
    r[3]*=1-penalty*stress/(ST==2).sum()
    r[4]=300-d;r[13]=r[2]-g0*r[12]
    r[15:18]=np.stack([r[1]+r[2],r[1],r[2]])*10/r[3]
    r[18]=r[4]-(300-d0+pe.sum(0)+r[0]-r[5]-r[6]-r[7])
    if np.max(abs(r[18]))>1e-8 or not np.isfinite(r).all():raise ArithmeticError('budget')
    if stages:return np.column_stack([r.T,means/J.sum(0)])
    if tape:return r.T,(hist,taw,u,raw)
    if detail:return r.T,np.array(days).transpose(2,0,1)
    return r.T
DC=['I','Pe','E','T','BE','BT','GE','GT','Ks','Dr0','Dr1','De1','DP','S1','initET','rainET','greenDP','dY']
IDX=np.arange(25);BASE_R=run(BASE,IDX)
def metrics(r,x,y,days=None,d0=0,ref=None,cr=False):
    y=np.asarray(y);x=np.broadcast_to(x,(len(y),T))
    df=pd.DataFrame(r,columns=COLS)
    df.insert(0,'year',YRS[y]);df['S0']=300-d0;df['I_m3ha']=10*r[:,0]
    df['B_m3ha']=10*r[:,1];df['G_m3ha']=10*r[:,2]
    df['rain']=P[y].sum(1);df['Pe']=(PC if cr else PE)[y].sum(1)
    df['Imax']=x.max(1)
    on=x>1e-8;df['days']=on.sum(1);df['runs']=(on & ~np.roll(on,1,axis=1)).sum(1)+(on[:,0]&on[:,-1])
    intervals=[np.diff(np.flatnonzero(a)) for a in on]
    for fun in [np.min,np.mean,np.max]:
        df['gap_'+fun.__name__]=[fun(a) if len(a) else np.nan for a in intervals]
    for j in range(4):
        k=ST==j;df[f'q{j+1}']=x[:,k].sum(1)
        if days is not None:
            sk=days[:,k,8]
            df[f'K{j+1}']=sk.mean(1);df[f'Kmin{j+1}']=sk.min(1)
            df[f'stress{j+1}']=(sk<1-1e-10).sum(1)
    b=BASE_R[y] if ref is None else ref
    for j,s in [(0,'saveI'),(1,'saveB'),(3,'loss'),(15,'saveWF')]:
        df[s]=100*(1-r[:,j]/b[:,j])
    df['dS']=r[:,4]-b[:,4];df['dB_m3ha']=10*(b[:,1]-r[:,1])
    return df
def frame(x,y,ref=None,**kwargs):
    r,dd=run(x,y,detail=True,**kwargs)
    return metrics(r,dd[:,:,0],y,dd,kwargs.get('d0',0),ref,kwargs.get('causal_rain',False)),dd
def compare(df):
    return dict(n=len(df),I=df.I.mean(),B_m3ha=df.B_m3ha.mean(),G_m3ha=df.G_m3ha.mean(),Y=df.Y.mean(),WF=df.WF.mean(),E=df.E.mean(),T=df['T'].mean(),S1=df.S1.mean(),DP=df.DP.mean(),saveI=df.saveI.mean(),saveB=df.saveB.mean(),p10=df.saveB.quantile(.1),median=df.saveB.median(),p90=df.saveB.quantile(.9),worstB=df.saveB.min(),mean_loss=df.loss.mean(),worst_loss=df.loss.max(),worst_year=int(df.loc[df.loss.idxmax(),'year']),stock_ok=int((df.dS>=-1e-7).sum()),dS=df.dS.mean(),**{f'pass{v:g}':int((df.loss<=v+1e-8).sum()) for v in L})
