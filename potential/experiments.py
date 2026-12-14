"""Frequency, one-day omissions, weather, mechanisms, structural counterfactuals, and conditional costs."""
from control import *
from policy import PARAM
from pool import chosen
def pulses():
    xs=[];meta=[]
    a,b=np.flatnonzero(BASE)[[0,-1]]
    for gap in [1,3,4,5,7,9]:
        for lag in range(gap):
            t=np.arange(a+lag,b+1,gap)
            x=np.zeros(T);x[t]=400/len(t);assert x.max()<=30
            xs.append(x);meta.append((gap,lag))
    xs=np.array(xs);z=np.repeat(xs,25,axis=0)
    df,_=frame(z,np.tile(IDX,len(xs)))
    df['spacing']=np.repeat([a for a,b in meta],25);df['offset']=np.repeat([b for a,b in meta],25)
    df['fits_template_cap']=df.Imax<=CAP+1e-9
    save(df,'pulse_year.csv')
    np.savez_compressed(RES/'pulse_days.npz',x=xs)
    save(df.groupby('spacing',as_index=False)[['I','days','Imax','saveB','Y','loss','E','T','DP','S1','rainET']].mean(),'pulse_summary.csv')
    k=np.flatnonzero(BASE>0)
    x=np.tile(BASE,(len(k),1));x[np.arange(len(k)),k]=0
    d=[]
    for j,a in enumerate(k):
        z,_=frame(x[j],IDX)
        z['omit_doy']=100+a;z['omitted_mm']=BASE[a]
        z['yield_cost_kgm3']=(BASE_R[:,3]-z.Y)*100/BASE[a]
        d.append(z)
    z=pd.concat(d,ignore_index=True);save(z,'omission_year.csv.gz')
    z['no_loss']=z.loss<=1e-8;z['strong']=z.no_loss&(z.dS>=-1e-8)&(z.saveB>1e-8)
    save(z.groupby('omit_doy',as_index=False).agg(mm=('omitted_mm','mean'),avg_loss=('loss','mean'),max_loss=('loss','max'),B_saved=('dB_m3ha','mean'),dS=('dS','mean'),no_loss=('no_loss','sum'),strong=('strong','sum')),'omission.csv')
def oracle(fam,limit=0,stock=1,ob='blue'):
    d,x=chosen(fam)
    k=(d.family==fam)&(d.limit==limit)&(d.stock==stock)&(d.objective==ob)
    assert np.array_equal(d.year[k],YRS)
    return x[k]
def policy(family,l=0,stock=1,objective='meanB'):
    d=pd.read_csv(RES/'locked_rules.csv',float_precision='round_trip')
    a=d[(d.family==family)&(d.stock==stock)&(d.limit==l)&(d.objective==objective)]
    assert len(a)==1
    return np.repeat(a[PARAM].values,25,axis=0)
def common(g='budget',l=0,f=1.,ob='meanB'):
    h=read('common_summary.csv');k=(h.guard==g)&(h.limit==l)&(h.factor==f)&(h.objective==ob)
    v=np.load(RES/'common_days.npz')['x'][k]
    assert len(v)==1
    return np.tile(v[0],(25,1))
def schedules():
    base=np.tile(BASE,(25,1))
    plans={'base':(base,1.),'B193':(np.tile(B193,(25,1)),1.),'evap':(base,.85)}
    for l in [0,3]:
        for name in ['four','season','season_noextra','season_protected','event','event_protected','synergy','synergy_noextra','synergy_protected']:
            plans[name+str(l)]=(oracle(name,l),.85 if 'synergy' in name else 1.)
        plans['minWF'+str(l)]=(oracle('season',l,1,'footprint'),1.)
        plans['minI'+str(l)]=(oracle('season',l,1,'irrigation'),1.)
        plans['minI_free'+str(l)]=(oracle('season',l,0,'irrigation'),1.)
        for g in ['end','budget','protected']:
            plans[g+str(l)]=(common(g,l),1.)
            plans[g+'_evap'+str(l)]=(common(g,l,.85),.85)
        plans['day_hold'+str(l)]=(oracle('season',l),.85)
        plans['protect_hold'+str(l)]=(common('protected',l),.85)
    return plans
