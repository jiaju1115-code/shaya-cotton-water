"""Causal controls. No day-t measurements until AFTER that day's command."""
from core import *
# Forecast: mean of previous three actual ET0 readings persists 5 days. A dry forecast for rain.
# Day 100 has data from days 97-99. Nothing is estimated from holdout outcomes.
we=np.array([m.d.loc[m.d.Year==year,'ET0'].values[:270] for year in YRS])
def observations(rain=RAW,et0=we):
    rain3=np.stack([rain[:,t-4:t-1].sum(1) for t in DAY],axis=1)
    pred=np.stack([et0[:,t-4:t-1].mean(1) for t in DAY],axis=1)
    return rain3,pred
OBS=observations()
def controller(theta,y,family,*,obs=OBS,e=1.,cap=CAP):
    # cols 0:4 trigger as fraction of TAW; 4:8 proportional refill target gap; 8 rain gain;
    # 9 minimum gap. MPC enumerates 3 constant controls over the horizon and applies only the first.
    trig=theta[:,:4];depth=theta[:,4:8];weight=theta[:,8]
    gap=theta[:,9];last=np.full(len(y),-500);rain,hind=obs
    def rule(t,d,h,taw):
        j=ST[t]
        deficit=d/taw
        if family=='mpc':
            horizon=min(CFG['forecast_horizon'],T-t)
            action=np.array([0,.5,1.])[:,None]*cap
            state=d[None,:];evap=h[None,:];et=hind[y,t][None,:]
            cost=weight[None,:]*horizon*action/cap
            for k in range(t,t+horizon):
                z=170*Z[k]
                state=np.maximum(0.,state-action)
                evap=np.maximum(0.,evap-action)
                tr=1.1*cc[k]*et*np.minimum(1.,(1-state/z)/.65)
                es=np.minimum(e*.3*1.1*(1-cc[k])*et*np.minimum(1.,(26-evap)/17),.5*(z-state))
                evap=np.minimum(26.,evap+es)
                state=state+tr+es
                # Penalize depletion above a phase-dependent target in units of one day's capacity.
                cost=cost+np.maximum(0.,(state-trig[:,ST[k]]*z)/cap)**2
            return action.ravel()[cost.argmin(0)]
        threshold=trig[:,j]*taw
        # Recent rain temporarily raises trigger; it is never added to the water balance a second time.
        if family=='recent':threshold=threshold+weight*rain[y,t]
        on=(d>=threshold)&(t-last>=gap)
        dose=np.minimum(cap,np.maximum(0,d-np.maximum(0,trig[:,j]-depth[:,j])*taw))
        z=np.where(on,dose,0.)
        last[z>1e-8]=t
        return z
    return rule
def execute(theta,y,family,detail=False,obs=OBS,e=1.,override=None):
    fn=controller(theta,y,family,obs=obs,e=e)
    return run(BASE,y,causal_rain=True,controller=fn,detail=detail,e=e,override=override)
def forecast_check():
    rec=[]
    h=CFG['forecast_horizon']
    for y in IDX:
        for k in range(h):
            pred=OBS[1][y,:T-k];truth=ET0[y,k:]
            rec.append([YRS[y],k+1,len(pred),abs(pred-truth).mean(),(pred-truth).mean(),np.sqrt(np.mean((pred-truth)**2)),P[y,k:].mean(),(P[y,k:]>0).mean()])
    save(pd.DataFrame(rec,columns='year lead samples ET0_MAE ET0_bias ET0_RMSE dry_rain_MAE wet_day_fraction'.split()),'forecast_errors.csv')
def prefix_test():
    pars=np.tile([.57,.55,.61,.5,.05,.05,.05,.05,.55,1.],(25,1))
    for kind in ['uniform','stage','recent','mpc']:
        _,a=execute(pars,IDX,kind,True)
        for cut in [0,26,66,118,162]:
            start=99+cut
            bad=RAW.copy();bad[:,start:]=0
            badet=we.copy();badet[:,start:]*=1.5
            wx=[causal(bad),TT.copy(),EE.copy(),U.copy()]
            wx[1][:,cut:]*=1.5;wx[2][:,cut:]*=1.5;wx[3][:,cut:]/=1.5
            _,b=execute(pars,IDX,kind,True,observations(bad,badet),override=wx)
            np.testing.assert_array_equal(a[:,:cut+1,0],b[:,:cut+1,0])
    print('20 prefix experiments x 25 years passed.')
if __name__=='__main__':prefix_test();forecast_check()
