# -*- coding: utf-8 -*-
"""
参数标定：用两组可验证的公开数据反演模型参数
------------------------------------------------
目标 1（量级）：沙雅县 2024 年统计公报，皮棉 25.25 万吨 / 163.29 万亩 = 2.32 t/ha → 籽棉 5.80 t/ha
目标 2（响应）：《新疆农业科学》2026, 63(6) 沙雅试验，灌水 325/375/425 mm 三处理，
                相对 W1 的籽棉增幅为 +7.45%、+10.36%

由目标 2 定形状（耗水允许量 PRAW），由目标 1 定量级（WP*），HI 固定 0.40。
"""
import os
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "data", "shaya_daily_2000_2024.csv")
LAT, ELEV = 41.22, 976.09
CAL_YEARS = range(2008, 2025)

# ---- 目标 ----
Y400_target = 5.80            # 籽棉 t/ha（沙雅2024公报：皮棉 2.32 / 0.40）
Y325 = Y400_target / 1.089 * 1.000      # 相对 W1 基准
Y375 = Y400_target / 1.089 * 1.0745
Y425 = Y400_target / 1.089 * 1.1036
TARGETS = {325: Y325, 375: Y375, 425: Y425}


def load_weather():
    raw = open(CSV, encoding="utf-8", errors="replace").read().splitlines()
    i0 = next(i for i, l in enumerate(raw) if l.strip().startswith("YEAR"))
    d = pd.read_csv(CSV, skiprows=i0, sep=",")
    d["Date"] = pd.to_datetime(d.YEAR.astype(int).astype(str)) + \
                pd.to_timedelta(d.DOY.astype(int) - 1, unit="D")
    for c in ["T2M_MAX", "T2M_MIN", "PRECTOTCORR", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").replace(-999, np.nan)
    d = d.dropna(subset=["T2M_MAX", "T2M_MIN", "PRECTOTCORR"]).reset_index(drop=True)
    j = d.Date.dt.dayofyear.values.astype(float)
    tmax, tmin = d.T2M_MAX.values, d.T2M_MIN.values
    rh, ws, rs = d.RH2M.values, d.WS2M.values, d.ALLSKY_SFC_SW_DWN.values
    phi = np.deg2rad(LAT)
    dr = 1 + 0.033 * np.cos(2 * np.pi * j / 365)
    dec = 0.409 * np.sin(2 * np.pi * j / 365 - 1.39)
    wss = np.arccos(np.clip(-np.tan(phi) * np.tan(dec), -1, 1))
    Ra = (24 * 60 / np.pi) * 0.0820 * dr * (wss * np.sin(phi) * np.sin(dec) +
                                             np.cos(phi) * np.cos(dec) * np.sin(wss))
    Rso = (0.75 + 2e-5 * ELEV) * Ra
    es = (0.6108 * np.exp(17.27 * tmax / (tmax + 237.3)) +
          0.6108 * np.exp(17.27 * tmin / (tmin + 237.3))) / 2
    ea = es * np.clip(rh / 100.0, .05, 1)
    Rnl = 4.903e-9 * (((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2) * \
          (0.34 - 0.14 * np.sqrt(np.maximum(ea, 0))) * \
          np.clip(1.35 * rs / np.maximum(Rso, 1e-6) - 0.35, 0, 1)
    Rn = 0.77 * rs - Rnl
    tm = (tmax + tmin) / 2
    P = 101.3 * ((293 - 0.0065 * ELEV) / 293) ** 5.26
    g = 0.000665 * P
    dl = 4098 * (0.6108 * np.exp(17.27 * tm / (tm + 237.3))) / (tm + 237.3) ** 2
    d["ET0"] = np.maximum((0.408 * dl * Rn + g * 900 / (tm + 273) * ws * (es - ea)) /
                          (dl + g * (1 + 0.34 * ws)), 0.05)
    d["Year"] = d.Date.dt.year
    return d


PLANT, MATUR = 100, 268
CC0, CCX, CGC, SENES, CCEND = 0.10, 0.88, 0.055, 128, 0.30
KCTRX, MULCH, TEW, REW, KCMAX = 1.10, 0.70, 26.0, 9.0, 1.10
FCp, WPp = 0.30, 0.13


def cc(dap):
    if dap <= 0:
        return CC0
    t1 = np.log(0.5 * CCX / CC0) / CGC
    t2 = t1 + 0.5 / CGC
    if dap <= t1:
        return CC0 * np.exp(CGC * dap)
    if dap <= t2:
        return 0.5 * CCX + 0.5 * CCX * (dap - t1) / (t2 - t1)
    if dap <= SENES:
        return CCX
    f = (dap - SENES) / (MATUR - PLANT - SENES)
    return max(CCX * (1 - (1 - CCEND) * f), 0)


def eff_rain(p):
    return np.where(p < 83, p * (4.17 - 0.02 * p) / 4.17, 41.7 + 0.1 * p)


def schedule(total, n):
    dm = MATUR - PLANT
    ed = max(1, int(round(dm / n)))
    st = [(0.10, 0, .15), (0.20, .15, .35), (0.60, .35, .80), (0.10, .80, 1.0)]
    s = np.zeros(367)
    for fr, a, b in st:
        k = max(int(round(n * fr)), 1)
        for i in range(k):
            pos = a + (b - a) * (i + .5) / k
            d0 = int(PLANT + pos * dm)
            dep = total * fr / k
            for t in range(ed):
                if d0 + t <= MATUR:
                    s[d0 + t] += dep / ed
    return s


def season(wx, total, n, wpstar, praw, hi=0.40):
    wx = wx.reset_index(drop=True)
    nd = len(wx)
    P = wx.PRECTOTCORR.values.astype(float)
    Pe = np.zeros(nd)
    for k in range(0, nd, 10):
        b = P[k:k + 10]; s = b.sum()
        if s > 0:
            Pe[k:k + len(b)] = eff_rain(s) * b / s
    irr = schedule(total, n)
    Dr, De, bio = 0., 0., 0.
    ET = 0.
    for i in range(nd):
        r = wx.iloc[i]; doy = int(r.Date.dayofyear); dap = doy - PLANT
        if dap < 0 or doy > MATUR:
            continue
        Zr = min(1.0, 0.30 + 0.70 * dap / 60.0)
        TAW = 1000 * (FCp - WPp) * Zr
        RAW = praw * TAW
        cin = Pe[i] + irr[doy]
        Dr = max(Dr - cin, 0.0); Dr = min(Dr, TAW)
        Ks = 1.0 if Dr <= RAW else max((TAW - Dr) / max(TAW - RAW, 1e-6), 0)
        CC = min(cc(dap), CCX)
        Tr = Ks * KCTRX * CC * r.ET0
        De = max(De - cin, 0.0)
        Kr = 1.0 if De <= REW else max((TEW - De) / (TEW - REW), 0)
        Ke = max(Kr * (KCMAX - min(KCTRX * CC, KCMAX)), 0) * (1 - MULCH)
        Es = min(Ke * r.ET0, max(0.0, TAW - Dr) * 0.5)
        De = min(De + Es, TEW)
        ETc = Tr + Es
        Dr = min(Dr + ETc, TAW)
        ET += ETc
        bio += wpstar * (Tr / max(r.ET0, 0.1))
    return hi * bio * 0.01, ET


def evaluate(d, wpstar, praw):
    out = {}
    for tot in (325, 375, 425):
        ys, ets = [], []
        for y in CAL_YEARS:
            wx = d[d.Year == y]
            if len(wx) < 360:
                continue
            yy, ee = season(wx, tot, 12, wpstar, praw)
            ys.append(yy); ets.append(ee)
        out[tot] = (np.mean(ys), np.mean(ets))
    return out


def loss(out):
    e = 0
    for tot, tgt in TARGETS.items():
        e += ((out[tot][0] - tgt) / tgt) ** 2
    return e


if __name__ == "__main__":
    d = load_weather()
    best = None
    for praw in np.arange(0.35, 0.81, 0.05):
        lo, hi_ = 10.0, 30.0
        for _ in range(22):                       # 二分求该 praw 下最优 WP*
            m1 = lo + (hi_ - lo) / 3
            m2 = hi_ - (hi_ - lo) / 3
            f1 = loss(evaluate(d, m1, praw))
            f2 = loss(evaluate(d, m2, praw))
            if f1 < f2:
                hi_ = m2
            else:
                lo = m1
        w = (lo + hi_) / 2
        o = evaluate(d, w, praw)
        L = loss(o)
        print(f"praw={praw:.2f}  WP*={w:5.2f}  loss={L:.5f}  "
              f"Y325={o[325][0]:.2f} Y375={o[375][0]:.2f} Y425={o[425][0]:.2f}")
        if best is None or L < best[0]:
            best = (L, praw, w, o)

    L, praw, w, o = best
    print("\n" + "=" * 60)
    print(f"最优参数：PRAW = {praw:.2f}   WP* = {w:.2f}   loss = {L:.5f}")
    print(f"{'灌溉':>6} {'模拟籽棉':>10} {'目标':>8} {'偏差':>8} {'模拟ET':>8}")
    import pandas as pd
    pd.DataFrame([{"灌水_mm": t, "模拟籽棉_t_ha": round(o[t][0], 2),
                   "目标籽棉_t_ha": round(TARGETS[t], 2),
                   "偏差_pct": round((o[t][0] / TARGETS[t] - 1) * 100, 1),
                   "模拟ET_mm": round(o[t][1], 0)} for t in (325, 375, 425)]
                 ).to_csv(os.path.join(BASE, "results", "calibration.csv"),
                          index=False, encoding="utf-8-sig")
    for t in (325, 375, 425):
        print(f"{t:>6} {o[t][0]:>10.2f} {TARGETS[t]:>8.2f} "
              f"{(o[t][0]/TARGETS[t]-1)*100:>7.1f}% {o[t][1]:>8.0f}")
