"""Reverse differentiate A's actual daily state recurrences, then check the full nonlinear trial."""
from core import *
def backward(saved,stage_grad=False):
    hist,taw,u,raw=saved
    n=len(hist[0][0])
    # outputs B, Y, S, ET ; states depletion, surface depletion, mixed green fraction
    count=7 if stage_grad else 4
    ad=np.zeros((count,n));ad[2]=-1
    ah=np.zeros_like(ad);af=np.zeros_like(ad)
    g=np.empty((count,n,T));lengths=J.sum(0)
    for t in range(T-1,-1,-1):
        D,H,nd,nh,gf,f,vol,old,et,vt,ve,ks,kr,ev=hist[t]
        ah*=nh<26
        ae=ad.copy();ae[0]+=1-gf;ae[3]+=1.
        af[0]-=et
        atr=ae.copy();atr[1]+=u[t]
        if stage_grad and ST[t]<3:atr[4+ST[t]]+=1/(vt*lengths[ST[t]])
        aev=ae+ah
        soil=ev<ve*kr
        aD=ad-atr*(vt/((1-raw)*taw[t])*(ks<1.))-aev*(.5*soil)
        aH=ah-aev*(ve/17*(~soil & (H>9)))
        aD*=D>0;aH*=H>0
        g[:,:,t]=-aD-aH-af*(gf/vol)
        ad=aD+af*((gf-f)/vol)
        ah=aH
        af*=old/vol
    return g
def check_grad():
    rng=np.random.default_rng(7811)
    x=rng.uniform(.2,5.7,(25,T)); v=rng.normal(size=x.shape)
    r,t=run(x,IDX,tape=True);grad=backward(t)
    def val(w):
        q=run(w,IDX);return np.array([q[:,1],q[:,3],q[:,4],q[:,1]+q[:,2]])
    gap=abs((val(x+1e-5*v)-val(x-1e-5*v))/2e-5-(grad*v).sum(-1))
    print('Directional derivative errors',gap.max(1));assert gap.max()<1e-5
    save(pd.DataFrame(gap.T,columns=['B','Y','S1','ET']).assign(year=YRS),'gradient_check.csv')
def block_basis(width,offset=0):
    k=(np.arange(T)+offset)//width
    return np.eye(k.max()+1)[k].T
def obj(r,j):
    return np.choose(j,[r[:,1],r[:,0],r[:,15],-r[:,3]])
def feasible(r,y,loss,stock):
    return ((r[:,3]+1e-11>=BASE_R[y,3]*(1-loss/100))&
            ((stock==0)|(r[:,4]>=BASE_R[y,4]-1e-9)))
def recourse(x,y,loss,stock,j,widths=(7,5,3,1),nstep=24,cap=CAP,e=1.,seed=0,stage=False):
    """Batch of separate epsilon-constrained optimizations. Blocks restrict increments, not dates.
    Project the descent direction into two linearized half-spaces with the day box.
    Use the exact simulator for all candidate acceptance tests, never the Taylor model.
    """
    rng=np.random.default_rng(CFG['seed']+seed)
    floor=BASE_R[y,3]*(1-loss/100);smin=BASE_R[y,4]
    r=run(x,y,e=e); ok=feasible(r,y,loss,stock)
    if not np.all(ok):raise ValueError(('initial feasibility',np.sum(~ok)))
    yield 0,x.copy(),r.copy()
    for width in widths:
        step=np.full(len(x),1.7 if not stage else 11.)
        basis=W if stage else block_basis(width,0 if not seed else int(width//2))
        for it in range(nstep):
            r,t=run(x,y,tape=True,e=e)
            g=backward(t);del t
            gb,gy,gs,ge=g
            gc=gb.copy();gc[j==1]=1
            wf=j==2
            gc[wf]=ge[wf]-r[wf,15,None]/10*gy[wf]
            gc[j==3]=-gy[j==3]
            if width>1 or stage:
                gc,gy,gs=[a@basis.T for a in (gc,gy,gs)]
                if stage:
                    lo=-(x@J);hi=QMAX+lo
                else:
                    k=np.flatnonzero(np.r_[True,np.diff(basis.argmax(0))!=0])
                    lo=-np.minimum.reduceat(x,k,axis=1)
                    hi=cap-np.maximum.reduceat(x,k,axis=1)
            else:lo=-x;hi=cap-x
            if seed and it%6==0:gc+=rng.normal(size=gc.shape)*np.std(gc,axis=1,keepdims=True)*.1
            # Project onto the feasible cone near active constraints, then handle bounds.
            v=-gc
            for _ in range(3):
                v=np.where(((lo>=-1e-8)&(v<0))|((hi<=1e-8)&(v>0)),0,v)
                for a,lhs,active in [(gy,r[:,3]-floor,np.ones(len(r),bool)),(gs,r[:,4]-smin,stock==1)]:
                    near=active & (lhs<(1e-4 if a is gy else .01))
                    use=np.where(((hi<1e-8)&(a>0))|((lo>-1e-8)&(a<0)),0,a)
                    corr=np.maximum(0,-(a*v).sum(1)/((use*use).sum(1)+1e-18))*near
                    v+=corr[:,None]*use
            v*=step[:,None]/np.maximum(abs(v).max(1,keepdims=True),1e-10)
            # Keep the two linearized floors simultaneously; actual constraints are tested below.
            v=np.clip(v,lo,hi)
            for _ in range(4):
                for a,lhs,gate in [(gy,r[:,3]-floor,1),(gs,r[:,4]-smin,stock)]:
                    free=np.where(((hi-v<1e-9)&(a>0))|((v-lo<1e-9)&(a<0)),0,a)
                    margin=step**2*(.00002 if a is gy else .001)/(100 if stage else 1)
                    corr=np.maximum(0,margin-lhs-(a*v).sum(1))*gate
                    v=np.clip(v+free*(corr/((free*free).sum(1)+1e-19))[:,None],lo,hi)
            z=np.clip(x+(v@basis if width>1 or stage else v),0,cap)
            b=run(z,y,e=e)
            better=feasible(b,y,loss,stock)&(obj(b,j)<obj(r,j)-1e-11)
            x[better]=z[better];r[better]=b[better]
            step=np.clip(step*np.where(better,1.35,.54),1e-5,14 if stage else 3)
            if it in {nstep//2-1,nstep-1}:yield width,x.copy(),r.copy()
if __name__=='__main__':check_grad()
