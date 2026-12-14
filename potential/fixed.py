"""Retrospective robust fixed calendars. No training/testing claim for this experiment."""
from pool import *
from itertools import product
JOB=list(product(['free','end','protected'],L,['meanB','worstB','meanI','meanWF']))
K0=run(BASE,IDX,stages=True)[:,19:23]
def summary(r):
    return np.column_stack([(100*(1-r[:,:,3]/BASE_R[:,3])).max(1),
        (r[:,:,4]-BASE_R[:,4]).min(1),r[:,0,0],
        (r[:,:,19:22]-K0[:,:3]).min((1,2)),r[:,:,1].mean(1),
        (r[:,:,1]/BASE_R[:,1]).max(1),r[:,:,0].mean(1),r[:,:,15].mean(1)])
def pick(v):
    out=[]
    for t,l,a in JOB:
        ok=v[:,0]<=l+1e-8
        if t!='free':ok&=v[:,1]>=-1e-8
        if t=='protected':ok&=(v[:,2]<=400+1e-8)&(v[:,3]>=-1e-9)
        ix=np.flatnonzero(ok)
        j=4+['meanB','worstB','meanI','meanWF'].index(a)
        assert len(ix)>0
        out.append(ix[v[ix,j].argmin()])
    return np.array(out)
def evaluate(x):
    states=[]
    for i in range(0,len(x),224):
        z=x[i:i+224]
        r=run(np.repeat(z,25,axis=0),np.tile(IDX,len(z)),stages=True)
        states.append(summary(r.reshape(len(z),25,-1)))
    return np.vstack(states)
def fixed():
    z,q,r=loadgrid()
    v=np.vstack([summary(r[i:i+2000]) for i in range(0,len(q),2000)])
    h=pick(v);x=q[h]@W;u=v[h]
    rng=np.random.default_rng(CFG['seed']+901)
    hist=[]
    def mark(group):
        for k,job in enumerate(JOB):hist.append([group,*job,*u[k]])
        print(group,np.round(u[28:56:4,4],3),flush=True)
    mark('lattice')
    def compete(new):
        nonlocal x,u
        t=np.unique(np.round(new,10),axis=0)
        t=t[(t.max(1)<=CAP+1e-9)&(t.min(1)>=-1e-9)]
        a=np.vstack([x,np.clip(t,0,CAP)])
        b=np.vstack([u,evaluate(a[len(x):])])
        h=pick(b);x=a[h];u=b[h]
    eye=np.eye(4)
    dirs=np.array([a-b for a in eye for b in eye if np.any(a!=b)]+list(eye)+list(-eye))
    for a in [5,2,1,.5,.1,.02]:
        for _ in range(2):
            cand=((np.unique(x,axis=0)@J)[:,None,:]+a*dirs).reshape(-1,4)
            cand=cand[((cand>=0)&(cand<=QMAX)).all(1)]
            compete(cand@W)
        mark('four_'+str(a))
    d,ds=chosen('daybest');m=(d.objective=='blue')
    four=x.copy()
    # Also test the average of hindsight calendars and every individual winner as a fixed rule.
    extra=[ds[ix].mean(0) for ix in d.groupby(['limit','stock','objective']).indices.values()]
    compete(np.vstack([ds[m],extra,BASE]))
    mark('transfer')
    for width in [7,5,3,1]:
        for rep in range(13):
            prop=np.repeat(np.unique(x,axis=0),10,axis=0)
            N=len(prop)
            starts=rng.integers(0,T+1-width,(2,N))
            amp=rng.choice([.08,.25,.5,1.,2.,3.],N)
            end=starts[:,:,None]+np.arange(width)
            rows=np.arange(N)[:,None]
            prop[rows,end[0]]-=amp[:,None]
            prop[rows,end[1]]+=(amp*rng.choice([0.,.5,.8,1.,1.,1.,1.2,1.5],N))[:,None]
            compete(np.clip(prop,0,CAP))
        mark('block_'+str(width))
    save(pd.DataFrame(hist,columns='round guard limit objective worst_loss min_dS I min_K_difference mean_B_mm worst_B_ratio avg_I avg_WF'.split()),'fixed_convergence.csv')
    records=[];vectors=[]
    for fam,pol in [('fixed4',four),('fixed169',x)]:
        for (guard,l,ob),z in zip(JOB,pol):
            f,_=frame(z,IDX)
            assert f.loss.max()<=l+1e-7
            records.append(f.assign(family=fam,guard=guard,limit=l,objective=ob))
            vectors.append(z)
    df=pd.concat(records,ignore_index=True)
    save(df,'fixed_year.csv.gz');np.savez_compressed(RES/'fixed_days.npz',x=vectors)
    sm=[]
    for key,part in df.groupby(['family','guard','limit','objective'],sort=False):
        sm.append(dict(zip(['family','guard','limit','objective'],key))|compare(part))
    save(pd.DataFrame(sm),'fixed_summary.csv')
if __name__=='__main__':fixed()
