"""Within-year comparisons. A preselected calendar is tested against that same year's baseline."""
from .common import (pd,np,BASE,YEAR,DATA,EPS,CFG,DAY,STAGES,LIMITS,METRICS,Q,check,read,save)
from .design import pareto_mask,recommend

def compare(x,keys=("year",)):
    keys=list(keys)
    fields=["irrigation_mm",*METRICS,"et_mm","drainage_mm","end_storage_mm"]
    b=x.loc[x.scenario==BASE,keys+fields].rename(columns={k:"base_"+k for k in fields})
    out=x.merge(b,on=keys,how="left",validate="m:1")
    check(out.base_yield_seed_t_ha.notna(),"缺少配对基准")
    out["delta_I_mm"]=out.base_irrigation_mm-out.irrigation_mm
    out["delta_I_m3_ha"]=out.delta_I_mm*10
    out["delta_B_m3_ha"]=out.base_cwu_blue_m3_ha-out.cwu_blue_m3_ha
    out["delta_Y_t_ha"]=out.base_yield_seed_t_ha-out.yield_seed_t_ha
    out["irrigation_change_pct"]=-100*out.delta_I_mm/out.base_irrigation_mm
    out["irrigation_saving_pct"]=-out.irrigation_change_pct
    out["yield_change_pct"]=-100*out.delta_Y_t_ha/out.base_yield_seed_t_ha
    out["blue_saving_pct"]=100*out.delta_B_m3_ha/out.base_cwu_blue_m3_ha
    out["wf_change_pct"]=100*(out.wf_consumptive_m3_t/out.base_wf_consumptive_m3_t-1)
    out["storage_gain_mm"]=out.end_storage_mm-out.base_end_storage_mm
    out["et_saved_mm"]=out.base_et_mm-out.et_mm
    check(abs(out.et_saved_mm-(out.delta_I_mm+out.storage_gain_mm+out.drainage_mm-out.base_drainage_mm))<EPS,
          "节水分解不闭合")
    return out

def response(s):
    oat=pd.read_csv(DATA/"single_stage_design.csv")
    detail=oat.merge(s,on="scenario").sort_values(["year","stage_id","factor"])
    detail["q_stage_mm"]=np.choose(detail.stage_id-1,[detail[k] for k in Q])
    group=detail.groupby(["year","stage_id"])
    detail["mp_previous_kg_m3"]=100*group.yield_seed_t_ha.diff()/group.q_stage_mm.diff()
    save(detail,"irrigation_response.csv")
    rows=[]
    for (yr,j),sub in group:
        x=sub.set_index("factor")
        a,b,c=x.loc[0.9],x.loc[1.],x.loc[1.1]
        def mp(lo,hi):
            return 100*(hi.yield_seed_t_ha-lo.yield_seed_t_ha)/(hi.q_stage_mm-lo.q_stage_mm)
        rows.append([yr,j,STAGES[j-1],b.q_stage_mm,mp(a,b),mp(b,c),mp(a,c),a.yield_change_pct,
                     a.blue_saving_pct,a.wf_change_pct])
    save(pd.DataFrame(rows,columns=["year","stage_id","stage","q_base_mm","mp_left_kg_m3","mp_right_kg_m3",
        "mp_center_kg_m3","yield_change_cut10_pct","blue_saving_cut10_pct","wf_change_cut10_pct"]),
        "marginal_product.csv")
    fixed=s[abs(s.irrigation_mm-400)<EPS].copy()
    check(not fixed.scenario.str.endswith(("_N9","_N15")).any(),"名义量混入同总量实验")
    save(fixed,"fixed_total.csv")
    pairs=pd.read_csv(DATA/"interaction_design.csv").merge(s,on="scenario")
    rows=[]
    for yr,sub in pairs.groupby("year"):
        z=sub.set_index(["f2","f3"])
        for a,b in [(a,b) for a in [.9,1.1] for b in [.9,1.1]]:
            diff=lambda v: z.loc[(a,b),v]-z.loc[(a,1.),v]-z.loc[(1.,b),v]+z.loc[(1.,1.),v]
            rows.append([yr,a,b,z.loc[(a,b),"scenario"],diff("yield_seed_t_ha"),
                         diff("cwu_blue_m3_ha"),diff("wf_consumptive_m3_t")])
    save(pd.DataFrame(rows,columns=["year","factor2","factor3","joint_scenario","interaction_yield_t_ha",
         "interaction_blue_m3_ha","interaction_wf_m3_t"]),"stage_interaction.csv")

