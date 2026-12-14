"""Additional robustness, costs, salt and independent comparisons for true pulses."""
from paired import *
from uncertainty import scenarios
from water_salt import saltrun
PULSE='pulse';BEST='both-12082';TRIAL='film-17465';COMBO='both-19101';SIMPLE='plain-16786'
def analysis():
    ac=read('ac_paired')
    names=ac[~ac.plan.str.endswith('+M')].plan.unique().tolist()
    sm=read('pair_results').set_index('plan')
    flags=np.repeat([TECH[sm.loc[k,'tech']] for k in names],25,axis=0)
    x=np.stack([np.broadcast_to(getx(k),(25,169)) for k in names])
    old0=old.run(regular(),Y)
    values=[]
    for k,xx in zip(names,x):
        f,w=TECH[sm.loc[k,'tech']]
        h=ac[ac.plan==k].copy().sort_values('year')
        h['Yfilm']=ac[ac.plan==k+('+M' if f else '')].sort_values('year').Y.values
        h['Y0']=ac[ac.plan=='pulse'].sort_values('year').Y.values
        h['acLoss']=100*(1-h.Yfilm/h.Y0);h['acNoFilm']=100*(1-h.Y/h.Y0)
        for gain in [0,.5,1]:
            a=old.run(xx,Y,e=1-.70*.08/.75/.30*gain*f)
            h['old'+str(gain)]=100*(1-a[:,3]/old0[:,3])
        values.append(h)
    cc=pd.concat(values);save(cc,'pulse_models')
    print(cc.groupby('plan')[['old0','old0.5','old1','acLoss']].max().round(2).to_string())
    summary=[];daily=[];salt=[];years=[]
    for test,opt in scenarios.items():
        r,q,d=crop(x.reshape(-1,169),np.tile(Y,len(x)),film=flags[:,0],wet=flags[:,1],detail=True,**opt)
        a=join(r,**opt);p=names.index('pulse')
        b={k:v[p:p+1] for k,v in a.items()}
        judge(a,x,b)
        for j,k in enumerate(names):
            ok=a['passNonY'][j]&(a['loss'][j]<=1e-7)
            summary.append(dict(plan=k,test=test,mean=a['save'][j].mean(),low=a['save'][j].min(),dB=a['dB'][j].mean(),
                failStand=sum(a['Y'][j]<=1e-8),worst=np.nanmax(a['loss'][j]),yieldOK=(a['loss'][j]<=1e-7).sum(),
                ok=ok.sum(),positive=(a['dB'][j]>0).sum()))
            for i in Y:years.append([k,test,2000+i,ok[i],a['Y'][j,i],a['loss'][j,i],a['save'][j,i],a['dI'][j,i],a['dB'][j,i],a['minK'][j,i],a['minC'][j,i],a['stock'][j,i]])
            if test=='central' and k in [PULSE,TRIAL,COMBO,BEST]:
                z=pd.DataFrame(d[j*25:j*25+25].reshape(-1,len(DAILY)),columns=DAILY)
                z.insert(0,'date',WEATHER.Date.to_numpy());z.insert(0,'plan',k)
                z['day']=np.tile(np.arange(1,170),25);z['P']=old.P.ravel();z['ET0']=old.ET0.ravel()
                z['greenFraction']=z.rain+z.initial*np.repeat(a['f0'][j],169)
                z['blueET']=(z.E+z['T'])*(1-z.greenFraction)
                daily.append(z)
        if test in ['central','fresh','brackish']:
            ec=settings(opt)['ec']
            lr,mixed,extra,ok=saltrun(x,d[:,:,5].reshape(-1,25,169),a,ec)
            ex=join(r,ec=ec,extra=extra[:,None])
            for s0,method,calc in [(lr,'LR',a),(mixed,'mix',ex)]:
                for j,k in enumerate(names):
                    z=pd.DataFrame({col:v[j] for col,v in s0.items()})
                    z['year']=Y+2000;z['plan']=k;z['ECw']=ec;z['rule']=method;z['extra']=extra[j];z['bracketed']=ok[j]
                    z['dI']=10*(calc['IA'][p]-calc['IA'][j]);z['dB']=10*(calc['BA'][p]-calc['BA'][j])
                    salt.append(z)
    save(pd.DataFrame(summary),'pulse_sensitivity')
    save(pd.DataFrame(years,columns='plan test year ok Y loss save dI dB minK minC stock'.split()),'pulse_perturbed')
    save(pd.concat(salt),'pulse_salt')
    pd.concat(daily).to_csv(TAB/'pulse_daily.csv.gz',index=False,float_format='%.8g',lineterminator='\n',compression={'method':'gzip','mtime':0})
    table=WEATHER[['Year','Date','DOY']].copy()
    for k in names:table[k]=np.tile(getx(k),25)
    save(table,'分次灌水日历_mm')
    s=read('pair_annual')
    s['fee']=s.tech.map(cost)+(s.plan=='roll_both')*180
    s['break_even']=s.delta+s.fee
    s['revenue']=s.Y*6210
    s['water']=s.IA*10*COST['water']
    s['minimum']=np.maximum(0,-s.delta)
    s['noGain']=np.maximum(0,s.fee-s.dI*COST['water'])
    cols='fee revenue water dB dI break_even delta minimum noGain'.split()
    save(s[['plan','year']+cols],'pulse_income_year')
    m=s.groupby('plan')[cols].mean()
    m['expected']=np.maximum(0,-m.delta)
    m['noGain']=np.maximum(0,m.fee-m.dI*COST['water'])
    for k in ['dI','dB']:
        v=m[k].where(m[k]>1e-6)
        m['net_'+k]=-m.delta/v;m['price_'+k]=m.expected/v;m['flat_'+k]=m.noGain/v
    save(m.reset_index(),'pulse_income')
    # Fixed-calendar, full factorial. Use actual flow equations in every cell.
    cells=[]
    for k in [PULSE,TRIAL,COMBO,BEST]:
        for tech,(f,w) in TECH.items():
            a,_=full(getx(k),film=f,wet=w)
            for i in Y:cells.append(dict(calendar=k,tech=tech,year=i+2000,**{col:v[0,i] for col,v in a.items()}))
    save(pd.DataFrame(cells),'pulse_factorial')
if __name__=='__main__':analysis()
