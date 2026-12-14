"""Second solver: bound-constrained dual projection along yield marginal values."""
from adjoint import *
def project(c,a,lo,hi,right):
    # Min ||z-c||^2 subject to l<=z<=u and a*z>=right.
    # z=clip(c+lambda*a). Newton on a piecewise-linear monotone function with brackets.
    z=np.clip(c,lo,hi)
    m=(z*a).sum(1)<right
    if not m.any():return z
    co,g,lower,upper,goal=c[m],a[m],lo[m],hi[m],right[m]
    left=np.zeros(len(g));high=np.full(len(g),1.e5)
    v=np.maximum(0.,(goal-(co*g).sum(1))/((g*g).sum(1)+1e-19))
    for _ in range(16):
        t=co+v[:,None]*g
        p=np.clip(t,lower,upper)
        gap=goal-(p*g).sum(1)
        active=abs(gap)>1e-11
        if not active.any():break
        left=np.where(gap>0,v,left);high=np.where(gap<=0,v,high)
        den=((g*g)*((t>=lower)&(t<=upper))).sum(1)
        new=v+gap/np.maximum(den,1e-18)
        v=np.where(active,np.where((new>left)&(new<high),new,(left+high)*.5),v)
    z[m]=np.clip(co+v[:,None]*g,lower,upper)
    return z
def solve(x,y,loss,stock,j,cap=CAP,e=1.,blocks=(7,5,3,1),nstep=20,conserve=False):
    floor=BASE_R[y,3]*(1-loss/100);smin=BASE_R[y,4]
    for width in blocks:
        step=np.full(len(x),9./width)
        basis=block_basis(width)
        for it in range(nstep if width>1 else nstep*2):
            r,t=run(x,y,tape=True,e=e);gb,gy,gs,ge=backward(t);del t
            gc=gb.copy();gc[j==1]=1
            wf=j==2;gc[wf]=ge[wf]-r[wf,15,None]/10*gy[wf]
            if width>1:
                gc,gy,gs=[a@basis.T for a in (gc,gy,gs)]
                k=np.flatnonzero(np.r_[True,np.diff(basis.argmax(0))!=0])
                lo=-np.minimum.reduceat(x,k,axis=1);hi=cap-np.maximum.reduceat(x,k,axis=1)
            else:lo=-x;hi=cap-x
            c=-gc*step[:,None]
            # Sequential multipliers. Keep a small nonlinear safety margin and backtrack on rejection.
            rhs=floor-r[:,3]+np.minimum(step*width*.00015,.001)
            vs=np.where(stock==1,smin-r[:,4]+.001,-1e6)
            if conserve:
                vi=r[:,0]-400+1e-5
                gi=-np.tile(basis.sum(1),(len(x),1))
            v=project(c,gy,lo,hi,rhs)
            for _ in range(4):
                m=(gs*v).sum(1)<vs-1e-8
                if conserve:m|=(gi*v).sum(1)<vi-1e-8
                if not m.any():break
                t=project(v[m],gs[m],lo[m],hi[m],vs[m])
                if conserve:t=project(t,gi[m],lo[m],hi[m],vi[m])
                v[m]=project(t,gy[m],lo[m],hi[m],rhs[m])
            z=np.clip(x+(v@basis if width>1 else v),0,cap)
            b=run(z,y,e=e)
            ok=feasible(b,y,loss,stock)&(obj(b,j)<obj(r,j)-1e-10)
            if conserve:ok &= b[:,0]<=400+1e-8
            x[ok]=z[ok];r[ok]=b[ok]
            step=np.clip(step*np.where(ok,1.25,.45),1e-4,100/width)
        yield width,x.copy(),r.copy()
