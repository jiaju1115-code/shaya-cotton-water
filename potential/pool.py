"""Post-select the full nondominated set and separately constrained objectives. No scalar score substitutes."""
from core import *
from adjoint import feasible,obj
OBJECT=['blue','irrigation','footprint','yield']
def front(r):
    # Sort by increasing B breaking ties by descending Y. Equal points need only one witness.
    k=np.lexsort((-r[:,3],r[:,1]))
    a=r[k,3]
    return k[a>np.r_[-np.inf,np.maximum.accumulate(a)[:-1]]]
def picks(r,i,stock=0,fixed=False):
    ok=np.ones(len(r),bool)
    if stock:ok &= r[:,4]>=BASE_R[i,4]-1e-9
    if fixed:ok &= abs(r[:,0]-400)<1e-7
    for l in L:
        k=np.flatnonzero(ok&(r[:,3]>=BASE_R[i,3]*(1-l/100)-1e-11))
        if not len(k):continue
        for j in ([0,3] if fixed else [0,1,2]):
            score=[r[:,1],r[:,0],r[:,15],-r[:,3]][j][k]
            yield l,j,k[np.argmin(score)]
def summarize_pool(family,i,r,x,labels,fixed=False):
    """x can be q or daily. Export all nominated policies and their actual daily witnesses."""
    sol=[];points=[];witness=[]
    for s in range(2):
        ids=np.flatnonzero((r[:,4]>=BASE_R[i,4]-1e-9) if s else np.ones(len(r),bool))
        if fixed:ids=ids[abs(r[ids,0]-400)<1e-7]
        if not len(ids):continue
        k=ids[front(r[ids])]
        pf=pd.DataFrame(r[k,:len(COLS)],columns=COLS)
        pf['source']=labels[k];pf['year']=YRS[i];pf['stock']=s;pf['family']=family
        points.append(pf);witness.append(x[k])
        for l,j,h in picks(r,i,s,fixed):
            sol.append((family,s,l,OBJECT[j],labels[h],h))
    return sol,points,witness
class Book:
    def __init__(self,name):
        self.name=name;self.sol=[];self.pf=[];self.vec=[];self.x=[];self.y=[]
    def record(self,fam,i,r,x,labels,fixed=False):
        a,b,c=summarize_pool(fam,i,r,x,np.asarray(labels),fixed)
        self.sol.extend(a);self.pf.extend(b);self.vec.extend(c)
        self.x.extend(x[h[-1]] for h in a);self.y.extend([i]*len(a))
    def finish(self,e=1.):
        m=pd.DataFrame(self.sol,columns=['family','stock','limit','objective','source','index']).drop(columns='index')
        z=np.array(self.x)
        if z.shape[1]==4:z=z@W
        y=np.array(self.y)
        df,d=frame(z,y,e=e)
        df=pd.concat([m,df],axis=1)
        assert (df.loss<=df.limit+1e-7).all()
        assert ((df.stock==0)|(df.dS>=-1e-7)).all()
        save(df,self.name+'_solutions.csv')
        np.savez_compressed(RES/(self.name+'_days.npz'),x=z,y=YRS[y])
        ff=pd.concat(self.pf,ignore_index=True)
        ff['B_m3ha']=10*ff.B
        ff['saveB']=100*(1-ff.B/BASE_R[ff.year-2000,1])
        ff['loss']=100*(1-ff.Y/BASE_R[ff.year-2000,3])
        save(ff,self.name+'_front.csv.gz')
        np.savez_compressed(RES/(self.name+'_front_decisions.npz'),x=np.vstack(self.vec))
        print(self.name,len(df),len(ff),df[(df.stock==1)&(df.objective=='blue')].groupby(['family','limit']).saveB.mean(),flush=True)
def loadgrid():
    z=pd.read_csv(C/'grid.csv');q=z[['q1','q2','q3','q4']].values
    assert int((C/'grid.done').read_text())==len(q)
    return z,q,np.load(C/'grid_year.npy',mmap_mode='r')
def chosen(name):
    return read(name+'_solutions.csv'),np.load(RES/(name+'_days.npz'))['x']
