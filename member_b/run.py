"""Full data generation. Run from the project root with python -B -m member_b.run."""
from time import perf_counter
import json
import platform
import sys
from .common import (BASE, YEAR, CFG, CONFIG, Q, DAY, ST, STAGES, DATA, OUT, ROOT,
                     check, save, sha, np, pd)
from .audit import audit
from .adapter import model,standardize,compare_native
from .simulate import simulate,verify_originals
from .design import Design

def generate():
    tic=perf_counter()
    OUT.mkdir(parents=True,exist_ok=True)
    audit("--rerun-a" in sys.argv)
    standardize()
    compare_native()
    verify_originals()
    design=Design()
    design.coarse()
    design.refine()
    meta,oat,interaction,log=design.tables()
    save(meta,DATA/"schedule_catalog.csv")
    save(oat,DATA/"single_stage_design.csv")
    save(interaction,DATA/"interaction_design.csv")
    save(log,DATA/"refinement.csv")
    schedule=pd.DataFrame([dict(scenario=key,doy=int(t),dap=int(t-DAY[0]),stage_id=j+1,
                        stage=STAGES[j],irrigation_mm=irr[t])
                        for key,irr in design.schedules.items() for j,t in zip(ST,DAY)])
    save(schedule,DATA/"calendars.csv")
    print("独立日程",len(meta),"按设计",meta.groupby("experiment").size().to_dict(),flush=True)
    seasons,stages=[],[]
    # Separate the high-volume ledgers from outputs used for selection.
    with (OUT/"daily_tracking.csv").open("w",encoding="utf-8-sig",newline="") as df, \
         (OUT/"mass_balance.csv").open("w",encoding="utf-8-sig",newline="") as mf:
        for yr in model().YEARS:
            s,_,g,d,b=simulate(yr,design.schedules,include_daily=True)
            first=not seasons
            d.round(12).to_csv(df,index=False,header=first,na_rep="NA",lineterminator="\n")
            b.to_csv(mf,index=False,header=first,lineterminator="\n")
            seasons.append(s)
            stages.append(g)
            print(yr,"有效",s.status.eq("valid").sum(),"最大日残差 %.2e"%s.max_abs_residual_mm.max(),
                  "用时 %.1fs"%(perf_counter()-tic),flush=True)
    s=pd.concat(seasons,ignore_index=True).merge(meta[["scenario","origin","experiment"]],on="scenario",validate="m:1")
    g=pd.concat(stages,ignore_index=True)
    save(s,"season_summary.csv")
    save(g,"stage_summary.csv")
    save(s[["year","scenario","status","anomaly_count","anomaly_dates","max_abs_residual_mm"]].merge(
         meta,on="scenario",validate="m:1"),"scenario_design.csv")
    save(s[s.anomaly_count>0],"anomalies.csv")
    check(s.status.eq("valid"),"存在异常，请查看异常清单和逐日表")
    check(not s.duplicated(["year","scenario"]).any(),"重复情景年")
    info={"python":platform.python_version(),"numpy":np.__version__,"pandas":pd.__version__,
          "config_sha256":sha(CONFIG),"n_schedules":len(meta),"n_years":len(model().YEARS),
          "n_B_schedules":int(meta.origin.eq("B").sum()),"n_B_runs":int(s.origin.eq("B").sum()),
          "n_valid_B_runs":int((s.origin.eq("B")&s.status.eq("valid")).sum()),"n_days":len(s)*len(DAY),
          "max_abs_residual_mm":s.max_abs_residual_mm.max(),"mae_mm":s.mean_abs_residual_mm.mean(),
          "total_signed_residual_mm":s.sum_residual_mm.sum(),"max_abs_season_sum_mm":s.sum_residual_mm.abs().max(),
          "max_abs_storage_gap_mm":s.max_abs_storage_gap_mm.max(),"max_abs_et_gap_mm":s.max_abs_et_gap_mm.max(),
          "min_pool_mm":s.min_pool_mm.min(),"min_avail_root_mm":s.min_avail_root_mm.min(),
          "n_anomaly_days":int(s.anomaly_count.sum())}
    print(info)
    (OUT/"quality.json").write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding="utf8")

if __name__=="__main__":
    generate()
