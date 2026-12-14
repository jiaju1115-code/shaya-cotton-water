"""Independent readback of saved witnesses, primal/dual and physical checks."""
from core import *
from pool import chosen
from relax import relax
from control import prefix_test
from adjoint import check_grad
from member_b.balance import trace
MAJOR=['four']+[a+b for a in ['season','event','synergy'] for b in ['','_noextra','_protected']]
def tables():
    solution=pd.concat([read(name+'_solutions.csv') for name in MAJOR],ignore_index=True)
    keys=['family','stock','limit','objective']
    out=pd.DataFrame([dict(zip(keys,k))|compare(d) for k,d in solution.groupby(keys,sort=False)])
    save(out,'objectives.csv')
    env=out[(out.stock==1)&(out.objective=='blue')].pivot(index='limit',columns='family',values='saveB')
    save(env.reset_index(),'potential.csv')
    save(solution,'objectives_year.csv.gz')
    # Only unmodified, hindsight scenarios share the two daily cap certificates.
    certificates=read('lp_bounds.csv')
    b=solution[(solution.family.isin(['season','event']))&(solution.objective=='blue')].copy()
    b['cap']=np.where(b.family=='event',30.,CAP).round(6);certificates['cap']=certificates.cap.round(6)
    b=b.merge(certificates,on=['cap','year','limit'],how='left',validate='many_to_one')
    b['gap_m3ha']=b.B_m3ha-b.LB_m3ha;b['gap_pp']=b.saving_ceiling-b.saveB
    assert b.gap_m3ha.min()>-1e-6
    save(b,'optimality_year.csv')
    save(b.groupby(['family','stock','limit'],as_index=False)[['B_m3ha','LB_m3ha','gap_m3ha','saveB','saving_ceiling','gap_pp']].mean(),'optimality.csv')
    # Explicit failures across all years. A year can pass yield and still use more blue.
    z=read('dynamic_year.csv.gz')
    z['blue_ok']=z.saveB>1e-8;z['yield_ok']=z.loss<=z.limit+1e-8;z['stock_ok']=z.dS>=-1e-7
    z['both']=z.blue_ok&z.valid
    z=z.merge(read('rain_audit.csv')[['year','causal_Pe']],on='year')
    z['ET0']=ET0.sum(1)[z.year-2000]
    save(z[~z.both],'dynamic_failures.csv.gz')
    sc=z[(z.objective=='meanB')&(z.stock==1)].copy()
    sc['weather_class']=np.where(sc.causal_Pe<np.median(PC.sum(1)),'drier','wetter')
    save(sc.groupby(['family','limit','weather_class'],as_index=False).agg(n=('year','count'),joint_pass=('both','sum'),saveB=('saveB','mean'),loss=('loss','mean'),I=('I','mean')),'weather_class.csv')
    priority=read('comparison_year.csv')
    z=priority[priority.plan.isin(['base','B193','four0','season0','season_protected0','budget0','protected0','protected3','evap','synergy0','protected_evap0','mpc0','mpc3'])].copy()
    z['ET0']=ET0.sum(1)[z.year-2000]
    save(z,'key_year.csv')
    save(z.groupby(['plan'],as_index=False).agg(n=('year','count'),earliest=('first_doy','min'),mean_first=('first_doy','mean'),latest=('last_doy','max'),max_dry=('longest_dry_gap','max'),mean_days=('days','mean'),min_K2=('Kmin2','min'),min_K3=('Kmin3','min'),max_I=('I','max'),more_I=('I',lambda v:(v>400+1e-7).sum())),'practical_risks.csv')
