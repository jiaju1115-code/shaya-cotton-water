"""Initial tags, replay under new weather, and separate parameter perturbations."""
from .common import (np,pd,BASE,YEAR,DATA,CFG,EPS,DAY,LIMITS,METRICS,check,save,read)
from .balance import reattribute
from .simulate import simulate
from .adapter import model
from .analysis import compare
from .design import recommend

def initial_source(s,picks):
    # In a perfectly mixed profile each initial source is subject to the same removal operator.
    # Thus re-labelling the passive initial ET tag is exact for every daily sequence.
    results=[]
    selection=[]
    g0=CFG["initial_green"]
    for g in CFG["initial_green_tests"]:
        x=s.copy()
        xb,xg=reattribute(s.cwu_blue_m3_ha,s.cwu_green_m3_ha,
                          10*s.et_initial_mm,g0,g)
        check((xb>=0)&(xg>=0)&(abs(xb+xg-10*s.et_mm)<EPS),"初始来源转换错误")
        x["cwu_blue_m3_ha"],x["cwu_green_m3_ha"]=xb,xg
        x["wf_blue_m3_t"],x["wf_green_m3_t"]=xb/x.yield_seed_t_ha,xg/x.yield_seed_t_ha
        x["initial_green_fraction"]=g
        z=compare(x)
        cols=["year","scenario","initial_green_fraction","irrigation_mm","et_mm","et_initial_mm",*METRICS,
              "delta_B_m3_ha","blue_saving_pct","yield_change_pct","wf_change_pct","status"]
        results.append(z[cols])
        for yr,frame in z.groupby("year"):
            for lim in LIMITS:
                candidate=recommend(frame,lim)
                selection.append(candidate[cols+["loss_limit_pct","yield_floor_t_ha"]])
    res=pd.concat(results)
    opt=pd.DataFrame(selection).reset_index(drop=True)
    control=picks[["year","loss_limit_pct","scenario"]].rename(columns={"scenario":"main_scenario"})
    opt=opt.merge(control,on=["year","loss_limit_pct"],validate="m:1")
    opt["changed"]=opt.scenario!=opt.main_scenario
    save(res,"sensitivity_results.csv")
    save(opt,"initial_source_solutions.csv")
    # For the original model seasonal capillary rise is zero, so any groundwater ET is pre-season.
    gw=[]
    for c in (0.,.5,1.):
        u=res[res.scenario.isin([BASE,*picks.loc[picks.year==YEAR,"scenario"]])].copy()
        u["ground_fraction_of_initial_blue"]=c
        u["cwu_ground_m3_ha"]=10*u.et_initial_mm*(1-u.initial_green_fraction)*c
        u["cwu_irrig_m3_ha"]=u.cwu_blue_m3_ha-u.cwu_ground_m3_ha
        check(u.cwu_irrig_m3_ha>=0,"蓝水分项为负")
        gw.append(u)
    save(pd.concat(gw),"initial_groundwater_split.csv")
    print("初始水源切换最优方案",opt.groupby("initial_green_fraction").changed.sum().to_dict())
    print(opt[opt.year==YEAR].pivot(index="initial_green_fraction",columns="loss_limit_pct",values="scenario"))
    print(res[(res.year==YEAR)&(res.scenario==BASE)][["initial_green_fraction",*METRICS]].round(3).to_string(index=False))

def parameters(picks):
    ref=picks[picks.year==YEAR][["scenario","loss_limit_pct"]]
    calendars=pd.read_csv(DATA/"calendars.csv",float_precision="round_trip")
    schedules={}
    for sid in [BASE,*ref.scenario]:
        sub=calendars[calendars.scenario==sid].sort_values("doy")
        check(np.array_equal(sub.doy,DAY),"日程不齐")
        irr=np.zeros(367)
        irr[DAY]=sub.irrigation_mm
        schedules[sid]=irr
    rows=[]
    for param,values in CFG["parameter_tests"].items():
        for v in values:
            for yr in model().YEARS:
                s,_=simulate(yr,schedules,param,v)
                check(s.status.eq("valid"),"参数检验未通过守恒")
                rows.append(compare(s).assign(parameter=param,value=v))
    result=pd.concat(rows,ignore_index=True)
    save(result,"parameter_runs.csv")
    transfer=result.merge(ref,on="scenario")
    transfer["pass_yield_blue"]=(transfer.yield_seed_t_ha>=transfer.base_yield_seed_t_ha*(1-transfer.loss_limit_pct/100))&(transfer.delta_B_m3_ha>EPS)
    agg=transfer.groupby(["parameter","value","loss_limit_pct","scenario"],as_index=False).agg(
          n_pass=("pass_yield_blue","sum"),n=("year","size"),worst_yield_pct=("yield_change_pct","min"),
          mean_yield_pct=("yield_change_pct","mean"),min_blue_pct=("blue_saving_pct","min"),
          max_blue_pct=("blue_saving_pct","max"),min_wf_pct=("wf_change_pct","min"),max_wf_pct=("wf_change_pct","max"))
    save(agg,"parameter_summary.csv")
    print("参数重跑",len(result),"最大日残差",result.max_abs_residual_mm.max())
    print(agg.round(3).to_string(index=False))

def run():
    p=read("yield_constraint_solutions")
    initial_source(read("season_summary"),p)
    parameters(p)

if __name__=="__main__":
    run()
