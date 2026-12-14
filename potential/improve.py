from pool import *
from dual import solve
def improve(old,new):
    e=CFG['evap_factor'] if new=='joint' else 1.
    cap=30 if new=='cap30' else CAP
    d,x=chosen(old);y=d.year.values-2000;l=d.limit.values;s=d.stock.values;j=d.objective.map(OBJECT.index).values
    inputs=[('first',x.copy(),run(x,y,e=e))]
    if new!='daybest':
        other,m=chosen('daybest')
        r=run(m,y,e=e);ok=feasible(r,y,l,s)
        q=inputs[0][2]
        ix=ok&(obj(r,j)<obj(q,j))
        x[ix]=m[ix]
        inputs.append(('inherit',x.copy(),run(x,y,e=e)))
    for k,z in enumerate([x.copy(),np.tile(BASE,(len(y),1))]):
        for width,w,r in solve(z,y,l,s,j,cap=cap,e=e,nstep=28 if k==0 else 18):
            inputs.append(('dual%d_%d'%(k,width),w,r))
            print(new,k,width,round((1-r[(s==1)&(j==0)&(l==0),1]/BASE_R[:,1]).mean()*100,4),flush=True)
    sel=(j==0);u=np.tile(BASE,(sel.sum(),1))
    f,fs=chosen('four')
    ids=(f.family=='four400')&(f.objective=='blue')
    u[:]=fs[ids];ix=~feasible(run(u,y[sel],e=e),y[sel],l[sel],s[sel]);u[ix]=BASE
    for width,w,r in solve(u,y[sel],l[sel],s[sel],np.zeros(sel.sum(),int),cap=cap,e=e,nstep=18,conserve=True):
        z=x.copy();z[sel]=w
        inputs.append(('noextra_'+str(width),z,run(z,y,e=e)))
    book=Book(new);limited=Book(new+'_noextra')
    ff=read(old+'_front.csv.gz');vx=np.load(RES/(old+'_front_decisions.npz'))['x']
    log=[]
    for lab,xx,rr in inputs:
        h=d[['year','limit','stock','objective']].copy();h['round']=lab
        log.append(pd.concat([h,pd.DataFrame(rr,columns=COLS)],axis=1))
    save(pd.concat(log,ignore_index=True),new+'_convergence.csv.gz')
    for i in IDX:
        mask=y==i;ii=ff.year==YRS[i]
        extra=np.r_[vx[ii],fs[f.year==YRS[i]],BASE[None,:],B193[None,:]]
        xx=np.vstack([a[mask] for _,a,_ in inputs]+[extra])
        rv=np.vstack([a[mask] for _,_,a in inputs]+[run(extra,np.full(len(extra),i),e=e)])
        src=np.r_[np.repeat([n for n,x,r in inputs],mask.sum()),np.full(len(extra),'earlier')]
        book.record(new,i,rv,xx,src)
        pick=rv[:,0]<=400+1e-8
        limited.record(new+'_noextra',i,rv[pick],xx[pick],src[pick])
    book.finish(e);limited.finish(e)
if __name__=='__main__':
    for a,b in [('daily','daybest'),('wide30','cap30'),('combo','joint')]:improve(a,b)