def verify():
    check_inputs();prefix_test();check_grad()
    log={}
    for name in MAJOR:
        d,x=chosen(name)
        factor=.85 if name.startswith('synergy') else 1.
        cap=30 if name.startswith('event') else CAP
        y=d.year.values-2000
        assert x.shape==(len(d),169) and x.min()>-1e-8 and x.max()<=cap+1e-7
        actual,dd=frame(x,y,e=factor)
        for col in actual.columns:
            np.testing.assert_allclose(actual[col],d[col],rtol=1e-8,atol=1e-7,equal_nan=True,err_msg=name+col)
        assert (d.loss<=d.limit+1.e-7).all() and ((d.stock==0)|(d.dS>=-1.e-7)).all()
        if name.endswith(('_protected','_noextra')):assert d.I.max()<=400+1e-7
        if name.endswith('_protected'):
            k=run(BASE,IDX,stages=True)[:,19:22]
            assert np.min(d[['K1','K2','K3']].values-k[y])>=-1.e-8
        assert np.max(abs(dd[:,:,13]-(300-dd[:,:,10])))<1.e-8
        front=read(name+'_front.csv.gz');vec=np.load(RES/(name+'_front_decisions.npz'))['x']
        assert len(vec)==len(front)
        for _,p in front.groupby(['family','year','stock']):
            assert (np.diff(p.Y)>=-1e-8).all() and (np.diff(p.B)>=-1e-8).all()
        for i in range(0,len(vec),4000):
            xx=vec[i:i+4000]
            if xx.shape[1]==4:xx=xx@W
            s=front.iloc[i:i+4000]
            v=run(xx,s.year.to_numpy()-2000,e=factor)
            np.testing.assert_allclose(v,s[COLS].values,atol=1e-7,rtol=1e-8)
        log[name]=dict(solutions=len(d),front=len(front),residual=float(abs(actual.resid).max()))
    # A code rerun on the original weather inputs and B's independent source accounting
    err=[];b_err=[]
    for name in ['four','season','season_noextra','season_protected','event']:
        d,x=chosen(name)
        k=np.flatnonzero((d.objective=='blue')&(d.stock==1))
        for h in k:
            y=int(d.year[h]);a=np.zeros(367);a[DAY]=x[h]
            r,z=m.simulate(weather(y),a);z=np.array(z)
            err.append(max(abs(r['ET']-d.E[h]-d['T'][h]),abs(r['Yseed']-d.Y[h]),abs(r['I']-d.I[h]),abs(r['DP']-d.DP[h])))
            _,flux,_=trace(300,.5,0,z[None,:,6],a[None,DAY],np.zeros((1,T)),z[None,:,2],z[None,:,1],z[None,:,7])
            b_err.append(abs(10*flux[0,:,:2,1:].sum()-d.B_m3ha[h]))
    assert max(err)<1e-6 and max(b_err)<1e-6
    log['A_and_B_independent']={'n':len(err),'max_gap':max(err),'max_blue_error_m3ha':max(b_err)}
    # Read every nominated fixed and dynamic calendar; do not re-fit on the test period.
    for key in ['fixed','screen','common','dynamic']:
        f=read(key+'_year.csv.gz')
        w=np.load(RES/(key+'_days.npz'))['x']
        if key!='dynamic':w=np.repeat(w,25,axis=0)
        assert len(f)==len(w)
        for fact in [1.,.85]:
            h=f.factor==fact if 'factor' in f else np.full(len(f),fact==1.)
            if not np.any(h):continue
            val=run(w[h],f.year.to_numpy()[h]-2000,causal_rain=key=='dynamic',e=fact)
            np.testing.assert_allclose(val,f.loc[h,COLS].values,atol=1e-7,rtol=1e-8)
        if key!='dynamic':assert (f.loss<=f.limit+1e-7).all()
        log[key]=len(f)
    a=read('comparison_year.csv')
    assert abs(a.save_E+a.save_T+a.gain_G-a.dB_m3ha/10).max()<1e-7
    assert abs(a.save_BE+a.save_BT-a.dB_m3ha/10).max()<1e-7
    assert abs(a.I+a.Pe+a.S0-a.S1-a.E-a['T']-a.DP).max()<1e-7
    q=read('interaction.csv')
    assert abs(q.joint-q.scheduling-q.evaporation-q.overlap-q.reopt).max()<1e-7
    b=read('lp_bounds.csv');w=np.load(RES/'lp_duals.npz')['multipliers']
    for k,row in b.iterrows():
        i=int(row.year)-2000
        A,rhs,u,c=relax(i,row.cap);rhs[-1]=-BASE_R[i,3]*(1-row.limit/100)
        assert w[k].max()<=0.
        val=rhs@w[k]+np.minimum(c-A.T@w[k],0)@u
        assert val>=row.dual_ET-1e-7
    log['dual_checks']=len(b)
    log['archive']={'output_tables':len(list(RES.glob('*.csv*'))),'noncausal_switch':'tests with altered future forcing passed'}
    (RES/'checks.json').write_text(json.dumps(log,indent=2,default=float))
    print(log)
if __name__=='__main__':tables();verify()
