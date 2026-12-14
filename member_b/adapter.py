"""Instrument the locked replica in memory. The daily crop equations are A's own code."""
from functools import lru_cache
from types import SimpleNamespace
import calendar
from .common import A, CFG, DATA, DAY, ST, STAGES, SLICES, Q, BASE, sha, save, check, np, pd

def _once(text, before, after):
    check(text.count(before)==1,"A 的源码接口已改变")
    return text.replace(before,after)

@lru_cache(None)
def model(param=None, value=None):
    path=A/"run_model.py"
    check(sha(path)==CFG["source_sha256"],"未审查的模型版本")
    check(sha(A/"data/shaya_daily_2000_2024.csv")==CFG["weather_sha256"],"气象文件变化")
    # Skip A's top-level output, plotting and registration code. No file writes.
    code=path.read_text(encoding="utf-8-sig").split("# ---------------- 3. 情景")[0]
    code=code[:code.index("for p in (OUT, FIG):")]+code[code.index("LAT, ELEV ="):]
    scope={"__file__":str(path)}
    exec(compile(code,str(path),"exec"),scope)
    if param is not None:
        check(param in CFG["parameter_tests"] and value in CFG["parameter_tests"][param],"未预设的参数")
        scope[param]=value
    # Cache A's full-calendar 10-day rainfall computation and datetime access.
    # Only change the interface and export extra internal state, never substitute ET or yield.
    fn=code[code.index("def run_season"):]
    pre=fn[fn.index("    wx ="):fn.index("    irr =")]
    fn="def weather_inputs(wx):\n"+pre+"    return Pe, list(wx.itertuples(index=False))\n"+\
       "def simulate(inputs, irr):\n    Pe, wx = inputs\n    nd = len(wx)\n"+fn[fn.index("    Dr, De, Zr"):]
    fn=_once(fn,"row = wx.iloc[i]","row = wx[i]")
    fn=_once(fn,"daily.append((row.Date, 0., 0., 0., 0., 0., Dr))","pass")
    fn=_once(fn,"daily.append((row.Date, ETc, Tr, Es, Ks, CC, Dr))",
             "daily.append((ETc, Tr, Es, Ks, CC, Dr, Pe[i], dp, Zr, TAW, De, bio * 0.01))")
    exec(compile(fn,"<A: daily outputs>","exec"),scope)
    check(scope["PLANT"]==DAY[0] and scope["MATUR"]==DAY[-1],"日期不匹配")
    return SimpleNamespace(**{k:v for k,v in scope.items() if not k.startswith("__")})

@lru_cache(None)
def weather(year):
    m=model()
    w=m.d.loc[m.d.Year==year].reset_index(drop=True)
    check(w.Date.equals(pd.Series(pd.date_range(f"{year}-01-01",f"{year}-12-31"))),"气象日期不连续")
    check(w.shape[0]==365+calendar.isleap(year),"天数不符")
    check(np.isfinite(w.select_dtypes("number")),"气象缺失")
    check((w.PRECTOTCORR>=0)&(w.T2M_MAX>=w.T2M_MIN)&(w.ET0>0),"气象异常")
    return m.weather_inputs(w)

def standardize():
    m=model()
    check(len(m.d)==9132,"气象不完整")
    w=m.d.drop(columns="Year").rename(columns={"YEAR":"year","DOY":"doy","Date":"date","ET0":"et0_mm",
        "T2M_MAX":"tmax_C","T2M_MIN":"tmin_C","T2M":"tmean_C","PRECTOTCORR":"rain_mm",
        "RH2M":"rh_pct","WS2M":"wind_m_s","ALLSKY_SFC_SW_DWN":"solar_MJ_m2"}).copy()
    w["rain_effective_mm"]=np.concatenate([weather(y)[0] for y in m.YEARS])
    save(w,DATA/"weather_daily.csv")
    calendar_rows=[]
    for y in m.YEARS:
        dates=w.date[w.year==y].dt.strftime("%Y-%m-%d").to_numpy()[DAY-1]
        for j,ix in enumerate(SLICES):
            a,b=ix[0],ix[-1]
            calendar_rows.append([y,j+1,STAGES[j],a,b,DAY[a],DAY[b],dates[a],dates[b],len(ix)])
    save(pd.DataFrame(calendar_rows,columns="year stage_id stage dap_start dap_end doy_start doy_end start end days".split()), DATA/"stage_calendar.csv")
    params=["PLANT","MATUR","CC0","CCX","CGC","SENES_START","CC_END","KCTRX","WPSTAR","HI",
            "YIELD_PART","ZNORM","ZMIN","FC","WPp","PRAW","MULCH","TEW","REW","KCMAX","LAT","ELEV"]
    save(pd.DataFrame([dict(zip(params,[getattr(m,k) for k in params]))]),DATA/"model_parameters.csv")
    print("日气象",len(w),"全期日均ET0",w.et0_mm.mean())

def q_of(irr):
    return np.array([irr[DAY[ix]].sum() for ix in SLICES])

def originals():
    m=model()
    return {f"I{t}_N{n}":m.make_schedule(t,n) for t in (350,400,450,550) for n in (9,12,15)}

def from_q(q):
    """The timing AND relative depths within each management stage are fixed."""
    template=originals()[BASE]
    out=template.copy()
    out[DAY]*=(np.asarray(q)/q_of(template))[ST]
    check(np.isfinite(out)&(out>=0),"非法日程")
    check(np.allclose(q_of(out),q,atol=1e-10,rtol=0),"阶段量不符")
    return out

def compare_native():
    """Inspect the mislabeled time series and check instruments against the original API."""
    m=model()
    wx=m.d.loc[m.d.Year==2015]
    mislabeled=pd.read_csv(A/"results/daily_2015_400_12.csv")
    rows=[]
    for depth in [400,450]:
        native,daily=m.run_season(wx,depth,12)
        actual,extended=m.simulate(weather(2015),m.make_schedule(depth,12))
        for k in native:
            check(abs(native[k]-actual[k])<1e-10,"接口复核 "+k)
        ref=np.array([x[1:] for x in daily],float)
        check(np.allclose(ref[DAY-1],np.asarray(extended)[:,:6],rtol=0,atol=1e-10),"逐日接口复核")
        rows.append([depth,native["ET"],mislabeled.ETc.sum(),abs(ref-mislabeled.iloc[:,1:].values).max()])
        if depth==400:
            save(pd.DataFrame(daily,columns=mislabeled.columns),DATA/"corrected_daily_2015_400_12.csv")
    check(rows[-1][-1]<1e-10 and rows[0][-1]>1,"错标核实")
    save(pd.DataFrame(rows,columns=["nominal_mm","true_ET_mm","A_daily_file_ET_mm","max_diff_six_fields"]),DATA/"A_daily_label_check.csv")

if __name__=="__main__":
    standardize()
    compare_native()
    for key,irr in originals().items():
        print(key,q_of(irr).round(5),irr.sum(),irr.max(),(irr>0).sum())
