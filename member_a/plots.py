# -*- coding: utf-8 -*-
"""A 部分：出图"""
import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

BASE = os.path.dirname(os.path.abspath(__file__))
OUT, FIG = os.path.join(BASE, "results"), os.path.join(BASE, "figs")
os.makedirs(FIG, exist_ok=True)

for cand in ["msyh.ttc", "simhei.ttf", "simsun.ttc"]:
    p = os.path.join("C:/Windows/Fonts", cand)
    if os.path.exists(p):
        fm.fontManager.addfont(p)
        CN = fm.FontProperties(fname=p).get_name()
        break
else:
    CN = "DejaVu Sans"
plt.rcParams["font.family"] = CN
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

C1, C2, C3, C4 = "#1f6fb2", "#e08a1e", "#3a9e5c", "#b5443f"

# ---------- Fig 1：ET0 与降水年内过程 ----------
d = pd.read_csv(os.path.join(BASE, "data", "shaya_daily_2000_2024.csv"),
                skiprows=15, encoding="utf-8")
d["Date"] = pd.to_datetime(d.YEAR.astype(str)) + pd.to_timedelta(d.DOY - 1, unit="D")
d["md"] = d.Date.dt.strftime("%m-%d")
et0 = d.groupby("md").ET0.mean() if "ET0" in d else None

# 用模型输出的逐日文件绘制更适合
daily = pd.read_csv(os.path.join(OUT, "daily_2015_400_12.csv"), parse_dates=["Date"])
daily = daily[(daily.Date >= "2015-04-01") & (daily.Date <= "2015-10-15")].copy()
sm = lambda c: pd.Series(c).rolling(5, min_periods=1, center=True).mean()
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(daily.Date, sm(daily.ETc), color=C1, lw=1.8, label="作物耗水 ETc（5 日滑动）")
ax.plot(daily.Date, sm(daily.Tr), color=C2, lw=1.5, ls="--", label="蒸腾 Tr")
ax.plot(daily.Date, sm(daily.Es), color=C3, lw=1.3, ls=":", label="土壤蒸发 Es")
ax.set_ylabel("mm/d")
ax.set_title("2015 年基准情景逐日耗水过程（沙雅，400 mm / 12 次）", fontsize=11)
ax.legend(frameon=False, ncol=3, fontsize=9)
ax.grid(alpha=.25)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig1_daily_ET.png"))
plt.close(fig)

# ---------- Fig 2：冠层覆盖度与根区消耗 ----------
fig, ax1 = plt.subplots(figsize=(8, 3.6))
ax1.plot(daily.Date, daily.CC * 100, color=C3, lw=1.8, label="冠层覆盖度")
ax1.set_ylabel("冠层覆盖度 (%)", color=C3)
ax1.tick_params(axis="y", labelcolor=C3)
ax2 = ax1.twinx()
ax2.plot(daily.Date, daily.Dr, color=C4, lw=1.4, ls="--", label="根区消耗量 Dr")
ax2.set_ylabel("根区消耗量 (mm)", color=C4)
ax2.tick_params(axis="y", labelcolor=C4)
ax1.set_title("冠层发育与土壤水分消耗过程", fontsize=11)
ax1.grid(alpha=.25)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig2_CC_Dr.png"))
plt.close(fig)

# ---------- Fig 3：灌溉量–耗水–产量 ----------
agg = pd.read_csv(os.path.join(OUT, "scenario_summary.csv"))
fig, ax = plt.subplots(figsize=(7, 4))
for (n, g), c in zip(agg.groupby("n_irr"), [C1, C2, C3]):
    g = g.sort_values("I")
    ax.plot(g.I, g.Yseed, "o-", color=c, label=f"{n} 次轮灌")
ax.set_xlabel("灌溉定额 (mm)")
ax.set_ylabel("籽棉产量 (t/ha)")
ax.set_title("灌溉定额与产量的关系", fontsize=11)
ax.legend(frameon=False, fontsize=9)
ax.grid(alpha=.25)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig3_irr_yield.png"))
plt.close(fig)

# ---------- Fig 4：水足迹对比 ----------
g = agg[agg.n_irr == 12].sort_values("I")
fig, ax = plt.subplots(figsize=(7, 4))
x = np.arange(len(g))
ax.bar(x - .2, g.WF_blue, .4, color=C1, label="蓝水足迹")
ax.bar(x + .2, g.WF_green, .4, color=C3, label="绿水足迹")
ax.set_xticks(x)
ax.set_xticklabels([f"{int(v)} mm" for v in g.irr])
ax.set_ylabel("m³ / t 皮棉")
ax.set_title("不同灌溉定额下的水足迹构成（12 次轮灌）", fontsize=11)
for i, v in enumerate(g.WF_blue):
    ax.text(i - .2, v + 40, f"{v:.0f}", ha="center", fontsize=8)
ax.legend(frameon=False, fontsize=9)
ax.grid(axis="y", alpha=.25)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_wf.png"))
plt.close(fig)

print("figs:", os.listdir(FIG))
