"""Rain history and calibration plausibility checks. These do not modify model inputs."""
from .common import pd,np,ROOT,DATA,A,REPLICA,save,check,sha
from .adapter import model,weather

def rain_history():
    w=pd.read_csv(DATA/"weather_daily.csv")
    rows=[]
    for y in range(2001,2025):
        x=w[((w.year==y-1)&(w.doy>268))|((w.year==y)&(w.doy<100))]
        total=x.rain_mm.sum()
        rows.append([y,x.date.iloc[0],x.date.iloc[-1],len(x),total,total/300*100])
    a=pd.DataFrame(rows,columns=["year","start","end","days","rain_mm","new_rain_upper_share_pct"])
    save(a,ROOT/"build/audit/preceding_rain.csv")
    print("季间降雨",a.rain_mm.agg(["min","mean","max"]).to_dict(),"2015",a[a.year==2015].to_dict("records"))

def calibration_context():
    # Simulate the three calibration rates for the actually used rounded production parameters.
    m=model()
    records=[]
    for t in (325,375,425):
        runs=[m.simulate(weather(y),m.make_schedule(t,12))[0] for y in range(2008,2025)]
        a=pd.DataFrame(runs)
        records.append([t,a.Yseed.mean(),a.ET.mean(),a.Yseed.std()])
    result=pd.DataFrame(records,columns=["irrigation_mm","production_yield_t_ha","mean_et_mm","interannual_sd_yield"])
    result["simulated_gain_pct"]=100*(result.production_yield_t_ha/result.production_yield_t_ha.iloc[0]-1)
    result["A_target_gain_pct"]=[0.,7.45,10.36]
    result["A_derived_target_t_ha"]=(5.80/1.089)*(1+result.A_target_gain_pct/100)
    result["deviation_pct"]=100*(result.production_yield_t_ha/result.A_derived_target_t_ha-1)
    save(result,ROOT/"build/audit/calibration_response.csv")
    print(result.round(5).to_string(index=False))
    if (REPLICA/"results/calibration.csv").exists():
        check(sha(A/"calibrate.py")==sha(REPLICA/"calibrate.py"),"标定源码改变")
        check(sha(A/"results/calibration.csv")==sha(REPLICA/"results/calibration.csv"),"标定复现不一致")
        print("独立运行目录的标定表与参考表一致",sha(A/"results/calibration.csv"))

if __name__=="__main__":
    rain_history()
    calibration_context()