def details():
    plans=schedules();sheets=[];data=[];stats=[];schedules_all=[]
    def add(label,x,fact=1.,causal=False,dyn=None):
        ref=run(BASE,IDX,causal_rain=causal)
        if dyn:
            a,b=dyn
            r,d=execute(policy(a,b),IDX,a,True,e=fact);x=d[:,:,0]
            frame0=metrics(r,x,IDX,d,ref=ref,cr=True)
        else:frame0,d=frame(x,IDX,ref=ref,e=fact,causal_rain=causal)
        assert np.max(abs(frame0.resid))<1e-8
        frame0['save_E']=ref[:,6]-frame0.E;frame0['save_T']=ref[:,7]-frame0['T']
        frame0['gain_G']=frame0.G-ref[:,2];frame0['gain_rain']=frame0.rainET-ref[:,13]
        frame0['save_BE']=ref[:,8]-frame0.BE;frame0['save_BT']=ref[:,9]-frame0.BT
        frame0['dDP']=frame0.DP-ref[:,5]
        frame0['refY']=ref[:,3];frame0['refB']=ref[:,1];frame0['refI']=ref[:,0]
        frame0['refET']=ref[:,6]+ref[:,7];frame0['refS']=ref[:,4]
        frame0['plan']=label;frame0['factor']=fact;frame0['weather']='prefix' if causal else 'original'
        frame0['backup_mm']=np.maximum(0,-frame0.dS)
        frame0['net_I_if_restore']=400-frame0.I-frame0.backup_mm
        frame0['stress_proxy']=frame0.K3
        active=d[:,:,0]>1.e-8
        frame0['first_doy']=100+np.argmax(active,1)
        frame0['last_doy']=268-np.argmax(active[:,::-1],1)
        frame0['longest_dry_gap']=np.maximum.reduce([frame0.first_doy-100,268-frame0.last_doy,frame0.gap_max-1])
        data.append(frame0);stats.append(dict(plan=label,factor=fact,weather=frame0.weather.iloc[0])|compare(frame0))
        f=pd.DataFrame(d.reshape(-1,len(DC)),columns=DC)
        f['plan']=label;f['year']=np.repeat(YRS,T)
        f['doy']=np.tile(DAY,25);f['stage']=np.tile(ST+1,25)
        f['date']=(pd.to_datetime(f.year.astype(str)) +pd.to_timedelta(f.doy-1,unit='D')).dt.strftime('%Y-%m-%d')
        f['rain']=P.ravel();f['ET0']=ET0.ravel();f['TAW']=np.tile(170*Z,25)
        f['active']=f.I>1e-8
        sheets.append(f)
        if not dyn and np.allclose(x,x[0],atol=1e-10,rtol=0):
            schedules_all.append(pd.Series(x[0],name=label))
    for k,(x,e) in plans.items():add(k,x,e)
    add('causal_base',BASE,causal=True);add('causal_B193',B193,causal=True)
    for name in ['uniform','stage','recent','mpc']:
        for l in [0,3]:
            add(name+str(l),None,1.,True,(name,l));add(name+'_evap'+str(l),None,.85,True,(name,l))
    df=pd.concat(data,ignore_index=True)
    da=pd.concat(sheets,ignore_index=True)
    save(df,'comparison_year.csv')
    save(pd.DataFrame(stats),'comparison_summary.csv')
    save(da,'calendar_daily.csv.gz')
    save(da[da.plan.isin(['base','B193','budget0','protected0','protected3','protected_evap0','mpc0','mpc3'])],'key_calendars.csv.gz')
    save(pd.concat(schedules_all,axis=1).assign(doy=DAY,stage=ST+1),'fixed_calendar.csv')
    mech=['I','Y','q1','q2','q3','q4','B_m3ha','G_m3ha','E','T','BE','BT','G','rainET','initET','DP','S1','dS','save_E','save_T','gain_G','gain_rain','save_BE','save_BT','saveB','saveI','loss','dB_m3ha','dDP','backup_mm','net_I_if_restore','K1','K2','K3','K4','days','runs','Imax','gap_mean','gap_max']
    save(df.groupby('plan',as_index=False)[mech].mean(),'mechanism.csv')
    save(da.groupby(['plan','stage'],as_index=False).agg(Ks=('Ks','mean'),minKs=('Ks','min'),I_total=('I','sum'),E_total=('E','sum'),T_total=('T','sum'),rainET_total=('rainET','sum'),blueE_total=('BE','sum'),blueT_total=('BT','sum'),sumY=('dY','sum')).assign(years=25),'mechanism_stage.csv')
    rec=[]
    for l in [0,3]:
        for fam,hold,joint in [('season','day_hold','synergy'),('protected','protect_hold','protected_evap')]:
            def sub(p):return df[df.plan==p].sort_values('year').reset_index(drop=True)
            a=sub('base');b=sub(fam+str(l));c=sub('evap');d=sub(hold+str(l));z=sub(joint+str(l))
            for col in ['B_m3ha','I','Y','E','T']:
                names=dict(scheduling=a[col]-b[col],evaporation=a[col]-c[col],same_calendar=a[col]-d[col],overlap=(a[col]-d[col])-(a[col]-b[col])-(a[col]-c[col]),reopt=d[col]-z[col],joint=a[col]-z[col])
                rec.append(pd.DataFrame(names).assign(metric=col,family=fam,limit=l,year=YRS))
    save(pd.concat(rec,ignore_index=True),'interaction.csv')
    return df
