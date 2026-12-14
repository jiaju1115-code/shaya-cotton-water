"""Evaluate an entire set of actual irrigation calendars under one year's forcing."""
from .common import (np,pd,DAY,ST,STAGES,SLICES,EPS,Q,CFG,check,save,DATA,A)
from .adapter import model,weather,originals,q_of,standardize,compare_native
from .balance import trace,residual,footprint

def simulate(year,schedules,param=None,value=None,include_daily=False):
    m=model(param,value)
    n=len(schedules)
    ids=list(schedules)
    runs=[m.simulate(weather(year),irr) for irr in schedules.values()]
    totals=pd.DataFrame([r[0] for r in runs])
    etc,tr,es,ks,cc,dr,pe,dp,zr,taw,de,bio=np.asarray([r[1] for r in runs],float).transpose(2,0,1)
    irr=np.stack(list(schedules.values()))[:,DAY]
    check((irr>=0)&np.isfinite(irr),"负值或无效施水量")
    w=m.d.loc[m.d.Year.eq(year)&m.d.DOY.between(DAY[0],DAY[-1])]
    check(np.array_equal(w.DOY,DAY),"时段不连续")
    rain=np.broadcast_to(w.PRECTOTCORR.values,irr.shape)
    check(pe<=rain+EPS,"有效雨超过降雨")
    dates=w.Date.dt.strftime("%Y-%m-%d").values
    # A applies all irrigation, without a separate loss or capillary module.
    infil=irr.copy()
    cr=np.zeros_like(irr)
    # Fixed 1 m. The part below Zr stays at FC until incorporated; De is a coefficient state.
    initial=1000*m.ZNORM*m.FC
    stock=initial-dr
    prev=np.column_stack((np.full(n,initial),stock[:,:-1]))
    r=residual(prev,stock,pe,infil,cr,es,tr,dp)
    stores,out,tag=trace(initial,CFG["initial_green"],CFG["groundwater_fraction_of_initial_blue"],
                         pe,infil,cr,es,tr,dp)
    et_src=out[:,:,:2,:].sum(axis=2)
    green=et_src[:,:,0]
    blue=et_src[:,:,1]+et_src[:,:,2]
    gap=stores.sum(axis=-1)-stock
    gap_et=green+blue-etc
    bad=(np.abs(r)>EPS)|(np.abs(gap)>EPS)|(np.abs(gap_et)>EPS)
    check(np.isfinite(r)&np.isfinite(gap)&np.isfinite(gap_et),"非有限残差")
    check((dr>=0)&(dr<=taw)&(ks>=0)&(ks<=1)&(cc>=0)&(cc<=m.CCX),"作物状态越界")
    y=totals.Yseed.values
    check(np.abs(y-m.HI*bio[:,-1])<EPS,"产量口径错误")
    key=dict(year=np.repeat(year,n),scenario=ids)
    d=dict(rain_mm=rain,rain_effective_mm=pe,rain_excluded_mm=rain-pe,irrigation_mm=irr,
           infiltration_mm=infil,capillary_mm=cr,evap_mm=es,trans_mm=tr,et_mm=etc,
           drainage_mm=dp,et_green_mm=green,et_blue_mm=blue,et_irrig_mm=et_src[:,:,1],
           et_ground_mm=et_src[:,:,2],et_initial_mm=tag)
    def aggregate(indices):
        sums={k:a[:,indices].sum(axis=1) for k,a in d.items()}
        for j,src in enumerate(("green","irrig","ground")):
            sums["drainage_"+src+"_mm"]=out[:,indices,2,j].sum(axis=1)
        sums.update(footprint(sums["et_blue_mm"],sums["et_green_mm"],y))
        return pd.DataFrame({**key,**sums,"runoff_mm":np.nan,"wf_grey_m3_t":np.nan,
            "cwu_irrig_m3_ha":10*sums["et_irrig_mm"],"cwu_ground_m3_ha":10*sums["et_ground_mm"],
            "yield_seed_t_ha":y,"start_storage_mm":prev[:,indices[0]],"end_storage_mm":stock[:,indices[-1]],
            "mean_ks":ks[:,indices].mean(axis=1),"stress_days":(ks[:,indices]<1).sum(axis=1)})
    season=aggregate(np.arange(len(DAY)))
    for k,ix in zip(Q,SLICES):
        season[k]=irr[:,ix].sum(axis=1)
    season=season.assign(yield_lint_t_ha=totals.Ylint,biomass_t_ha=totals.Bio,
        et0_mm=w.ET0.sum(),max_abs_residual_mm=abs(r).max(axis=1),
        mean_abs_residual_mm=abs(r).mean(axis=1),sum_residual_mm=r.sum(axis=1),
        max_abs_storage_gap_mm=abs(gap).max(axis=1),max_abs_et_gap_mm=abs(gap_et).max(axis=1),
        min_pool_mm=stores.min(axis=(1,2)),min_avail_root_mm=(taw-dr).min(axis=1),
        anomaly_count=bad.sum(axis=1),anomaly_dates=["|".join(dates[b]) for b in bad],
        status=np.where(bad.any(axis=1),"failed_balance","valid"))
    if not include_daily:
        return season,totals
    stages=[]
    for j,ix in enumerate(SLICES):
        g=aggregate(ix)
        g["stage_id"],g["stage"],g["start"],g["end"],g["days"]=j+1,STAGES[j],dates[ix[0]],dates[ix[-1]],len(ix)
        g["et_share_pct"]=g.et_mm/season.et_mm*100
        g["wf_share_pct"]=g.wf_consumptive_m3_t/season.wf_consumptive_m3_t*100
        stages.append(g)
    stages=pd.concat(stages,ignore_index=True).sort_values(["scenario","stage_id"])
    idx=dict(year=year,scenario=np.repeat(ids,len(DAY)),date=np.tile(dates,n))
    def daily_frame(fields):
        return pd.DataFrame({**idx,**{k:v.reshape(-1) for k,v in fields.items()}})
    balance=daily_frame(dict(storage_start_mm=prev,storage_end_mm=stock,net_in_mm=pe+infil+cr,
        out_mm=es+tr+dp,residual_mm=r,pool_gap_mm=gap,et_gap_mm=gap_et,anomaly=bad))
    for j,src in enumerate(("green","irrig","ground")):
        d["storage_"+src+"_mm"]=stores[:,:,j]
        for k,flow in enumerate(("evap","trans","drainage")):
            d[flow+"_"+src+"_mm"]=out[:,:,k,j]
    daily=daily_frame(dict(doy=np.tile(DAY,n),stage_id=np.tile(ST+1,n),stage=np.tile(np.array(STAGES)[ST],n),
        et0_mm=np.tile(w.ET0.values,n),**d,storage_mm=stock,root_depletion_mm=dr,surface_depletion_mm=de,
        root_depth_m=zr,root_available_capacity_mm=taw,ks=ks,cc=cc,biomass_t_ha=bio))
    daily["runoff_mm"]=np.nan
    return season,totals,stages,daily,balance

def verify_originals():
    orig=pd.read_csv(A/"results/scenario_by_year.csv")
    rows=[]
    for yr in model().YEARS:
        s,t=simulate(yr,originals())
        check(s.status.eq("valid"),"原始情景未通过守恒")
        target=orig.loc[orig.yr.eq(yr)].set_index("scen").loc[s.scenario]
        diffs=(t-target[t.columns].reset_index(drop=True)).abs()
        check(diffs.to_numpy()<=1e-9,"与原始模型的情景年不一致")
        rows.append(pd.concat([s[["year","scenario","max_abs_residual_mm","sum_residual_mm"]],
                              diffs.add_prefix("abs_error_")],axis=1))
    result=pd.concat(rows)
    save(result,DATA/"A_adapter_errors.csv")
    print("适配器逐年核对",len(result),"个情景年","最大绝对差",result.filter(like="abs_error").max().max(),
          "最大日残差",result.max_abs_residual_mm.max())

if __name__=="__main__":
    standardize()
    compare_native()
    verify_originals()
    season,_=simulate(2015,originals())
    print(season.loc[season.scenario.eq("I400_N12")].T.to_string())
