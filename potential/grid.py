"""Exhaustive lattices plus independent random probes. Search constraints are solely template shape and day cap."""
from core import *
from itertools import product
def candidates():
    yield 'base',np.array([Q,B193@J])
    for step in [20,10]:
        axes=[np.unique(np.r_[np.arange(0,h,step),h]) for h in QMAX]
        z=np.array(list(product(*axes[:2],axes[-1])))
        # Complete the third component rather than rounding the fixed total.
        t=400-z.sum(1);f=np.insert(z,2,t,axis=1)
        yield f'fixed{step}',f[(t>=0)&(t<=QMAX[2])]
        yield f'box{step}',np.array(list(product(*axes)))
    for k in range(2):
        gen=np.random.default_rng(CFG['seed']+k)
        x=gen.dirichlet([1]*4,30000)*400
        yield f'simplex{k}',x[(x<=QMAX).all(1)][:5000]
        yield f'random{k}',gen.random((10000,4))*QMAX
def grid():
    parts=list(candidates());q=np.vstack([a for k,a in parts]);grp=np.concatenate([np.repeat(k,len(a)) for k,a in parts])
    _,ix=np.unique(np.round(q,9),axis=0,return_index=True)
    q=q[np.sort(ix)];grp=grp[np.sort(ix)]
    print('points',len(q),flush=True)
    assert ((q@W).max()<=CAP+1e-9)
    z=pd.DataFrame(q,columns=['q1','q2','q3','q4']);z.insert(0,'group',grp)
    x=q@W;on=x>1e-8
    z['Imax']=x.max(1);z['days']=on.sum(1);z['runs']=(on & ~np.roll(on,1,axis=1)).sum(1)
    gap=np.where(on,np.arange(T),-1000);dif=np.arange(1,T)-np.maximum.accumulate(gap,axis=1)[:,:-1]
    gap=np.where(on[:,1:]&(dif<T),dif,0)
    z['gap_min']=np.where(gap.max(1)==0,np.nan,np.where(gap,gap,T).min(1))
    z['gap_mean']=gap.sum(1)/np.maximum(1,(gap>0).sum(1));z['gap_max']=gap.max(1)
    z.to_csv(C/'grid.csv',index=False)
    cols=COLS+[f'{f}{i+1}' for f in ['K','Kmin','stress'] for i in range(4)]
    (C/'grid_columns.json').write_text(json.dumps(cols))
    mem=np.lib.format.open_memmap(C/'grid_year.npy',mode='w+',dtype='float64',shape=(len(q),25,len(cols)))
    for h in range(0,len(q),192):
        j=min(len(q),h+192)
        y=np.tile(IDX,j-h)
        r,d=run(np.repeat(x[h:j],25,axis=0),y,detail=True)
        ks=d[:,:,8]
        mt=[fn(ks[:,ST==i]) for fn in (lambda a:a.mean(1),lambda a:a.min(1),lambda a:(a<1-1e-10).sum(1)) for i in range(4)]
        mem[h:j]=np.column_stack([r]+mt).reshape(j-h,25,-1)
        del d,ks
        if h%9600==0: print('grid',j,flush=True)
    mem.flush()
    (C/'grid.done').write_text(str(len(q)))
if __name__=='__main__':grid()
