"""Stress test. No yield credit for better leaching. 1 ha, mm, kg, dS/m."""
from uncertainty import *
ECFACTOR=6.4   # 1 mm/ha x 10 m3/mm x 0.64 kg/m3 per dS/m
SAT=460.        # reference porosity of AquaCrop Loam, for screening only
THRESH=7.7
def saltrun(irrig,dp,a,ec):
    # Conservative dissolved salts. Fully mixed water at and above field capacity, no uptake.
    # Define the affine end-of-season map. Peak resident mass occurs after adding irrigation
    # and removing that day's drainage. ET changes the solution concentration, not mass.
    alpha=np.ones(irrig.shape[:2])
    beta=np.zeros_like(alpha)
    ax=[];bx=[]
    for j in range(169):
        remain=300/(300+dp[:,:,j])
        alpha=alpha*remain
        beta=(beta+ECFACTOR*ec*irrig[:,:,j])*remain
        ax.append(alpha);bx.append(beta)
    ax=np.array(ax);bx=np.array(bx)
    spill=a['DA']-a['DP']-a['leach']
    stay=300/(300+spill)
    def solve(extra,detail=False):
        leach=a['leach']+extra[:,None]
        buy=a['refill']+leach
        decay=300/(300+leach)
        k=alpha*stay*decay
        h=(beta*stay+buy*ECFACTOR*ec)*decay
        off=0.
        for i in Y:off=k[:,i]*off+h[:,i]
        m=off/(1-k.prod(1))
        initial=[]
        for i in Y:
            initial.append(m);m=k[:,i]*m+h[:,i]
        start=np.stack(initial,axis=1)
        levels=ax*start+bx
        peak=np.maximum(start,levels.max(0))/(ECFACTOR*SAT)
        if not detail:return peak.max(1)
        end=levels[-1]
        final=(end*stay+buy*ECFACTOR*ec)*decay
        inputs=(a['I']+buy)*ECFACTOR*ec
        sumout=(np.concatenate([start[None],levels[:-1]])+irrig.transpose(2,0,1)*ECFACTOR*ec)*dp.transpose(2,0,1)/(300+dp.transpose(2,0,1))
        exported=sumout.sum(0)+end*(1-stay)+(end*stay+buy*ECFACTOR*ec)*(1-decay)
        err=start+inputs-exported-final
        assert abs(err).max()<1e-7 and abs(final-np.roll(start,-1,axis=1)).max()<1e-7
        return dict(kg0=start,kg1=end,kg_in=inputs,kg_out=exported,kg_next=final,err=err,
                    ECpeak_proxy=peak,ECsw_end=end/(ECFACTOR*a['S']),
                    annualI=a['I']+buy,leach=leach,winterI=buy)
    low=np.zeros(len(irrig));high=low+500
    allowed=solve(high)<=THRESH
    for _ in range(32):
        mid=(low+high)/2
        ok=solve(mid)<=THRESH
        high=np.where(ok,mid,high);low=np.where(ok,low,mid)
    return solve(np.zeros_like(high),True),solve(high,True),high,allowed
def process():
    plans=[BASEID,MGT,BLUE,PICK,ALT,'roll_both','plain_23243','PI_both_0']
    sm=read('summary').set_index('plan')
    flags=np.repeat([TECH[sm.loc[k,'tech']] for k in plans],25,axis=0)
    x=np.stack([fetch(k) for k in plans])
    y=np.tile(Y,len(plans))
    r,q,days=crop(x.reshape(-1,169),y,film=flags[:,0],wet=flags[:,1],detail=True)
    acc=[]
    for ec in [.5,1.5,3.]:
        a=join(r,ec=ec)
        short,total,add,ok=saltrun(x,days[:,:,5].reshape(-1,25,169),a,ec)
        extended=join(r,ec=ec,extra=add[:,None])
        for key,tab,stats0 in [('LR',short,a),('mixed',total,extended)]:
            for j,k in enumerate(plans):
                assert abs(tab['annualI'][j]-stats0['IA'][j]).max()<1e-7
                df=pd.DataFrame({label:v[j] for label,v in tab.items()})
                df['year']=Y+2000;df['plan']=k;df['ECw']=ec;df['rule']=key
                df['dI']=10*(tab['annualI'][0]-tab['annualI'][j]);df['BA']=stats0['BA'][j]
                df['dB']=10*(stats0['BA'][0]-stats0['BA'][j])
                df['extraNeed']=add[j];df['bracketed']=ok[j]
                acc.append(df)
    h=pd.concat(acc);save(h,'salt_year')
    m=h.groupby(['plan','rule','ECw']).agg(extra=('extraNeed','mean'),annualI=('annualI','mean'),winterI=('winterI','mean'),
             dI=('dI','mean'),dB=('dB','mean'),maxEC=('ECpeak_proxy','max'),salt_in=('kg_in','mean'),salt_out=('kg_out','mean'),
             safe=('bracketed','min')).reset_index()
    save(m,'salt')
    # Gross-rain capture is a limiting counterfactual. No water is imported.
    # Re-run dynamic controllers with the changed past history when appropriate.
    out=[]
    for label,pe in [('causal',old.PC),('all',old.P)]:
        for k in [BASEID,MGT,ALT,PICK,BLUE,'roll_both','stage_plain','rain_plain']:
            x=fetch(k);f,w=TECH[sm.loc[k,'tech']]
            par=controls().get(k)
            ctrl=None if not par else Control(np.array([par['pars']]),par['kind'])
            a,_=full(x,film=f,wet=w,policy=ctrl,met=(pe.T,old.ET0.T,COLD.T,HOT.T))
            for j in Y:
                out.append(dict(plan=k,year=2000+j,rain=label,**{s:a[s][0,j] for s in ['I','IA','BA','GA','Pe','Y','rainET','E','T','S','DA']}))
    save(pd.DataFrame(out),'rain')
if __name__=='__main__':process()
