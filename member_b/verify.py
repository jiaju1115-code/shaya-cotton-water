"""Independent readback from disk, all cases; compare manifests across full runs."""
import sys
import json
import hashlib
from PIL import Image
from .common import (np,pd,BASE,DATA,ROOT,OUT,FIG,CFG,ST,DAY,EPS,Q,LIMITS,read,check)
from .audit import audit

def near(x,y,label="数值复核",tol=EPS):
    delta=np.max(np.abs(np.asarray(x,dtype=float)-np.asarray(y,dtype=float)))
    check(delta<=tol,f"{label}最大差异 {delta}")
    return float(delta)

def verify_daily(s):
    n=s.scenario.nunique()
    nd=n*len(DAY)
    peaks={}
    def gap(x,y,label):
        peaks[label]=max(peaks.get(label,0.),near(x,y,label))
    def arr(a):
        return a.to_numpy().reshape(n,-1)
    count=0
    wx=pd.read_csv(DATA/"weather_daily.csv")
    cal=pd.read_csv(DATA/"calendars.csv")
    rates=cal.pivot(index="scenario",columns="doy",values="irrigation_mm")
    with pd.read_csv(OUT/"daily_tracking.csv",chunksize=nd) as dr, pd.read_csv(OUT/"mass_balance.csv",chunksize=nd) as mr:
        for (yr,z),d,m in zip(s.groupby("year"),dr,mr,strict=True):
            check(len(d)==len(m)==nd and (d.year==yr).all() and (m.year==yr).all(),"跨年行序")
            check(d[["scenario","date"]].equals(m[["scenario","date"]]),"守恒表行序")
            names=z.scenario.tolist()
            check(np.array_equal(d.scenario,np.repeat(names,len(DAY))),"方案错位")
            w=wx[(wx.year==yr)&wx.doy.between(DAY[0],DAY[-1])]
            check(np.array_equal(d.date,np.tile(w.date,n)),"日期错位")
            check(np.array_equal(d.stage_id,np.tile(ST+1,n)),"生育阶段错位")
            check(d.runoff_mm.isna(),"不得代填径流")
            check(not m.anomaly.any(),"异常日")
            gap(arr(d.irrigation_mm),rates.loc[names].values,"daily_schedule")
            gap(arr(d.rain_mm),w.rain_mm.values,"gross_rain")
            gap(d.rain_mm,d.rain_effective_mm+d.rain_excluded_mm,"rain_partition")
            gap(d.storage_mm,300-d.root_depletion_mm,"fixed_profile")
            start=np.column_stack((np.full(n,300.),arr(d.storage_mm)[:,:-1]))
            gap(start,arr(m.storage_start_mm),"continuity")
            gap(d.storage_mm,m.storage_end_mm,"end_storage")
            gap(m.storage_end_mm-m.storage_start_mm,m.net_in_mm-m.out_mm+m.residual_mm,"stored_residual")
            gap(m.residual_mm,0,"day_closure")
            gap(arr(d.storage_mm)-start,arr(d.rain_effective_mm+d.infiltration_mm+d.capillary_mm
                  -d.evap_mm-d.trans_mm-d.drainage_mm),"independent_closure")
            gap(d.et_green_mm+d.et_blue_mm,d.et_mm,"et_colors")
            gap(d.evap_mm+d.trans_mm,d.et_mm,"et_components")
            gap(d.storage_green_mm+d.storage_irrig_mm+d.storage_ground_mm,d.storage_mm,"pools")
            g,c=CFG["initial_green"],CFG["groundwater_fraction_of_initial_blue"]
            for src,frac,inlet in zip(["green","irrig","ground"],[g,(1-g)*(1-c),(1-g)*c],
                                     [d.rain_effective_mm,d.infiltration_mm,d.capillary_mm]):
                st=arr(d[f"storage_{src}_mm"])
                old=np.column_stack((np.full(n,300*frac),st[:,:-1]))
                check(st>=0,"负储量")
                e,t,dp=[arr(d[f"{f}_{src}_mm"]) for f in ["evap","trans","drainage"]]
                gap(st-old,arr(inlet)-e-t-dp,src+"_budget")
                ratio=(old+arr(inlet))/(start+arr(m.net_in_mm))
                for tagged,flow in zip([e,t,dp],[d.evap_mm,d.trans_mm,d.drainage_mm]):
                    gap(tagged,ratio*arr(flow),src+"_outflow")
            for col in ["irrigation_mm","evap_mm","trans_mm","rain_mm","drainage_mm","et_mm",
                        "et_blue_mm","et_green_mm","et_initial_mm"]:
                gap(arr(d[col]).sum(axis=1),z[col],"season_sum_"+col)
            # Independently derive yield from Tr/ET0 and locked R04 parameters.
            prod=.4*.01*21.5*(arr(d.trans_mm)/np.maximum(arr(d.et0_mm),.1)).sum(axis=1)
            gap(prod,z.yield_seed_t_ha,"recomputed_yield")
            count+=len(d)
    check(count==len(s)*len(DAY),"日表行数异常")
    return count,peaks

