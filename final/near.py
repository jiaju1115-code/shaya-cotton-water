"""Enumerate local calendar neighbours and search for joint non-inferiority."""
from paired import *
def moves():
    x=regular();days=x.nonzero()[0]
    xs=[x]
    for d in days:
        for s in [-2,-1,1,2]:
            y=x.copy()
            if d+s<153 and d+s>=0:
                y[d+s]=y[d];y[d]=0;xs.append(y)
        for r in days:
            if r!=d:
                for n in [1,2,4,8]:
                    y=x.copy();y[d]-=n;y[r]+=n;xs.append(y)
    return np.array(xs)
def screen(tech):
    f,w=TECH[tech];rng=np.random.default_rng(cfg['seed']+830)
    b,_=full(regular());b0,_=full(BASE);old0=old.run(regular(),Y)
    z=moves()
    dlist=[];v=[]
    for i in range(6):
        if i>0:
            d=pd.concat(dlist,ignore_index=True);q=np.vstack(v)
            priority=d.BA+np.maximum(0,d.oldWorst)*35+np.maximum(0,d.worst)*22+4*d.deficit+4*d.fail
            ids=list(priority.nsmallest(30).index)+list((priority+np.maximum(0,d.oldWorst)*120+8*d.fail).nsmallest(24).index)
            p=q[rng.choice(np.unique(ids),size=1536)].copy()
            for a in p:
                for _ in range(rng.integers(1,4)):
                    s,t=rng.choice(a.nonzero()[0],2,replace=False)
                    k=rng.integers(1,4)
                    if rng.random()<.45:
                        dest=s+rng.choice([-1,1])
                        if 0<=dest<153 and not a[dest]:a[dest]=a[s];a[s]=0
                    elif a[s]-k>=23 and a[t]+k<=42:
                        a[s]-=k
                        if rng.random()<.9:a[t]+=k
            z=np.unique(p,axis=0);z=z[[np.diff(a.nonzero()[0]).max()<=11 and np.diff(a.nonzero()[0]).min()>=4 for a in z]]
        block=[]
        for j in range(0,len(z),448):
            h=z[j:j+448]
            d=batch(h,f,w,b,b0)
            oldy=old.run(np.repeat(h,25,axis=0),np.tile(Y,len(h)))[:,3].reshape(-1,25)
            d['oldWorst']=(100*(1-oldy/old0[:,3])).max(1)
            d['step']=6+i
            block.append(d)
        d=pd.concat(block,ignore_index=True);v.append(z);dlist.append(d)
        print(tech,i,len(z),d.query('fail==0 and worst<1e-7 and oldWorst<1e-7').save.max(),flush=True)
    # Keep the first search intact on repeated execution.
    t=pd.read_pickle(CACHE/f'pair_{tech}.pkl').query('step<6')
    x=np.load(CACHE/f'pair_{tech}.npz')['x'][:len(t)].copy()
    df=pd.concat([t]+dlist,ignore_index=True)
    df['idx']=np.arange(len(df));df['tech']=tech
    df.to_pickle(CACHE/f'pair_{tech}.pkl')
    np.savez_compressed(CACHE/f'pair_{tech}.npz',x=np.vstack([x]+v).astype('uint8'))
if __name__=='__main__':
    for tech in sys.argv[1:] or TECH:screen(tech)
