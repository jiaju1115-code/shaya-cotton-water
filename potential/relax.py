"""A necessary-condition outer LP and a dual lower certificate, separate from local optimizers."""
from core import *
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
def relax(i,cap):
    z=170*Z;a=TT[i];b=EE[i];pe=PE[i]
    assert (b<.5*z).all()
    D,H,tr,es=np.arange(4*T).reshape(4,T)
    ii=[];jj=[];vv=[];rhs=[]
    def add(coeff,right):
        for j,v in coeff.items():ii.append(len(rhs));jj.append(j);vv.append(v)
        rhs.append(right)
    dh=hh=0.
    for t in range(T):
        # D,H are after wetting and before ET. Compute upper envelopes independently.
        dh=min(z[t],max(0,dh-pe[t])+1e-8) if t else 0.
        hh=min(26.,max(0,hh-pe[t])+1e-8) if t else 0.
        v=min(b[t],.5*(z[t]-dh))
        add({D[t]:1},dh);add({H[t]:1},hh)
        add({tr[t]:-1,D[t]:-a[t]/z[t]},-a[t])
        add({tr[t]:1,D[t]:a[t]/(.65*z[t])},a[t]/.65)
        add({es[t]:-1,H[t]:-v/26},-v)
        add({es[t]:-1},-v*min(1,(26-hh)/17))
        add({es[t]:1,H[t]:b[t]/17},26*b[t]/17)
        add({H[t]:1,D[t]:-1},0.)
        if t:
            for k,flows in [(D,[tr,es]),(H,[es])]:
                lin={k[t]:1,k[t-1]:-1,**{f[t-1]:-1 for f in flows}}
                add(lin,0.)
                add({j:-v0 for j,v0 in lin.items()},pe[t]+cap)
            # Common inflow cannot increase the gap between root and surface depletion.
            add({D[t]:1,H[t]:-1,D[t-1]:-1,tr[t-1]:-1,H[t-1]:1},0)
        dh=dh+a[t]*min(1,(1-dh/z[t])/.65)+min(b[t],.5*(z[t]-dh))
        hh=hh+b[t]*min(1,(26-hh)/17)
    add(dict(zip(tr,-U[i])),0)
    A=coo_matrix((vv,(ii,jj)),shape=(len(rhs),4*T)).tocsr()
    upper=np.r_[z,np.full(T,26),a,b]
    return A,np.array(rhs),upper,np.r_[np.zeros(2*T),np.ones(2*T)]
def certificate():
    out=[];w=[]
    for cap in [CAP,30.]:
        for i in IDX:
            a,b,u,c=relax(i,cap)
            r,days=run(BASE,[i],detail=True)
            d=days[0]
            x=np.r_[d[:,10]-d[:,2]-d[:,3],d[:,11]-d[:,2],d[:,3],d[:,2]]
            peak=(a@x-b)[:-1].max()
            assert peak<1.e-8
            for l in L:
                b[-1]=-BASE_R[i,3]*(1-l/100)
                lp=linprog(c,A_ub=a,b_ub=b,bounds=np.column_stack([np.zeros(len(c)),u]),method='highs')
                assert lp.success
                # Any nonpositive vector is allowed. Roundoff in the LP's reported reduced costs
                # is handled by recomputing the residual against finite upper bounds.
                lam=np.minimum(0.,lp.ineqlin.marginals)
                w.append(lam);reduced=c-a.T@lam
                v=b@lam+np.minimum(reduced,0.)@u-1.e-6
                assert v<=lp.fun+1.e-7 and lp.fun-v<1e-4
                future=np.cumsum((TT[i]+EE[i])[::-1])[::-1]
                upperG=150*(1-np.exp(-v/130))+PE[i]@(1-np.exp(-np.minimum(future,v)/130))
                assert (150+PE[i].sum())*np.exp(-v/130)/130<1.
                val=max(0,v-upperG)*10
                out.append([cap,YRS[i],l,v,lp.fun,upperG,val,100*(1-val/10/BASE_R[i,1]),peak])
    save(pd.DataFrame(out,columns='cap year limit dual_ET primal_ET G_upper_at_dual LB_m3ha saving_ceiling max_ref_violation'.split()),'lp_bounds.csv')
    np.savez_compressed(RES/'lp_duals.npz',multipliers=w)
if __name__=='__main__':certificate()
