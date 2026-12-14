"""Finite designs, independent quasi-random starts and local exchanges."""
from decision import *
from itertools import product
objectives={'BA':1,'IA':1,'BWF':1,'WF':1,'delta':-1,'low':-1}
def four():
    # Unvarying four-period template. No hidden 1 mm pulses in equipment comparisons.
    dates=np.array([22,41,56,68,78,88,98,107,116,125,134,147,153])-1
    grid=np.array(list(product([0,23,26,30,36,42],[0,23,26,30,36,42],range(23,43),range(23,43))))
    q=np.zeros((len(grid),169))
    q[:,dates]=grid[:,ST[dates]]
    return q[(q.sum(1)<=400)&(q.sum(1)>=240)&(q[:,:55].sum(1)>0)]
def library(seed):
    u=sobol(12,36,seed)
    x=np.zeros((len(u),169))
    for z,q in zip(u,x):
        n=int(8+6*z[0])
        first=int(16+40*z[1])
        end=int(142+12*z[2]**.45)
        gap=int(4+6*z[3])
        last=min(end-gap-4,round(121+21*z[4]))
        t=np.linspace(0,1,n)
        days=np.rint(first+(last-first)*(t+(.55-z[5])*t*(1-t))+6*(z[6:6+n]-.5)).astype(int)
        days[0]=first;days[-1]=last
        for j in range(1,n):days[j]=max(days[j],days[j-1]+4)
        days=np.r_[days,end-gap,end]
        if np.diff(days).min()<4:continue
        tail=np.rint(30+12*z[20:22]**.5)
        total=round(305+95*z[22]**.45)
        center=(total-tail.sum())/n
        b=z[23:23+n]
        v=np.clip(np.rint(center+16*(b-b.mean())),23,42)
        while v.sum()+tail.sum()>400 and v.max()>23:v[v.argmax()]-=1
        q[days-1]=np.r_[v,tail]
    return x[(x.sum(1)>0)&(x.sum(1)<=400)]
def refine(z,d,rng,step,n=1536):
    # Include near-feasible points to allow crossing discontinuous feasibility boundaries.
    penalty=d.fail*7+d.gear*40+np.maximum(d.worst,0)*3
    keep=[]
    for k,s in objectives.items():
        scale={'BA':1,'IA':1,'BWF':3,'WF':3,'delta':100,'low':.2}[k]
        for cap in [0,3,10]:
            keep.extend((s*d[k]/scale+penalty-np.minimum(np.maximum(d.worst,0),cap)*3).nsmallest(9).index)
    q=z[rng.choice(np.unique(keep),size=n)].copy()
    for a in q:
        for _ in range(rng.integers(1,5)):
            dd=np.flatnonzero(a)
            j=rng.choice(dd);off=rng.choice([-1,1])*rng.integers(1,step+1)
            if rng.random()<.45:
                if j+off>=0 and j+off<153 and a[j+off]==0:
                    a[j+off]=a[j];a[j]=0
            else:
                a[j]=np.clip(a[j]+off,23,42)
        if a.sum()>400:
            j=np.argmax(a)
            a[j]=max(23,a[j]+400-a.sum())
    return np.unique(q[q.sum(1)<=400],axis=0)
def winner(d,k,cap):
    valid=d[(d.fail==0)&(d.worst<=cap+1e-7)]
    if len(valid):return (valid[k]*objectives[k]).idxmin()
def sweep(tech):
    f,w=TECH[tech]
    b,_=full(BASE)
    out=[];vectors=[];log=[]
    # PI candidates are ranked at the matched baseline starting colour. Re-simulate
    # the stitched sequence with actual carryover before reporting.
    best=np.full((7,25),np.inf);chosen=np.zeros((7,25,169))
    def score(x,label,rep,step):
        if len(x)==0:return
        block=[]
        for j in range(0,len(x),512):
            z=x[j:j+512]
            a,q=full(np.broadcast_to(z[:,None,:],(len(z),25,169)),film=f,wet=w)
            judge(a,q,b,cost(tech))
            st=stats(a)
            st['light']=(a['loss']<=1e-7).sum(1)
            st['tight']=((a['minK']>=-1e-8)&(a['minC']>=-1e-8)).sum(1)
            st['early']=~(q[:,:,149:]>0).any((1,2))
            st['count']=(q[:,0]>0).sum(1)
            block.append(st)
            proxy=a['BA']+(a['f0']-b['f0'])*a['initET']
            for h,cap in enumerate(cfg['drop']):
                values=np.where(a['passNonY']&(a['loss']<=cap+1e-7),proxy,np.inf)
                ix=values.argmin(0)
                mask=values[ix,Y]<best[h]
                chosen[h,mask]=z[ix[mask]]
                best[h,mask]=values[ix[mask],Y[mask]]
        d=pd.concat(block,ignore_index=True)
        d['family']=label;d['rep']=rep;d['step']=step
        out.append(d);vectors.append(x)
        rec=dict(tech=tech,family=label,rep=rep,step=step,n=len(d),strict=sum((d.fail==0)&(d.worst<=1e-7)))
        for cap in [0,3,10]:
            idx=winner(d,'BA',cap)
            rec['BA'+str(cap)]=np.nan if idx is None else d.BA[idx]
        log.append(rec);print(rec,flush=True)
        return d
    score(four(),'four',0,0)
    for rep in range(3):
        seed=cfg['seed']+rep
        rng=np.random.default_rng(seed)
        z=library(seed)
        d=score(z,'fixed',rep,0)
        for step in [5,2,1]:
            h=refine(z,d,rng,step)
            g=score(h,'fixed',rep,step)
            z=np.vstack([z,h]);d=pd.concat([d,g],ignore_index=True)
    x=np.vstack(vectors)
    df=pd.concat(out,ignore_index=True)
    df['tech']=tech;df['key']=np.arange(len(df))
    np.savez_compressed(CACHE/(tech+'.npz'),x=x.astype('uint8'),chosen=chosen.astype('uint8'),best=best)
    df.to_pickle(CACHE/(tech+'.pkl'))
    save(pd.DataFrame(log),'search_'+tech)
if __name__=='__main__':
    for k in sys.argv[1:] or TECH:sweep(k)
