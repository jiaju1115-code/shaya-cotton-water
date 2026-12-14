"""Freeze a finite policy family on train and validation. Test evaluation lives in a separate command."""
from control import *
KINDS=['uniform','stage','recent','mpc']
TR=np.arange(CFG['train'][0]-2000,CFG['train'][1]-1999)
VA=np.arange(CFG['validation'][0]-2000,CFG['validation'][1]-1999)
TE=np.arange(CFG['test'][0]-2000,CFG['test'][1]-1999)
assert np.array_equal(np.r_[TR,VA,TE],IDX)
PARAM=['trigger'+str(j) for j in range(1,5)]+['refill'+str(j) for j in range(1,5)]+['weight','spacing']
def sample(fam):
    rng=np.random.default_rng(CFG['seed']+KINDS.index(fam))
    if fam=='uniform':
        return np.array([[t]*4+[h]*4+[0,g] for t in np.arange(.05,1.001,.005) for h in [.0125,.025,.04,.08,.25,1] for g in [1,2]])
    n=2100 if fam=='mpc' else 9000
    # Broad exploration and an independent stratified set that spans common depletion levels.
    a=rng.random((n,4));a[n//2:]=.28+.58*a[n//2:]
    b=rng.choice([.015,.025,.035,.045,.06,.12,1.],size=(n,4))
    if fam=='mpc':b[:]=0
    u=np.zeros(n) if fam=='stage' else (10**rng.uniform(-2,1,n) if fam=='mpc' else rng.uniform(.1,2,n))
    gap=rng.choice([1,1,1,1,2],n) if fam!='mpc' else np.ones(n)
    return np.column_stack([a,b,u,gap])
def scoring(theta,fam,years):
    parts=[]
    for k in range(0,len(theta),300):
        z=theta[k:k+300]
        parts.append(execute(np.repeat(z,len(years),axis=0),np.tile(years,len(z)),fam).reshape(len(z),len(years),-1))
    q=np.vstack(parts)
    return q
def risk(r,years):
    br=run(BASE,years,causal_rain=True)
    loss=100*(1-r[:,:,3]/br[:,3]);save=100*(1-r[:,:,1]/br[:,1])
    return np.column_stack([loss.max(1),(r[:,:,4]-br[:,4]).min(1),r[:,:,1].mean(1),-save.min(1),r[:,:,0].mean(1),r[:,:,15].mean(1)])
def freeze():
    rec=[]
    for fam in KINDS:
        theta=sample(fam);n0=len(theta)
        tr=scoring(theta,fam,TR);a=risk(tr,TR)
        # Select diverse parents on training only and locally perturb triggers. No holdout inspection.
        par=[]
        for loss in L:
            for end in [0,1]:
                gap=np.maximum(0.,a[:,0]-loss)+end*np.maximum(0.,-a[:,1])/4
                for j in [2,3,4,5]:par.extend(np.lexsort((a[:,j],gap))[:3])
        rng=np.random.default_rng(CFG['seed']+100+KINDS.index(fam))
        extra=theta[np.repeat(np.unique(par),16)].copy()
        extra[:,:4]=np.clip(extra[:,:4]+rng.normal(0,.02,(len(extra),1 if fam=='uniform' else 4)),.001,1)
        theta=np.vstack([theta,extra]);tr=np.vstack([tr,scoring(extra,fam,TR)])
        va=scoring(theta,fam,VA);a=risk(tr,TR);v=risk(va,VA);av=risk(np.concatenate([tr,va],1),np.r_[TR,VA])
        np.savez_compressed(C/(fam+'_fit.npz'),theta=theta,train=tr,validation=va)
        for end in [0,1]:
            for loss in L:
                for j,ob in enumerate(['meanB','worstB','meanI','meanWF'],2):
                    def violation(m):return np.maximum(0,m[:,0]-loss)+end*np.maximum(0,-m[:,1])/4
                    ta=violation(a);tv=violation(v)
                    # No-feasible is explicit. Ranking first on violations then performance.
                    i=np.lexsort((np.arange(len(a)),av[:,j],tv,ta))[0]
                    rec.append([fam,end,loss,ob,i,len(theta),int((ta==0).sum()),int(((ta==0)&(tv==0)).sum()),ta[i],tv[i],*theta[i]])
        print('frozen',fam,len(theta),flush=True)
    names='family stock limit objective fit_index candidates train_feasible both_feasible train_violation validation_violation'.split()
    d=pd.DataFrame(rec,columns=names+PARAM)
    d.to_csv(RES/'locked_rules.csv',index=False,encoding='utf-8-sig',float_format='%.17g')
    lock={a.name:sha(a) for a in [ROOT/'design.json',ROOT/'control.py',ROOT/'policy.py',RES/'locked_rules.csv']}
    (RES/'locked_rules.json').write_text(json.dumps(lock,indent=2))
def holdout():
    lock=json.loads((RES/'locked_rules.json').read_text())
    for f in [ROOT/'design.json',ROOT/'control.py',ROOT/'policy.py',RES/'locked_rules.csv']:assert sha(f)==lock[f.name]
    d=pd.read_csv(RES/'locked_rules.csv',float_precision='round_trip')
    parts=[];records=[];arr=[];sc=[]
    for fam in KINDS:
        h=d[d.family==fam];theta=h[PARAM].values
        y=np.tile(IDX,len(theta));r,a=execute(np.repeat(theta,25,axis=0),y,fam,True)
        br=run(BASE,y,causal_rain=True)
        df=metrics(r,a[:,:,0],y,a,ref=br,cr=True)
        df=pd.concat([h.loc[h.index.repeat(25)].reset_index(drop=True),df],axis=1)
        df['valid']=(df.loss<=df.limit+1e-8)&((df.stock==0)|(df.dS>=-1e-8))
        df['split']=np.where(y<VA[0],'train',np.where(y<TE[0],'validation','test'))
        parts.append(df);arr.append(a[:,:,0])
        for key,p in df.groupby(['family','stock','limit','objective'],sort=False):
            for k in ['all','train','validation','test']:
                sub=p if k=='all' else p[p.split==k]
                records.append(dict(zip(['family','stock','limit','objective'],key))|dict(split=k,passed=int(sub.valid.sum()),fit_feasible=int(sub.both_feasible.iloc[0]>0))|compare(sub))
    save(pd.concat(parts,ignore_index=True),'dynamic_year.csv.gz')
    save(pd.DataFrame(records),'dynamic_summary.csv')
    np.savez_compressed(RES/'dynamic_days.npz',x=np.vstack(arr))
    forecast_check();prefix_test()
if __name__=='__main__': {'freeze':freeze,'test':holdout}[sys.argv[1]]()
