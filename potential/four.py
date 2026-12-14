from pool import *
from adjoint import recourse
def four():
    z,q,allr=loadgrid()
    records=[]; fixed=abs(q.sum(1)-400)<1e-7
    group=z.group.values
    for i in IDX:
        r=allr[:,i,:len(COLS)].copy()
        for start,mask in enumerate([np.ones(len(r),bool),np.isin(group,['base','fixed20','box20','simplex0','random0']),np.isin(group,['base','simplex1','random1'])]):
            k=np.flatnonzero(mask);part=r[k]
            for s in range(2):
                for f in [0,1]:
                    for l,j,h in picks(part,i,s,f):
                        if j==3 and l>0:continue
                        records.append([start,i,s,f,l,j,k[h]])
    job=np.array(records)
    seed,y,s,f,l,j,k=[a.astype(int) if c!=4 else a for c,a in enumerate(job.T)]
    cur=q[k].copy()
    log=[];qu=[];rs=[];src=[]
    def keep(tag):
        qu.append(cur.copy());rs.append(run(cur@W,y));src.append(tag)
        v=rs[-1];assert np.all(feasible(v,y,l,s)) and np.max(abs(v[f==1,0]-400))<1e-7
        mask=(j==0)&(l==0)&(s==1)&(f==0)
        print(tag,round(100*(1-(v[mask,1]/BASE_R[y[mask],1]).mean()),4),flush=True)
    keep('grid')
    # Direction set includes total-changing and total-preserving moves. Vectorized batch.
    eye=np.eye(4);dirs=np.array([a-b for a in eye for b in eye if np.any(a!=b)]+list(eye)+list(-eye))
    def poll(scale,rounds):
        nonlocal cur
        for repeat in range(rounds):
            for a in range(0,len(cur),360):
                sel=np.arange(a,min(len(cur),a+360))
                old=cur[sel]
                trial=np.concatenate([old[:,None,:],old[:,None,:]+dirs*scale],axis=1)
                ok=((trial>=-1e-10)&(trial<=QMAX+1e-10)).all(2)&((f[sel,None]==0)|(abs(trial.sum(2)-400)<1e-7))
                ii,kk=np.nonzero(ok);h=sel[ii]
                val=run(np.maximum(0,trial[ii,kk])@W,y[h])
                sc=np.full(ok.shape,np.inf)
                sc[ii,kk]=np.where(feasible(val,y[h],l[h],s[h]),obj(val,j[h]),np.inf)
                cur[sel]=trial[np.arange(len(sel)),sc.argmin(1)]
    for a in [10,5,2,1,.5,.1,.02]:
        poll(a,3)
        keep('poll'+str(a))
    # Independent algorithm using local exact derivatives, variable total only.
    k0=np.flatnonzero(f==0)
    for b,x,v in recourse(cur[k0]@W,y[k0],l[k0],s[k0],j[k0],widths=(1,),nstep=32,stage=True):
        if b:cur[k0]=x@J
    keep('adjoint')
    for a in [.1,.01,.001]:
        poll(a,2);keep('fine'+str(a))
    r0=np.stack(rs);q0=np.stack(qu)
    log=pd.DataFrame(np.tile(job,(len(src),1)),columns=['start','yi','stock','fixed','limit','j','grid_index'])
    log['step']=np.repeat(src,len(job));log['year']=2000+log.yi
    log['objective']=np.array(OBJECT)[log.j.astype(int)]
    keepdf=pd.concat([log,pd.DataFrame(q0.reshape(-1,4),columns=['q1','q2','q3','q4']),pd.DataFrame(r0.reshape(-1,len(COLS)),columns=COLS)],axis=1)
    save(keepdf,'four_convergence.csv.gz')
    book=Book('four')
    for i in IDX:
        ext=q0[:,y==i].reshape(-1,4);x=np.r_[q,ext]
        r=np.r_[allr[:,i,:len(COLS)],r0[:,y==i].reshape(-1,len(COLS))]
        labs=np.r_[group,np.repeat(src,(y==i).sum())]
        for family,fix in [('four400',True),('four',False)]:book.record(family,i,r,x,labs,fix)
    book.finish()
if __name__=='__main__':four()
