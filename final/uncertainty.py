"""Matched structural tests, backcasts, source decomposition, daily files and relaxation."""
from evaluate import *
BASEID='single_plain'
PICK='pilot_joint_both'
BLUE='both_22385'
CASH='both_22885'
UNIT='both_23193'
MGT='plain_19988'
ALT='pilot_stable_both'
scenarios={
    'central':{},'spring15':dict(d0=15),'spring30':dict(d0=30),
    'WP12':dict(wp=.12),'WP15':dict(wp=.15),'stomata55':dict(psto=.55),
    'linear':dict(shape=0),'early':dict(emerge=8),'slow':dict(cgc=.065),
    'cap88':dict(canopy=.88),'memory0':dict(memory=0),'memory8':dict(memory=.08),
    'fill70':dict(ratio=.7),'HI35':dict(hi=.35),'late_insensitive':dict(sink=0),
    'weak':dict(gain=.5),'absent':dict(gain=0),'strong':dict(gain=1.2),
    'winter05':dict(offK=.05),'winter20':dict(offK=.2),
    'fresh':dict(ec=.5),'brackish':dict(ec=3.),'leach50':dict(eff=.5),
    'hotdry':dict(d0=15,psto=.55,emerge=8,canopy=.88,gain=.5),
}
KEYS=[MGT,'plain_23243','both_23581',BLUE,'both_22589',CASH,UNIT,PICK,ALT,'pilot_joint_wet','pilot_best_both','roll_both','stage_plain']
def controls():
    return {v['kind']+'_'+v['tech']:v for v in json.loads((TAB/'frozen.json').read_text('utf8'))}
def sensitive():
    sm=read('summary').set_index('plan');records=[];years=[]
    fixed={k:fetch(k) for k in KEYS}
    c=controls()
    for test,opt in scenarios.items():
        x=np.stack([BASE[None,:].repeat(25,0)]+[fixed[k] for k in KEYS])
        flags=np.repeat([(0,0)]+[TECH[sm.loc[k,'tech']] for k in KEYS],25,0)
        for i,k in enumerate(KEYS,1):
            if k in c:
                _,q=simulate(np.array([c[k]['pars']]),c[k]['kind'],c[k]['tech'],**opt)
                x[i]=q[0]
        a,q=full(x,film=flags[:,0],wet=flags[:,1],**opt)
        b={k:v[:1] for k,v in a.items()}
        judge(a,q,b)
        for i,k in enumerate(KEYS,1):
            ok=a['passNonY'][i]&(a['loss'][i]<=1e-7)&(a['Y'][i]>1e-8)
            records.append(dict(plan=k,test=test,save=a['save'][i].mean(),low=a['save'][i].min(),
                dB=a['dB'][i].mean(),dI=a['dI'][i].mean(),loss=np.nanmean(a['loss'][i]),
                worst=np.nanmax(a['loss'][i]),failedStand=int((a['Y'][i]<=1e-8).sum()),ok=ok.sum(),yieldOK=(a['loss'][i]<=1e-7).sum(),B=a['BA'][i].mean(),
                Y=a['Y'][i].mean(),Y0=b['Y'][0].mean(),blueOK=(a['dB'][i]>0).sum()))
            for j in Y:
                years.append(dict(plan=k,test=test,year=j+2000,ok=ok[j],**{key:a[key][i,j] for key in
                     'BA IA I Y dB dI save loss stock agr minK minC'.split()}))
    s=pd.DataFrame(records);save(s,'sensitivity');save(pd.DataFrame(years),'perturbed_years')
    print(s.groupby('plan').agg({'ok':'sum','yieldOK':'sum','low':'min','save':'min','worst':'max'}).round(2))
