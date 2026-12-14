# -*- coding: utf-8 -*-
"""
A 部分：沙雅县棉花耗水与生长模拟（v2）
================================================
方法：FAO-56 双作物系数法 + AquaCrop 核心生物量方程，自建日步长水量平衡。

v2 修正：
  1) 灌溉按滴灌方式逐日施加（每次轮灌持续 2 天），避免一次性大水漫灌造成假渗漏
  2) 增加地表蒸发层（De / TEW / REW / Kr），正确刻画土壤蒸发
  3) 显式记录深层渗漏 DP
  4) 参数按沙雅统计单产（皮棉约 2.1 t/ha）标定：WP*=18, HI=0.40
"""
import os, json
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT, FIG = (os.path.join(BASE, "data"), os.path.join(BASE, "results"),
                  os.path.join(BASE, "figs"))
for p in (OUT, FIG):
    os.makedirs(p, exist_ok=True)

LAT, ELEV = 41.22, 976.09
YEARS = list(range(2000, 2025))

# ---------------- 1. 气象 ----------------
CSV = os.path.join(DATA, "shaya_daily_2000_2024.csv")
raw = open(CSV, encoding="utf-8", errors="replace").read().splitlines()
i0 = next(i for i, l in enumerate(raw) if l.strip().startswith("YEAR"))
d = pd.read_csv(CSV, skiprows=i0, sep=",")
d["Date"] = pd.to_datetime(d.YEAR.astype(int).astype(str)) + \
            pd.to_timedelta(d.DOY.astype(int) - 1, unit="D")
for c in ["T2M_MAX", "T2M_MIN", "T2M", "PRECTOTCORR", "RH2M", "WS2M",
          "ALLSKY_SFC_SW_DWN"]:
    d[c] = pd.to_numeric(d[c], errors="coerce").replace(-999, np.nan)
d = d.dropna(subset=["T2M_MAX", "T2M_MIN", "PRECTOTCORR"]).reset_index(drop=True)
d["Year"] = d.Date.dt.year


