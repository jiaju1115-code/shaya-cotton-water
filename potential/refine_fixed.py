"""A common 169-day calendar under 25 simultaneous sets of constraints. Local sequential LP."""
from scipy.optimize import linprog
from adjoint import backward
from fixed import *
CATS=['free','end','budget','protected']
CRIT=['meanB','worstB','meanI','meanWF']
def feasibility(q,l,guard):
    return ((q[:,3]>=BASE_R[:,3]*(1-l/100)-1.e-10).all()
        and (guard=='free' or (q[:,4]>=BASE_R[:,4]-1.e-8).all())
        and (guard not in CATS[2:] or q[:,0].max()<=400+1.e-8)
        and (guard!='protected' or np.min(q[:,19:22]-K0[:,:3])>=-1.e-9))
def cost(q,kind):
    return [q[:,1].mean(),(q[:,1]/BASE_R[:,1]).max(),q[:,0].mean(),q[:,15].mean()][kind]
def solve_fixed(v,loss,guard,fact,kind,rounds=25):
    radius=.5;q=run(v,IDX,e=fact,stages=True)
    assert feasibility(q,loss,guard)
    original=cost(q,kind)
    accepted=0;proposals=0
    for step in range(rounds):
        r,hist=run(v,IDX,e=fact,tape=True)
        g=backward(hist,True)
        parts=[-g[1]*100];rhs=[100*(q[:,3]-BASE_R[:,3]*(1-loss/100))]
        if guard!='free':
            parts.append(-g[2]);rhs.append(q[:,4]-BASE_R[:,4])
        if guard in CATS[2:]:
            parts.append(np.ones((1,T)));rhs.append([400-v.sum()])
        if guard=='protected':
            parts.append(-g[4:].reshape(-1,T)*100)
            rhs.append((q[:,19:22]-K0[:,:3]).T.ravel()*100)
        A=np.vstack(parts);b=np.maximum(np.concatenate(rhs),0.)
        c=[g[0].mean(0),np.zeros(T),np.ones(T),((10*g[3]-r[:,15,None]*g[1])/r[:,3,None]).mean(0)][kind]
        box=list(zip(np.maximum(-v,-radius),np.minimum(CAP-v,radius)))
        if kind==1:
            A=np.vstack([np.column_stack([A,np.zeros(len(A))]),np.column_stack([g[0],-BASE_R[:,1]])])
            b=np.r_[b,-q[:,1]];c=np.r_[c,1.];box.append((0,None))
        sol=linprog(c,A_ub=A,b_ub=b,bounds=box,method='highs',options={'primal_feasibility_tolerance':1e-9})
        if not sol.success:break
        dz=sol.x[:T]
        if abs(dz).max()<1e-7:break
        scale=2.**(-np.arange(9))
        z=np.clip(v+dz*scale[:,None],0,CAP)
        q1=run(np.repeat(z,25,axis=0),np.tile(IDX,len(z)),e=fact,stages=True).reshape(len(z),25,-1)
        proposals+=len(z)
        scores=np.array([cost(a,kind) if feasibility(a,loss,guard) else np.inf for a in q1])
        if scores.min()<cost(q,kind)-1e-10:
            h=scores.argmin();v=z[h].copy();q=q1[h].copy()
            radius=np.clip(radius*(1.4 if h==0 else .75),.0001,4);accepted+=1
        else:radius*=.27
        if radius<5e-5:break
    return v,[original,cost(q,kind),accepted,proposals]
def evalset(x,fact):
    state=[]
    for i in range(0,len(x),192):
        z=x[i:i+192]
        q=run(np.repeat(z,25,axis=0),np.tile(IDX,len(z)),e=fact,stages=True)
        state.append(summary(q.reshape(len(z),25,-1)))
    return np.vstack(state)
def common():
    logs=[];rec=[];xx=[]
    init=np.vstack([BASE,B193,np.load(RES/'fixed_days.npz')['x'],np.load(RES/'screen_days.npz')['x']])
    for fact in [1.,CFG['evap_factor']]:
        z=np.unique(init,axis=0);v=evalset(z,fact)
        def find(g,l,j):
            m=v[:,0]<=l+1e-9
            if g!='free':m&=v[:,1]>=-1e-8
            if g in CATS[2:]:m&=v[:,2]<=400+1e-8
            if g=='protected':m&=v[:,3]>=-1e-9
            h=np.flatnonzero(m)
            return z[h[v[h,4+j].argmin()]]
        for g in CATS[::-1]:
            jobs=[]
            for l in L:
                for j in ([0,1,2,3] if l in [0,3] else [0]):
                    a=find(g,l,j)
                    x,log=solve_fixed(a,l,g,fact,j,rounds=22)
                    jobs.append(x);logs.append([fact,g,l,CRIT[j],*log])
            z=np.vstack([z,jobs]);v=np.vstack([v,evalset(np.array(jobs),fact)])
            print(fact,g,v[-len(jobs),4],flush=True)
        for g,l,j in product(CATS,L,range(4)):
            x=find(g,l,j);df,d=frame(x,IDX,e=fact)
            rec.append(df.assign(factor=fact,guard=g,limit=l,objective=CRIT[j]));xx.append(x)
        init=z
    out=pd.concat(rec,ignore_index=True)
    save(out,'common_year.csv.gz')
    save(pd.DataFrame(logs,columns='factor guard limit objective initial final accepted evaluations'.split()),'common_convergence.csv')
    np.savez_compressed(RES/'common_days.npz',x=xx)
    keys=['factor','guard','limit','objective']
    save(pd.DataFrame([dict(zip(keys,k))|compare(p) for k,p in out.groupby(keys,sort=False)]),'common_summary.csv')
if __name__=='__main__':common()