def details():
    annual=read('annual');sm=read('summary').set_index('plan')
    daily=[];control=controls();colors=[]
    for k in [BASEID]+KEYS+['late','PI_both_0']:
        tech=sm.loc[k,'tech'];f,w=TECH[tech]
        x=fetch(k)
        a,q,d=crop(x,Y,film=f,wet=w,detail=True)
        for g0 in [0,.5,1,None]:
            g=join(a,start=g0)
            colors.append(dict(plan=k,start='periodic' if g0 is None else g0,BA=g['BA'].mean(),first=g['BA'][0,0],last=g['BA'][0,-1],spring=g['f0'].mean()))
        ref=annual.query('plan==@k')
        assert np.max(abs(ref.Y-a['Y']))<1e-6 and np.max(abs(ref.BA-g['BA'][0]))<1e-6
        if k in [BASEID,PICK,MGT,ALT,BLUE,'roll_both','late','PI_both_0']:
            for i in Y:
                z=pd.DataFrame(d[i],columns=DAILY)
                z['fG']=z.initial*g['f0'][0,i]+z.rain
                z['blueET']=(1-z.fG)*(z.E+z['T']);z['greenET']=z.fG*(z.E+z['T'])
                z.insert(0,'date',WEATHER.Date.to_numpy().reshape(25,169)[i]);z.insert(0,'plan',k)
                z['day']=np.arange(1,170);z['stage']=ST+1;z['rainfall']=old.P[i];z['ET0']=old.ET0[i]
                daily.append(z)
    save(pd.DataFrame(colors),'start_colour')
    # Compact for Git. The CRC and mtime are deterministic.
    pd.concat(daily).to_csv(TAB/'daily.csv.gz',index=False,float_format='%.8g',lineterminator='\n',
                            compression={'method':'gzip','mtime':0,'compresslevel':7})

    out=WEATHER[['Year','Date','DOY','PRECTOTCORR','ET0']].copy()
    out.columns=['年份','日期','年积日','降雨_mm','参考蒸散_mm']
    out['生育日']=np.tile(np.arange(1,170),25)
    for label,k in [('原400',BASEID),('短间隔组合',PICK),('单调日程',MGT),('稳健组合',ALT),('探索上限',BLUE),('滚动组合','roll_both'),('逐年先知','PI_both_0')]:
        out[label+'_mm']=fetch(k).ravel()
    save(out,'灌水日历')
    # Decompose into two exact non-overlapping identities. Do not add between the two.
    decomp=sm[['save','dI','dB','loss']].copy()
    for col in 'BE BT offBE E T offE DA DP winterI I S'.split():
        decomp['d'+('Icrop' if col=='I' else col)]=(sm.loc[BASEID,col]-sm[col])*10
    decomp['moreG']=(sm.GA-sm.loc[BASEID,'GA'])*10
    decomp['morePe']=(sm.Pe-sm.loc[BASEID,'Pe'])*10
    assert abs(decomp.dBE+decomp.dBT+decomp.doffBE-decomp.dB).max()<1e-5
    assert abs(decomp.dE+decomp.dT+decomp.doffE+decomp.moreG-decomp.dB).max()<1e-5
    decomp['dIA']=sm.dI
    save(decomp.reset_index(),'mechanisms')
    ann=annual.copy()
    ann['climate']=np.where(ann.grossP<=np.quantile(old.P.sum(1),.25),'dry',np.where(ann.grossP>=np.quantile(old.P.sum(1),.75),'wet','normal'))
    ann['split']=np.where(ann.year<2015,'train',np.where(ann.year<2020,'validation','test'))
    ann['pass0']=ann.passNonY&(ann.loss<=1e-7)
    for name in ['climate','split']:
        save(ann.groupby(['plan',name]).agg(n=('Y','size'),dB=('dB','mean'),dI=('dI','mean'),save=('save','mean'),worst=('loss','max'),
             low=('save','min'),loss=('loss','mean'),ok=('pass0','sum')).reset_index(),name)
    save(ann[~ann.pass0&ann.family.isin(['fixed','four','pilot','dynamic'])][['plan','year','climate','split','grossP','I','S','loss','save','gear','stock','agr','minK','minC']],'failures')
def theoretical():
    ann=read('annual')
    b=ann[ann.plan==BASEID];sm=read('summary').set_index('plan')
    p=cfg['physics'];sel=read('selection');out=[]
    for cap in cfg['drop']:
        target=b.Y.to_numpy()*(1-cap/100)
        tr_need=target*.85/(.01*p['wpstar']*p['hi'])
        et=np.sort(old.ET0,axis=1)
        assert np.min(et)>.1
        limit=1.1*p['canopy']
        tr=(np.clip(tr_need[:,None]-np.arange(169)*limit,0,limit)*et).sum(1)
        # Periodic total change in all green stores equals zero, so annual green ET <= total input.
        floor=max(0,(tr-b.Pe.values-OFFP).mean())
        k=sel.query('family=="all" and cap==@cap and objective=="BA"').plan.iloc[0]
        z=sm.loc[k]
        out.append(dict(cap=cap,plan=k,lower=10*floor,Yreq=target.mean(),minT=tr.mean(),feasible=10*z.BA,
                        gap=10*(z.BA-floor),maxPct=100*(1-floor/b.BA.mean()),achievedRatio=100*(1-z.BA/b.BA.mean()),
                        achievedMean=z.save,oracle=sm.loc[f'PI_both_{cap}','save'],management=sm.loc[sel.query(
                        'family=="fixed" and cap==@cap and tech=="plain" and objective=="BA"').plan.iloc[0],'save']))
    save(pd.DataFrame(out),'bounds')
    r=sm.reset_index()
    r['maxAdditionalGreen_mm']=old.P.mean(0).sum()+OFFP.mean()-r.GA
    r['residualGreen_mm']=old.PC.mean(0).sum()+OFFP.mean()-r.GA
    save(r[['plan','maxAdditionalGreen_mm','residualGreen_mm','GA','G','offG','rainET','initET','newET','greenDP','runoff']],'green')
def crosscheck():
    ac=pd.concat([read('ac_finalists'),read('ac_pilot')])
    h=pd.concat([read('original_check'),read('original_pilot')])
    z=read('annual').merge(h,on=['plan','year']).merge(ac[['plan','year','Y','ET','I','CC']],on=['plan','year'],suffixes=('','ac'))
    assert len(z)==len(h) and ac.balance.abs().max()<.31
    b=z[z.plan==BASEID].set_index('year')
    for k in ['oldY','Yac','Y']:
        z[k+'_loss']=100*(1-z[k]/z.year.map(b[k]))
    z['allY']=z[['oldY_loss','Yac_loss','Y_loss']].max(axis=1)<1e-7
    save(z[['plan','year','oldY','Y','Yac','oldY_loss','Y_loss','Yac_loss','allY','oldB','BA','ET','ETac','CC','CCac']],'portability')
    save(z.groupby('plan').agg(oldMax=('oldY_loss','max'),newMax=('Y_loss','max'),acMax=('Yac_loss','max'),
             n=('allY','sum'),oldAvg=('oldY_loss','mean'),newAvg=('Y_loss','mean'),acAvg=('Yac_loss','mean')).reset_index(),'portability_summary')
if __name__=='__main__':
    sensitive();details();theoretical();crosscheck()