def et0_fao56(doy, tmax, tmin, rh, ws, rs, lat=LAT, z=ELEV):
    j = np.asarray(doy, float); phi = np.deg2rad(lat)
    dr = 1 + 0.033 * np.cos(2 * np.pi * j / 365)
    dec = 0.409 * np.sin(2 * np.pi * j / 365 - 1.39)
    wss = np.arccos(np.clip(-np.tan(phi) * np.tan(dec), -1, 1))
    Ra = (24 * 60 / np.pi) * 0.0820 * dr * (
        wss * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(wss))
    Rso = (0.75 + 2e-5 * z) * Ra
    rs = np.asarray(rs, float); Rns = 0.77 * rs
    tmax = np.asarray(tmax, float); tmin = np.asarray(tmin, float)
    es = (0.6108 * np.exp(17.27 * tmax / (tmax + 237.3)) +
          0.6108 * np.exp(17.27 * tmin / (tmin + 237.3))) / 2
    ea = es * np.clip(np.asarray(rh, float) / 100.0, 0.05, 1.0)
    Rnl = 4.903e-9 * (((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2) * \
          (0.34 - 0.14 * np.sqrt(np.maximum(ea, 0))) * \
          np.clip(1.35 * rs / np.maximum(Rso, 1e-6) - 0.35, 0, 1)
    Rn = Rns - Rnl
    tm = (tmax + tmin) / 2
    P = 101.3 * ((293 - 0.0065 * z) / 293) ** 5.26
    gamma = 0.000665 * P
    delta = 4098 * (0.6108 * np.exp(17.27 * tm / (tm + 237.3))) / (tm + 237.3) ** 2
    ws = np.asarray(ws, float)
    return np.maximum((0.408 * delta * Rn + gamma * 900 / (tm + 273) * ws * (es - ea)) /
                      (delta + gamma * (1 + 0.34 * ws)), 0.05)


d["ET0"] = et0_fao56(d.Date.dt.dayofyear, d.T2M_MAX, d.T2M_MIN,
                     d.RH2M, d.WS2M, d.ALLSKY_SFC_SW_DWN)


def eff_rain(p):
    p = np.maximum(np.asarray(p, float), 0)
    return np.where(p < 83, p * (4.17 - 0.02 * p) / 4.17, 41.7 + 0.1 * p)


# ---------------- 2. 参数 ----------------
PLANT, MATUR = 100, 268
CC0, CCX, CGC = 0.10, 0.88, 0.055
SENES_START, CC_END = 128, 0.30      # 衰老起点（播种后天数）与成熟期 CC/CCx
KCTRX, WPSTAR, HI, YIELD_PART = 1.10, 21.5, 0.40, 0.40
ZNORM, ZMIN, FC, WPp, PRAW = 1.00, 0.30, 0.30, 0.13, 0.35
MULCH, TEW, REW, KCMAX = 0.70, 26.0, 9.0, 1.10


def cc_curve(dap):
    """冠层覆盖度：指数增长 → 线性增长 → 平台 → 线性衰老（至成熟 0.3CCx）"""
    if dap <= 0:
        return CC0
    t1 = np.log(0.5 * CCX / CC0) / CGC          # 达到 0.5CCx
    t2 = t1 + 0.5 / CGC                          # 达到 CCx
    if dap <= t1:
        return CC0 * np.exp(CGC * dap)
    if dap <= t2:
        return 0.5 * CCX + 0.5 * CCX * (dap - t1) / max(t2 - t1, 1e-6)
    if dap <= SENES_START:
        return CCX
    frac = (dap - SENES_START) / max(MATUR - PLANT - SENES_START, 1)
    return max(CCX * (1 - (1 - CC_END) * frac), 0.0)


def make_schedule(total, n_events):
    """滴灌日程：n_events 次轮灌，每次持续 EVENT_DAYS 天，按 10/20/60/10 分阶段"""
    dap_max = MATUR - PLANT
    # 每次轮灌持续时间 ≈ 全生育期 / 轮灌次数（滴灌为连续小定额施水）
    event_days = max(1, int(round(dap_max / n_events)))
    stages = [(0.10, 0.00, 0.15), (0.20, 0.15, 0.35),
              (0.60, 0.35, 0.80), (0.10, 0.80, 1.00)]
    sched = np.zeros(367)
    for frac, a, b in stages:
        k = max(int(round(n_events * frac)), 1)
        for i in range(k):
            pos = a + (b - a) * (i + 0.5) / k
            doy0 = int(PLANT + pos * dap_max)
            depth = total * frac / k
            for t in range(event_days):
                if doy0 + t <= MATUR:
                    sched[doy0 + t] += depth / event_days
    return sched


def run_season(wx, total, n_events):
    wx = wx.reset_index(drop=True)
    nd = len(wx)
    P = wx.PRECTOTCORR.values.astype(float)
    # 十分段有效降水
    Pe = np.zeros(nd)
    for k in range(0, nd, 10):
        blk = P[k:k + 10]
        s = blk.sum()
        if s > 0:
            Pe[k:k + len(blk)] = eff_rain(s) * blk / s
    irr = make_schedule(total, n_events)

    Dr, De, Zr = 0.0, 0.0, ZMIN
    cum = dict(ET=0., Tr=0., Es=0., I=0., DP=0., Pe=0., ETb=0., ETg=0.)
    bio = 0.0
    daily = []
    for i in range(nd):
        row = wx.iloc[i]
        doy = int(row.Date.dayofyear)
        dap = doy - PLANT
        if dap < 0 or doy > MATUR:
            daily.append((row.Date, 0., 0., 0., 0., 0., Dr))
            continue

        Zr = min(ZNORM, ZMIN + (ZNORM - ZMIN) * dap / 60.0)
        TAW = 1000 * (FC - WPp) * Zr
        RAW = PRAW * TAW

        I = irr[doy]
        cin = Pe[i] + I
        cum["I"] += I; cum["Pe"] += Pe[i]

        # 根区
        Dr = Dr - cin
        dp = 0.0
        if Dr < 0:
            dp = -Dr
            Dr = 0.0
        cum["DP"] += dp
        Dr = min(Dr, TAW)
        Ks = 1.0 if Dr <= RAW else max((TAW - Dr) / max(TAW - RAW, 1e-6), 0.0)

        CC = min(cc_curve(dap), CCX)
        Tr = Ks * KCTRX * CC * row.ET0

        # 地表蒸发层
        De = De - cin
        if De < 0:
            De = 0.0
        Kr = 1.0 if De <= REW else max((TEW - De) / (TEW - REW), 0.0)
        Ke = Kr * (KCMAX - max(0, min(KCTRX * CC, KCMAX))) if CC < 1 else 0.0
        Ke = max(Ke, 0.0) * (1 - MULCH)
        Es = min(Ke * row.ET0, max(0.0, TAW - Dr) * 0.5)
        Es = max(Es, 0.0)
        De = min(De + Es, TEW)

        ETc = Tr + Es
        Dr = min(Dr + ETc - 0.0, TAW)
        cum["ET"] += ETc; cum["Tr"] += Tr; cum["Es"] += Es
        g = min(Pe[i], ETc)
        cum["ETg"] += g; cum["ETb"] += ETc - g
        bio += WPSTAR * (Tr / max(row.ET0, 0.1))
        daily.append((row.Date, ETc, Tr, Es, Ks, CC, Dr))

    ys = HI * bio * 0.01
    return dict(ET=cum["ET"], Tr=cum["Tr"], Es=cum["Es"], Pe=cum["Pe"],
                I=cum["I"], DP=cum["DP"], ETb=cum["ETb"], ETg=cum["ETg"],
                Yseed=ys, Ylint=ys * YIELD_PART, Bio=bio * 0.01), daily


# ---------------- 3. 情景 ----------------
SCEN = [(t, n) for t in (350, 400, 450, 550) for n in (9, 12, 15)]
rows, daily_store = [], {}
for tot, n in SCEN:
    for y in YEARS:
        wx = d[d.Year == y]
        if len(wx) < 360:
            continue
        r, daily = run_season(wx, tot, n)
        r.update(yr=y, scen=f"I{tot}_N{n}", irr=tot, n_irr=n)
        rows.append(r)
        if y == 2015 and (tot, n) == (450, 12):
            daily_store["2015_550_12"] = daily

res = pd.DataFrame(rows)
agg = res.groupby(["scen", "irr", "n_irr"], as_index=False).agg(
    ET=("ET", "mean"), Tr=("Tr", "mean"), Es=("Es", "mean"), Pe=("Pe", "mean"),
    I=("I", "mean"), DP=("DP", "mean"), ETb=("ETb", "mean"), ETg=("ETg", "mean"),
    Yseed=("Yseed", "mean"), Ylint=("Ylint", "mean"), Bio=("Bio", "mean"),
    N=("yr", "count"))
agg["WF_blue"] = 10 * agg.ETb / agg.Ylint
agg["WF_green"] = 10 * agg.ETg / agg.Ylint
agg["WF_total"] = 10 * agg.ET / agg.Ylint
agg["WUE"] = agg.Ylint * 1000 / (agg.ET * 10)   # kg/m3
agg.to_csv(os.path.join(OUT, "scenario_summary.csv"), index=False, encoding="utf-8-sig")
res.to_csv(os.path.join(OUT, "scenario_by_year.csv"), index=False, encoding="utf-8-sig")

print("=" * 82)
print("沙雅县棉花耗水模拟（NASA POWER 2000–2024，%d 年）" % agg.N.iloc[0])
print("=" * 82)
print(agg[["scen", "I", "Pe", "ET", "Tr", "Es", "DP", "Yseed", "Ylint",
           "WF_blue", "WF_total", "WUE"]].round(1).to_string(index=False))

b = agg[(agg.irr == 400) & (agg.n_irr == 12)].iloc[0]
print(f"\n基准情景 I400_N12：ET {b.ET:.0f} mm | 蒸腾 {b.Tr:.0f} ({b.Tr/b.ET*100:.0f}%) | "
      f"蒸发 {b.Es:.0f} | 渗漏 {b.DP:.0f} | 降水 {b.Pe:.0f}")
print(f"  籽棉 {b.Yseed:.2f} t/ha  皮棉 {b.Ylint:.2f} t/ha | "
      f"蓝水足迹 {b.WF_blue:.0f} m3/t | 总水足迹 {b.WF_total:.0f} m3/t | WUE {b.WUE:.2f} kg/m3")

by = res[res.scen == "I400_N12"][["yr", "ET", "Ylint", "ETb", "Pe", "DP"]].copy()
by["WF_blue"] = 10 * by.ETb / by.Ylint
by.to_csv(os.path.join(OUT, "base_years.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(daily_store["2015_550_12"],
             columns=["Date", "ETc", "Tr", "Es", "Ks", "CC", "Dr"]).to_csv(
    os.path.join(OUT, "daily_2015_400_12.csv"), index=False, encoding="utf-8-sig")

# ---------------- 4. 结果登记（每次运行自动追加） ----------------
import csv, datetime, shutil
_run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
_run_dir = os.path.join(OUT, "runs")
os.makedirs(_run_dir, exist_ok=True)
shutil.copy(os.path.join(OUT, "scenario_summary.csv"),
            os.path.join(_run_dir, f"summary_{_run_id}.csv"))
_reg = os.path.join(_run_dir, "run_registry.csv")
_cols = ["run_id", "时间", "WP*", "p", "HI", "基准情景", "ET_mm", "Tr_mm",
         "籽棉_t_ha", "皮棉_t_ha", "蓝水足迹", "总水足迹", "WUE",
         "25年均值", "变异系数", "备注"]
_new = not os.path.exists(_reg)
_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
with open(_reg, "a", encoding=("utf-8-sig" if _new else "utf-8"), newline="") as _f:
    _w = csv.writer(_f)
    if _new:
        _w.writerow(_cols)
    _w.writerow([_run_id, _ts, WPSTAR, PRAW, HI,
                 f"I{b.irr:.0f}_N{b.n_irr:.0f}",
                 round(b.ET, 0), round(b.Tr, 0), round(b.Yseed, 2),
                 round(b.Ylint, 2), round(b.WF_blue, 0),
                 round(b.WF_total, 0), round(b.WUE, 2),
                 round(by.WF_blue.mean(), 0),
                 f"{by.WF_blue.std()/by.WF_blue.mean()*100:.1f}%",
                 "自动登记"])
print("已登记运行:", _run_id)

print("\n输出目录:", OUT)