def calendars(picks):
    cal=pd.read_csv(DATA/"calendars.csv",float_precision="round_trip")
    key=picks[["year","loss_limit_pct","scenario"]]
    base=pd.DataFrame({"year":picks.year.unique(),"scenario":BASE,"loss_limit_pct":-1})
    sch=pd.concat([base,key],ignore_index=True).merge(cal,on="scenario")
    sch["date"]=pd.to_datetime(sch.year.astype(str))+pd.to_timedelta(sch.doy-1,unit="D")
    sch=sch.sort_values(["year","loss_limit_pct","doy"])
    save(sch,"recommended_daily_schedule.csv")
    ref=sch[sch.year==YEAR].pivot(index=["date","stage"],columns="scenario",values="irrigation_mm").reset_index()
    chosen=key.loc[key.year==YEAR,"scenario"].tolist()
    ids=list(dict.fromkeys([BASE,*chosen]))
    block=ref[ids+["stage"]].ne(ref[ids+["stage"]].shift()).any(axis=1).cumsum()
    by=ref.groupby(block)
    compact=by[ids].first()
    compact.insert(0,"days",by.size())
    compact.insert(0,"end",by.date.last())
    compact.insert(0,"start",by.date.first())
    compact.insert(0,"stage",by.stage.first())
    save(compact,"reference_schedule_blocks.csv")

def yearly(s):
    fronts=[]
    picks=[]
    for yr,g in s.groupby("year"):
        front=g[pareto_mask(g)]
        fronts.append(front)
        for limit in LIMITS:
            candidate=recommend(g,limit)
            check(candidate.scenario in front.scenario.values,"被支配推荐")
            picks.append(candidate)
    f=pd.concat(fronts,ignore_index=True)
    p=pd.DataFrame(picks).reset_index(drop=True)
    lead=["year","loss_limit_pct","scenario",*Q,"irrigation_mm","yield_floor_t_ha",*METRICS,
          "irrigation_change_pct","irrigation_saving_pct","yield_change_pct","blue_saving_pct","wf_change_pct"]
    p=p[lead+[k for k in p if k not in lead]]
    save(f,"pareto_solutions.csv")
    save(p,"yield_constraint_solutions.csv")
    extra=["delta_I_mm","delta_I_m3_ha","delta_B_m3_ha","delta_Y_t_ha","storage_gain_mm","et_saved_mm"]
    save(p[lead+extra+[k for k in p if k.startswith("base_")]],"baseline_vs_optimized.csv")
    calendars(p)
    print("年度非支配数量",f.groupby("year").size().agg(["min","max"]).to_dict())
    print(p.loc[p.year.eq(YEAR),lead+extra].round(5).to_string(index=False))
    return p

def transfer(s,picks):
    # Keep the reference-year calendar fixed even when another year has a better alternative.
    ref=picks.loc[picks.year==YEAR,["scenario","loss_limit_pct"]]
    t=ref.merge(s,on="scenario")
    t["passes_yield"]=t.yield_seed_t_ha>=(1-t.loss_limit_pct/100)*t.base_yield_seed_t_ha
    t["saves_blue"]=t.delta_B_m3_ha>EPS
    t["both"]=t.passes_yield&t.saves_blue
    t["lower_wf"]=t.wf_change_pct<0
    save(t,"weather_transfer.csv")
    summary=t.groupby(["loss_limit_pct","scenario"],as_index=False).agg(
        n=("year","size"),yield_pass=("passes_yield","sum"),blue_pass=("saves_blue","sum"),both=("both","sum"),
        lower_wf=("lower_wf","sum"),min_yield_change=("yield_change_pct","min"),
        max_yield_change=("yield_change_pct","max"),min_blue_saving=("blue_saving_pct","min"),
        max_blue_saving=("blue_saving_pct","max"),mean_blue_saving=("blue_saving_pct","mean"),
        mean_yield_change=("yield_change_pct","mean"))
    save(summary,"weather_summary.csv")
    print(summary.round(4).to_string(index=False))
    # A secondary stress test: flag which 2015 options survive every separate yearly check.
    outside=[]
    for lim in LIMITS:
        flags=s.assign(ok=(s.yield_seed_t_ha>=s.base_yield_seed_t_ha*(1-lim/100))&(s.delta_B_m3_ha>EPS))
        scores=flags.groupby("scenario",as_index=False).agg(n_pass=("ok","sum"),
                    worst_yield_change=("yield_change_pct","min"),worst_blue_saving=("blue_saving_pct","min"))
        test=s[s.year==YEAR].merge(scores,on="scenario")
        test["loss_limit_pct"]=lim
        outside.append(test.sort_values(["n_pass","cwu_blue_m3_ha"],ascending=[False,True]))
    save(pd.concat(outside),"calendar_robustness.csv")

def analyze():
    s=read("season_summary")
    check(s.status.eq("valid"),"存在无效情景")
    paired=compare(s)
    response(paired)
    picked=yearly(paired)
    transfer(paired,picked)
    orig=s[s.origin=="A"]
    fields=["irrigation_mm","rain_mm","rain_effective_mm","evap_mm","trans_mm","et_mm","drainage_mm",
            "end_storage_mm",*METRICS,"yield_lint_t_ha",*Q]
    mean=orig.groupby("scenario")[fields].mean().reset_index()
    mean["wf_ratio_means_m3_t"]=10*mean.et_mm/mean.yield_seed_t_ha
    save(mean,"A_multiyear_summary.csv")
    stages=read("stage_summary")
    b=stages[stages.scenario==BASE].groupby(["stage_id","stage"],as_index=False).mean(numeric_only=True)
    save(b.drop(columns="year"),"baseline_stage_means.csv")
    return picked

if __name__=="__main__":
    analyze()
