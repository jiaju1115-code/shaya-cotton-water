"""Interval enclosure on the full four-stage box, not a Lipschitz guess.
All lower/upper evaluations include small outward guards. The analytic relaxation in
audit.py is independent of this numerical diagnostic.
"""
from core import *
def bounds(lo,hi,years):
    # f is a green fraction upper envelope. H and D evolve in opposite monotone directions.
    yy=years
    n=len(yy);dl,dh,hl,hh,b,y=np.zeros((6,n));f=np.full(n,.5)
    a=(lo@W).T.copy();c=(hi@W).T.copy()
    p0,tt,ee,u=[ar[yy].T.copy() for ar in [PE,TT,EE,U]]
    for t in range(T):
        z=170*Z[t];p=p0[t]
        small=300-dh;large=300-dl
        f=np.minimum(1.,np.maximum((f*small+p)/(small+p+a[t]),(f*large+p)/(large+p+a[t]))+1e-12)
        D0=np.maximum(0.,dl-p-c[t]);D1=np.maximum(0.,dh-p-a[t])
        H0=np.maximum(0.,hl-p-c[t]);H1=np.maximum(0.,hh-p-a[t])
        def trans(d):return tt[t]*np.minimum(1.,(z-d)/(.65*z))
        def evap(h,d):return np.minimum(ee[t]*np.minimum(1.,(26-h)/17),.5*(z-d))
        tl=trans(D1);th=trans(D0)
        b+=(1-f)*(tl+evap(H1,D1))
        y+=u[t]*th
        dl=np.maximum(0.,D0+th+evap(H1,D0)-1e-10)
        dh=np.minimum(z,D1+tl+evap(H0,D1)+1e-10)
        hl=np.maximum(0.,H0+evap(H0,D1)-1e-10)
        hh=np.minimum(26.,H1+evap(H1,D0)+1e-10)
    return np.column_stack([b-1e-7,y+1e-8,300-dl+1e-7])
def enclose(lo,hi,y):
    return np.vstack([bounds(lo[a:a+5000],hi[a:a+5000],y[a:a+5000]) for a in range(0,len(y),5000)])
def attempt(fix,stock=1):
    # Evaluate the most promising unresolved boxes first. Never discard the unsplit remainder.
    fam='four400' if fix else 'four'
    d=read('four_solutions.csv')
    limits=[0,3]
    upper=np.stack([d[(d.family==fam)&(d.objective=='blue')&(d.stock==stock)&(d.limit==l)].sort_values('year').B.values for l in limits])
    goals=BASE_R[:,3]*(1-np.array(limits)[:,None]/100)
    splits=[np.linspace(0.,v,int(np.ceil(v/28))+1) for v in QMAX]
    import itertools
    leaf=np.array(list(itertools.product(*[np.arange(len(t)-1) for t in splits])))
    low=np.column_stack([t[leaf[:,j]] for j,t in enumerate(splits)])
    high=np.column_stack([t[leaf[:,j]+1] for j,t in enumerate(splits)])
    yy=np.tile(IDX,len(low));lo=np.repeat(low,25,axis=0);hi=np.repeat(high,25,axis=0)
    def evaluate(lo,hi,yy):
        if fix:
            ok=(lo.sum(1)<=400+1e-9)&(hi.sum(1)>=400-1e-9)
            lo,hi,yy=lo[ok],hi[ok],yy[ok]
            lo,hi=np.maximum(lo,400-hi.sum(1,keepdims=True)+hi-1e-9),np.minimum(hi,400-lo.sum(1,keepdims=True)+lo+1e-9)
        v=enclose(lo,hi,yy)
        return lo,hi,yy,v
    lo,hi,yy,v=evaluate(lo,hi,yy)
    # Random containment tests
    k=np.arange(min(1000,len(yy)))
    rr=run(((lo[k]+hi[k])*.5)@W,yy[k])
    assert (v[k,0]<=rr[:,1]).all() and (v[k,1]>=rr[:,3]).all() and (v[k,2]>=rr[:,4]).all()
    notes=[]
    for it in range(11):
        use=np.zeros(len(yy),bool);priority=np.full(len(yy),1e10)
        for h,l in enumerate(limits):
            ok=(v[:,1]>=goals[h,yy])&(v[:,0]<upper[h,yy])&(v[:,2]>=BASE_R[yy,4])
            use |=ok
            priority=np.minimum(priority,np.where(ok,v[:,0]-upper[h,yy],np.inf))
            for i in IDX:
                k=ok&(yy==i)
                lb=min([upper[h,i],v[k,0].min(initial=np.inf)])
                notes.append([fam,l,YRS[i],it,k.sum(),lb*10,upper[h,i]*10,(upper[h,i]-lb)*10])
        print(fam,it,int(use.sum()),np.mean(np.array([n[-1] for n in notes[-50:]])),flush=True)
        if it==10 or not use.any():break
        keep=np.flatnonzero(use)
        todo=keep[priority[keep].argsort()[:4200]]
        hold=use.copy();hold[todo]=False
        dim=(hi[todo]-lo[todo]).argmax(1);row=np.arange(len(todo))
        mid=(lo[todo,dim]+hi[todo,dim])*.5
        p=lo[todo].copy();q=hi[todo].copy()
        p[row,dim]=mid;q[row,dim]=mid
        l2,h2,y2,v2=evaluate(np.r_[lo[todo],p],np.r_[q,hi[todo]],np.tile(yy[todo],2))
        lo,hi,yy,v=(np.concatenate([a[hold],b]) for a,b in zip((lo,hi,yy,v),(l2,h2,y2,v2)))
    return notes
if __name__=='__main__':
    save(pd.DataFrame(attempt(True)+attempt(False),columns='family limit year split unresolved interval_lb feasible_upper gap'.split()),'four_interval.csv')
