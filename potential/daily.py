"""Hindsight optima only: no calendar found here may be interpreted as a forecast."""
from pool import *
from adjoint import recourse
def polish(z,y,l,s,j,cap,e,seed):
    # Stochastic direct search: insert/delete/shift pulses on top of the analytic solution.
    rng=np.random.default_rng(seed);r=run(z,y,e=e)
    for a in [1.,.25,.05]:
        for rep in range(3):
            for first in range(0,len(y),350):
                ids=np.arange(first,min(len(y),first+350));k=np.repeat(ids,14)
                t=rng.integers(0,T,len(k));v=rng.integers(0,T,len(k));ix=np.arange(len(k))
                x=z[k].copy()
                x[ix,t]-=a*rng.choice([0,1,1,1],len(k))
                x[ix,v]+=a*rng.choice([0.,.5,1.,1.,1.5],len(k))
                x=np.clip(x,0,cap);q=run(x,y[k],e=e)
                score=np.where(feasible(q,y[k],l[k],s[k]),obj(q,j[k]),np.inf)
                a1=np.arange(len(ids))*14+score.reshape(-1,14).argmin(1)
                ok=score[a1]<obj(r[ids],j[ids])-1e-11
                z[ids[ok]]=x[a1[ok]];r[ids[ok]]=q[a1[ok]]
        yield a,z.copy(),r.copy()
def optimize(name):
    e=CFG['evap_factor'] if name=='combo' else 1.
    cap=30. if name=='wide30' else CAP
    def init(fam):
        a,x=chosen(fam)
        if fam=='four':
            sl=(a.family=='four')|( (a.family=='four400')&(a.objective=='yield')&(a.limit==0))
            return a[sl].reset_index(drop=True),x[sl]
        return a,x
    df,w=init('four')
    y=(df.year-2000).to_numpy();s=df.stock.values;l=df.limit.values;j=df.objective.map(OBJECT.index).to_numpy()
    seedbase=np.tile(BASE,(len(df),1))
    # Add further points on the unconstrained part of the frontier, beyond requested losses.
    seeds=[];labs=[]
    def record(label,z,r):
        seeds.append((z.copy(),r.copy()));labs.append(label)
        g=(s==1)&(j==0)
        print(label,[(k,round((100*(1-r[g&(l==k),1]/BASE_R[y[g&(l==k)],1])).mean(),3)) for k in (0,3,10)],flush=True)
    def start(z):
        a=z.copy()
        mask=~feasible(run(a,y,e=e),y,l,s)
        a[mask]=seedbase[mask]
        return a
    record('four',start(w),run(start(w),y,e=e))
    prev=None
    if name!='daily':
        d,p=chosen('daily')
        # Match the three independent objectives; seed yield lanes with the known four-period max.
        lookup={(a.year,a.stock,a.limit,a.objective):k for k,a in d.iterrows()}
        prev=w.copy()
        for k,a in df.iterrows():
            h=lookup.get((a.year,a.stock,a.limit,a.objective))
            if h is not None:prev[k]=p[h]
        prev=start(prev);record('daily',prev,run(prev,y,e=e))
    solutions=[start(w),seedbase] if name=='daily' else [prev,seedbase]
    for k,z in enumerate(solutions):
        for h,x,r in recourse(z.copy(),y,l,s,j,nstep=32 if k==0 else 22,cap=cap,e=e,seed=k):
            record(f'start{k}_block{h}_{len(seeds)}',x,r)
    def fuse():
        pool=np.concatenate([r for x,r in seeds]);xx=np.concatenate([x for x,r in seeds])
        yy=np.tile(y,len(seeds))
        for i in IDX:
            k=np.flatnonzero(yy==i)
            for t in range(2):
                for loss,jj,a in picks(pool[k],i,t):
                    v=np.flatnonzero((y==i)&(s==t)&(l==loss)&(j==jj))
                    w[v]=xx[k[a]]
        w[j==3]=start(w)[j==3]
        return w.copy()
    for a,x,r in polish(fuse(),y,l,s,j,cap,e,CFG['seed']):
        record(f'swap{a}',x,r)
    for h,x,r in recourse(fuse(),y,l,s,j,widths=(1,),nstep=58,cap=cap,e=e,seed=2):
        if h:record('reopt'+str(len(seeds)),x,r)
    # Anchor the full frontier with zero, saturated and intermediate schedules.
    anchors=np.vstack([np.minimum(cap,BASE*k) for k in np.linspace(0,2,101)]+[np.full(T,k) for k in np.linspace(0,cap,81)])
    book=Book(name);history=[]
    for i in IDX:
        ix=y==i
        extra=anchors
        if name!='daily':
            # Re-evaluate each candidate from daily frontier with the changed mechanism/cap.
            if i==0:
                fr=read('daily_front.csv.gz');vx=np.load(RES/'daily_front_decisions.npz')['x']
            extra=np.vstack((extra,vx[(fr.year==YRS[i])&(fr.stock==0)]))
        xv=np.vstack([x[ix] for x,r in seeds]+[extra])
        rv=np.vstack([r[ix] for x,r in seeds]+[run(extra,np.full(len(extra),i),e=e)])
        src=np.r_[np.repeat(labs,ix.sum()),np.full(len(extra),'anchor')]
        book.record(name,i,rv,xv,src)
        for k,(_,r) in enumerate(seeds):
            h=pd.DataFrame(r[ix],columns=COLS)
            h['year']=YRS[i];h['round']=labs[k];h['limit']=l[ix];h['stock']=s[ix];h['objective']=np.array(OBJECT)[j[ix]]
            history.append(h)
    save(pd.concat(history,ignore_index=True),name+'_convergence.csv.gz')
    book.finish(e)
if __name__=='__main__':
    for a in sys.argv[1:] or ['daily','wide30','combo']: optimize(a)
