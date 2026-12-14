"""Mechanism and robustness tables linked to the report; no change to the search set."""
from .common import (pd,np,BASE,YEAR,LIMITS,EPS,OUT,DATA,CFG,read,save,check)
from .analysis import compare

def evidence():
    s=read("season_summary")
    ss=compare(s)
    picks=read("yield_constraint_solutions")
    ref=picks[picks.year==YEAR].sort_values("loss_limit_pct")
    keep=[BASE,*ref.scenario]
    save(ref,"reference_solutions.csv")
    stage=read("stage_summary")
    save(stage[(stage.year==YEAR)&stage.scenario.isin(keep)],"reference_stages.csv")
    m=read("calendar_robustness")
    same=m[~m.scenario.str.endswith(("_N9","_N15")) & (m.n_pass==s.year.nunique())]
    # This applies a separate feasibility check for each year and ranks by 2015 blue ET only.
    robust=same.sort_values("cwu_blue_m3_ha").groupby("loss_limit_pct").head(1).sort_values("loss_limit_pct")
    save(robust,"robust_same_template.csv")
    wanted=list(dict.fromkeys([*keep,*robust.scenario,"I400_N9","B146"]))
    save(ss[ss.scenario.isin(wanted)],"paired_calendars.csv")
    years=read("weather_transfer")
    fields=["date","year","scenario","stage_id","et0_mm","evap_mm","trans_mm","ks",
            "rain_mm","irrigation_mm","storage_mm","surface_depletion_mm","drainage_mm"]
    slices=[]
    with pd.read_csv(OUT/"daily_tracking.csv",chunksize=50000,usecols=fields) as stream:
        for part in stream:
            slices.append(part[part.scenario.isin(wanted)])
    raw=pd.concat(slices,ignore_index=True)
    raw["normalized_Tr"]=raw.trans_mm/raw.et0_mm.clip(lower=.1)
    raw["evap_limited_days"]=(raw.surface_depletion_mm>model_rew()).astype(int)
    z=raw.groupby(["year","scenario","stage_id"],as_index=False).agg(
        transpiration_mm=("trans_mm","sum"),evaporation_mm=("evap_mm","sum"),
        et0_mm=("et0_mm","sum"),sum_Tr_ET0=("normalized_Tr","sum"),mean_ks=("ks","mean"),
        end_De_over_REW_days=("evap_limited_days","sum"),rain_mm=("rain_mm","sum"),
        drainage_mm=("drainage_mm","sum"),end_storage_mm=("storage_mm","last"))
    paired=z.merge(z[z.scenario==BASE].drop(columns="scenario"),on=["year","stage_id"],suffixes=["","_base"])
    for col in ["transpiration_mm","evaporation_mm","sum_Tr_ET0","mean_ks","end_storage_mm"]:
        paired["change_"+col]=paired[col]-paired[col+"_base"]
    save(paired,"mechanism.csv")
    change=paired[(paired.year==YEAR)&(paired.scenario==ref.scenario.iloc[0])]
    print("0% 方案减基准",change[["stage_id","change_evaporation_mm","change_transpiration_mm",
                        "change_sum_Tr_ET0","change_mean_ks"]].round(5).to_string(index=False))
    check(abs(change.change_sum_Tr_ET0.sum()*.4*21.5*.01+ref.delta_Y_t_ha.iloc[0])<EPS,"季产量差异分解")
    yearly=years.groupby("loss_limit_pct").agg(all_pass=("both","sum"),lower_wf=("lower_wf","sum"))
    print(yearly.to_string())
    print("同模板跨年各年均通过的2015备选")
    print(robust[["loss_limit_pct","scenario","irrigation_mm","worst_yield_change","worst_blue_saving"]].to_string(index=False))
    print("25年基准平均初始水ET",ss.loc[ss.scenario==BASE,"et_initial_mm"].mean())

def model_rew():
    return pd.read_csv(DATA/"model_parameters.csv").REW.item()

if __name__=="__main__":
    evidence()