def verify_aggregates(s):
    key=["year","scenario"]
    design=read("scenario_design")
    check((s.status=="valid").all() and not s.duplicated(key).any(),"非法或重复输出")
    check(len(s)==len(design)==25*s.scenario.nunique(),"情景数")
    check(len(design.merge(s,on=key,validate="1:1"))==len(s),"组合不一致")
    near(s.irrigation_mm,s[Q].sum(axis=1))
    near(s.wf_consumptive_m3_t,10*s.et_mm/s.yield_seed_t_ha)
    near(s.wf_blue_m3_t,10*s.et_blue_mm/s.yield_seed_t_ha)
    near(s.wf_green_m3_t,10*s.et_green_mm/s.yield_seed_t_ha)
    near(s.yield_lint_t_ha,s.yield_seed_t_ha*.4)
    check(s.wf_grey_m3_t.isna()&s.runoff_mm.isna(),"缺测字段")
    st=read("stage_summary")
    group=st.groupby(key)
    check(group.size().eq(4)&group.stage_id.nunique().eq(4),"统计阶段数")
    check(len(group)==len(s),"阶段汇总覆盖")
    near(group.et_share_pct.sum(),100)
    near(group.days.sum(),169)
    near(group.yield_seed_t_ha.std(),0)
    near(st.wf_consumptive_m3_t,10*st.et_mm/st.yield_seed_t_ha)
    for k in ["rain_mm","irrigation_mm","evap_mm","trans_mm","et_mm","cwu_green_m3_ha","cwu_blue_m3_ha",
              "wf_consumptive_m3_t","wf_blue_m3_t","wf_green_m3_t","drainage_mm"]:
        near(group[k].sum(),s.set_index(key).sort_index()[k],k)
    p=read("yield_constraint_solutions")
    front=read("pareto_solutions")
    for yr,z in s.groupby("year"):
        # Independent pairwise dominance matrix (rows dominate columns).
        y=z.yield_seed_t_ha.to_numpy()
        b=z.cwu_blue_m3_ha.to_numpy()
        w=z.wf_consumptive_m3_t.to_numpy()
        weak=(y[:,None]>=y)&(b[:,None]<=b)&(w[:,None]<=w)
        mask=~np.any(weak&~weak.T,axis=0)
        fp=front[front.year==yr]
        check(set(z.scenario[mask])==set(fp.scenario),"非支配筛选错误")
        yb=z.loc[z.scenario==BASE,"yield_seed_t_ha"].item()
        pp=p[p.year==yr]
        check(pp.loss_limit_pct.tolist()==LIMITS,"约束不全")
        for r in pp.itertuples():
            lo=yb*(1-r.loss_limit_pct/100)
            check(r.yield_seed_t_ha>=lo and r.scenario in set(fp.scenario),"产量约束或支配关系")
            near(r.cwu_blue_m3_ha,b[y>=lo].min())
    sch=read("recommended_daily_schedule")
    recom=sch[sch.loss_limit_pct>=0].groupby(["year","loss_limit_pct"])
    check(recom.size()==len(DAY),"推荐日程缺日")
    near(recom.irrigation_mm.sum(),p.irrigation_mm,"推荐年灌溉")
    sen=read("sensitivity_results")
    near(sen.wf_consumptive_m3_t,sen.wf_green_m3_t+sen.wf_blue_m3_t)
    for k in ["yield_seed_t_ha","et_mm","wf_consumptive_m3_t"]:
        near(sen.groupby(key)[k].std(),0)
    par=read("parameter_runs")
    check((par.status=="valid")&(par.max_abs_residual_mm<=EPS)&(par.min_pool_mm>=0),"参数运行复核")
    return len(p),len(front),len(par)

def verify_figures():
    idx=pd.read_csv(DATA/"figure_index.csv")
    check(len(idx)>=10,"图表欠缺")
    for item in idx.itertuples():
        with Image.open(FIG/(item.file+".png")) as im:
            check(min(im.info["dpi"])>=300,"分辨率")
            im.verify()
        svg=(FIG/(item.file+".svg")).read_text(encoding="utf8")
        check("<path" in svg and "<image" not in svg,"矢量图格式")
        check((OUT/(item.source_table+".csv")).is_file(),"无图表数据源")
    return len(idx)

def hashes():
    results={}
    for folder in [OUT,DATA]:
        for f in sorted(folder.glob("*")):
            if f.suffix in (".csv",".json"):
                with f.open("rb") as stream:
                    results[f.relative_to(ROOT/"build").as_posix()]=hashlib.file_digest(stream,"sha256").hexdigest()
    return results

def verify(compare=False):
    audit(False)
    s=read("season_summary")
    a,p,k=verify_aggregates(s)
    figs=verify_figures()
    count,peaks=verify_daily(s)
    info=dict(scenarios=len(s),row_count=count,annual_solutions=a,annual_pareto_rows=p,parameter_runs=k,
              figure_pairs=figs,max_abs_readback_errors=peaks)
    digest=hashes()
    log=ROOT/"build/audit"
    log.mkdir(parents=True, exist_ok=True)
    (log/"results_sha256.json").write_text(json.dumps(digest,indent=2),encoding="utf8")
    path=ROOT/"checks/study_sha256.json"
    if compare:
        original=json.loads(path.read_text(encoding="utf8"))
        changed=[k for k in original if digest.get(k)!=original.get(k)]
        check(not changed,"两次产物不一致 "+str(changed))
        info["byte_identical_files_after_rerun"]=len(original)
    (log/"readback.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    print(json.dumps(info,indent=2))

if __name__=="__main__":
    verify("--compare" in sys.argv)