def sensitivity():
    plans=schedules()
    names=['base','B193','four0','season0','season_noextra0','event0','season_protected0','minI0','minI_free0','budget0','protected0','protected3','synergy0','protected_evap0']
    # Re-run held schedules, including the same parameter for both members of each pair.
    conditions=[('nominal',1.)]+[(k,v) for k,vals in dict(d0=[15.,30.],g0=[0.,.25,.75,1.],raw=[.30,.40],wp=[.12,.14],e=[.70,.85,1.15],wpm=[.9,1.1],penalty=[.10,.20]).items() for v in vals]
    ans=[]
    for k,v in conditions:
        kw={} if k=='nominal' else {k:v}
        b=run(BASE,IDX,**kw)
        for nm in names:
            x,f=plans[nm]
            pars={**kw,'e':kw.get('e',1.)*f}
            z,_=frame(x,IDX,ref=b,**pars)
            z['refY']=b[:,3];z['refB']=b[:,1];z['effect_E']=pars['e']
            ans.append(z.assign(plan=nm,param=k,value=v))
    x=pd.concat(ans,ignore_index=True);save(x,'sensitivity_year.csv.gz')
    save(pd.DataFrame([dict(plan=n,param=k,value=v)|compare(z) for (n,k,v),z in x.groupby(['plan','param','value'])]),'sensitivity_summary.csv')
def economics(d):
    # Currency parameters below are synthetic examples, not prices or subsidies.
    a=[]
    for p,w,k in [(5,0,0),(7,.2,0),(7,.2,300),(7,.2,1000),(9,.5,300)]:
        z=d[['year','plan','dB_m3ha']].copy()
        z['p']=p;z['w']=w;z['K']=k
        z['yield_income']=1000*p*(d.Y-d.refY);z['water_credit']=w*(400-d.I)*10
        z['breakeven_K']=z.yield_income+z.water_credit
        z['net']=z.breakeven_K-k
        z['min_payment']=np.maximum(0,-z.net)
        z['per_saved_m3']=np.where(z.dB_m3ha>1e-6,z.min_payment/z.dB_m3ha.replace(0,np.nan),np.nan)
        z['eligible']=z.dB_m3ha>1e-6
        a.append(z[~d.plan.isin(['base','causal_base'])])
    out=pd.concat(a,ignore_index=True)
    save(out,'economics_year.csv.gz')
    rec=[]
    for (n,p,w,k),u in out.groupby(['plan','p','w','K']):
        ok=u.eligible
        rec.append([n,p,w,k,u.net.mean(),u.breakeven_K.mean(),max(0,-u.net.mean()),u.min_payment.mean(),ok.sum(),u.loc[ok,'min_payment'].sum()/u.loc[ok,'dB_m3ha'].sum() if ok.any() else np.nan])
    save(pd.DataFrame(rec,columns='plan p w K mean_net breakeven_K pooled_payment annual_payment eligible_years rate_eligible'.split()),'economics.csv')
if __name__=='__main__':
    pulses();print('frequency and omission done',flush=True)
    df=details();economics(df);print('mechanism done',flush=True)
    sensitivity()
