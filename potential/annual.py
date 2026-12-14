"""Local sequential LP for the best annual schedules. Run after refine_fixed.py.
The first stage and common-calendar candidates remain accessible as separate experiments.
"""
from scipy.optimize import linprog
from pool import *
from adjoint import backward
from fixed import K0
def good(r,y,l,g):
    ok=feasible(r,y,l,g>0)
    ok&=(g<2)|(r[:,0]<=400+1e-8)
    ok&=(g<3)|((r[:,19:22]>=K0[y,:3]-1e-9).all(1))
    return ok
def fit(x,y,l,guard,j,cap,fact):
    radius=np.full(len(x),.7);q=run(x,y,stages=True,e=fact)
    assert good(q,y,l,guard).all()
    floor=BASE_R[y,3]*(1-l/100)
    for step in range(21):
        r,h=run(x,y,e=fact,tape=True)
        grads=backward(h,True);del h
        moves=np.zeros_like(x)
        for k,i in enumerate(y):
            if radius[k]<2e-5:continue
            gb,gy,gs,ge,*gk=grads[:,k]
            a=[-100*gy];b=[100*(q[k,3]-floor[k])]
            if guard[k]>=1:
                a.append(-gs);b.append(q[k,4]-BASE_R[i,4])
            if guard[k]>=2:
                a.append(np.ones(T));b.append(400-q[k,0])
            if guard[k]>=3:
                a.extend(-100*np.array(gk));b.extend(100*(q[k,19:22]-K0[i,:3]))
            c=[gb,np.ones(T),ge-q[k,15]*.1*gy][j[k]]
            box=np.stack([np.maximum(-x[k],-radius[k]),np.minimum(cap-x[k],radius[k])],1)
            ans=linprog(c,A_ub=a,b_ub=np.maximum(b,0.),bounds=box,method='highs')
            if ans.success:moves[k]=ans.x
            if np.max(abs(moves[k]))<1e-8:radius[k]=0.
        trial=np.clip(x+moves,0,cap)
        v=run(trial,y,e=fact,stages=True)
        ok=good(v,y,l,guard)&(obj(v,j)<obj(q,j)-1e-10)
        x[ok]=trial[ok];q[ok]=v[ok]
        radius=np.minimum(3.,radius*np.where(ok,1.45,.34))
        if step in [0,4,10,20]:
            print('LP iteration',step,ok.sum(),flush=True)
            yield step,x.copy(),q.copy()
def seedpool(name):
    label={'season':'daybest','event':'cap30','synergy':'joint'}[name]
    fact=.85 if name=='synergy' else 1.
    cap=30. if name=='event' else CAP
    dd=read('common_summary.csv')
    f=np.load(RES/'common_days.npz')['x'][dd.factor==fact]
    libraries=[]
    for a in ['four',label]+(['season'] if name!='season' else []):
        d,u=chosen(a);libraries.append((d.year.to_numpy(),u))
        p=read(a+'_front.csv.gz');z=np.load(RES/(a+'_front_decisions.npz'))['x']
        libraries.append((p.year.to_numpy(),z@W if z.shape[1]==4 else z))
    jobs=[];init=[];dct={}
    for i in IDX:
        full=np.vstack([BASE,B193,f]+[t[y==YRS[i]] for y,t in libraries])
        x=full[(full.max(1)<=cap+1e-8)&(full.min(1)>=-1e-9)]
        # Collapse duplicate witnesses only, without rounding the actual inputs.
        _,idx=np.unique(x.round(10),axis=0,return_index=True)
        x=np.clip(x[np.sort(idx)],0,cap)
        q=np.vstack([run(x[a:a+4000],np.full(len(x[a:a+4000]),i),stages=True,e=fact) for a in range(0,len(x),4000)])
        dct[i]=(x,q)
        for g in range(4):
            for l in L:
                ii=np.flatnonzero(good(q,np.full(len(x),i),np.full(len(x),l),np.full(len(x),g)))
                for j in (range(3) if g<=1 else [0]):
                    tag=[q[:,1],q[:,0],q[:,15]][j]
                    h=ii[tag[ii].argmin()]
                    init.append(x[h]);jobs.append((i,l,g,j))
    return dct,np.array(jobs),np.array(init),cap,fact
def annual(name):
    dct,jobs,x,cap,fact=seedpool(name)
    y,l,g,j=jobs.T;y=y.astype(int);g=g.astype(int);j=j.astype(int)
    pool=[('seed',x.copy(),run(x,y,stages=True,e=fact))]
    for step,w,v in fit(x.copy(),y,l,g,j,cap,fact):pool.append(('LP'+str(step),w,v))
    hist=[]
    for lab,w,v in pool:
        h=pd.DataFrame(v[:,:19],columns=COLS)
        h['year']=YRS[y];h['limit']=l;h['guard']=g;h['objective']=np.array(OBJECT)[j];h['round']=lab
        hist.append(h)
    save(pd.concat(hist,ignore_index=True),name+'_lp.csv.gz')
    books=[Book(name+suffix) for suffix in ['','_noextra','_protected']]
    for i in IDX:
        x,r=dct[i];h=y==i
        zz=np.vstack([x]+[w[h] for lab,w,v in pool]);rr=np.vstack([r]+[v[h] for lab,w,v in pool])
        labels=np.r_[np.full(len(x),'archive'),np.repeat([lab for lab,w,v in pool],h.sum())]
        for k,book in enumerate(books):
            valid=np.ones(len(rr),bool)
            if k>=1:valid&=rr[:,0]<=400+1.e-8
            if k>=2:valid&=(rr[:,19:22]>=K0[i,:3]-1e-9).all(1)
            book.record(book.name,i,rr[valid,:19],zz[valid],labels[valid])
    for book in books:book.finish(fact)
if __name__=='__main__':
    for k in sys.argv[1:] or ['season','event','synergy']:annual(k)
