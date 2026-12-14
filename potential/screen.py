"""Fixed schedules under a seasonal irrigation budget and a more conservative crop screen."""
from fixed import *
def screen():
    records=[];logs=[];xs=[]
    seed=np.load(RES/'fixed_days.npz')['x']
    extra=[]
    for mode in ['daybest','daybest_noextra','joint','joint_noextra']:
        f,z=chosen(mode)
        extra.extend([z[v].mean(0) for v in f.groupby(['stock','objective','limit']).indices.values()])
    starts=np.vstack([BASE,B193,seed,extra])
    z,q,rg=loadgrid()
    score=np.vstack([summary(rg[i:i+2000]) for i in range(0,len(q),2000)])
    for guard in ['budget','protected']:
        for l in L:
            m=(score[:,2]<=400+1e-8)&(score[:,0]<=l+1e-8)&(score[:,1]>=-1e-8)
            if guard=='protected':m&=score[:,3]>=-1e-9
            k=np.flatnonzero(m)
            starts=np.vstack([starts,q[k[score[k,4:].argmin(0)]]@W])
    for fact in [1.,CFG['evap_factor']]:
        rng=np.random.default_rng(456712)
        opts=list(product(['budget','protected'],L,['meanB','worstB','meanI','meanWF']))
        def choose(x,v):
            h=[]
            for guard,l,ob in opts:
                ok=(v[:,2]<=400+1e-8)&(v[:,0]<=l+1e-8)&(v[:,1]>=-1e-8)
                if guard=='protected':ok&=v[:,3]>=-1e-9
                idx=np.flatnonzero(ok);assert len(idx)>0
                h.append(idx[v[idx,4+['meanB','worstB','meanI','meanWF'].index(ob)].argmin()])
            return x[h],v[h]
        def ev(z):
            r=[]
            for k in range(0,len(z),220):
                zz=z[k:k+220]
                u=run(np.repeat(zz,25,axis=0),np.tile(IDX,len(zz)),stages=True,e=fact)
                r.append(summary(u.reshape(len(zz),25,-1)))
            return np.vstack(r)
        x=np.unique(starts,axis=0);x,v=choose(x,ev(x))
        for width in [14,7,5,3,1]:
            for rep in range(16):
                w=np.repeat(np.unique(x,axis=0),12,0);N=len(w)
                start=rng.integers(T-width+1,size=(2,N))
                if rep%4==0:start[:,::2]=rng.integers(T//2,T-width+1,size=(2,len(w[::2])))
                i=np.arange(N)[:,None];dt=np.arange(width)
                lo=start[0,:,None]+dt;hi=start[1,:,None]+dt
                diff=rng.choice([.03,.1,.25,.5,1,2.,3.,5.],N)
                before=w.sum(1);w[i,lo]=np.maximum(0,w[i,lo]-diff[:,None])
                avail=(before-w.sum(1))*rng.choice([.0,.7,.9,1,1,1,1,1.15],N)
                w[i,hi]=np.minimum(CAP,w[i,hi]+avail[:,None]/width)
                w=np.unique(w[w.sum(1)<=400+1e-8],axis=0)
                if len(w):x,v=choose(np.vstack([x,w]),np.vstack([v,ev(w)]))
            for key,t in zip(opts,v):logs.append([fact,width,*key,*t])
            print(fact,width,v[[0,16,28,44],4],flush=True)
        for (g,l,ob),z in zip(opts,x):
            df,dd=frame(z,IDX,e=fact)
            assert (df.dS>=-1e-7).all() and df.I.max()<400+1e-7 and df.loss.max()<=l+1e-7
            if g=='protected':assert (df[['K1','K2','K3']].values>=K0[:,:3]-1e-8).all()
            records.append(df.assign(factor=fact,guard=g,limit=l,objective=ob));xs.append(z)
        starts=np.vstack([starts,x])
    save(pd.DataFrame(logs,columns='factor width guard limit objective worst_loss min_dS I min_K_difference mean_B_mm worst_B_ratio avg_I avg_WF'.split()),'screen_convergence.csv')
    df=pd.concat(records,ignore_index=True)
    save(df,'screen_year.csv.gz');np.savez_compressed(RES/'screen_days.npz',x=xs)
    keys=['factor','guard','limit','objective']
    save(pd.DataFrame([dict(zip(keys,k))|compare(p) for k,p in df.groupby(keys,sort=False)]),'screen_summary.csv')
if __name__=='__main__':screen()
