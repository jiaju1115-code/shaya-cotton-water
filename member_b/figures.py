"""Build report figures from the exported tables. No hand-entered points."""
import os
from .common import (pd,np,BASE,YEAR,LIMITS,STAGES,Q,DATA,OUT,FIG,ROOT,CFG,read,save,check)
os.environ["MPLCONFIGDIR"]=str(ROOT/"build"/"audit"/"matplotlib")
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import font_manager as fm
from matplotlib.colors import ListedColormap,LinearSegmentedColormap
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

fonts={f.name for f in fm.fontManager.ttflist}
cn=next((x for x in ["Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC","SimHei","SimSun"] if x in fonts),None)
check(cn is not None,"需要中文字体，请装思源黑体或 Noto Sans CJK SC")
mpl.rcParams.update({"font.family":cn,"axes.unicode_minus":False,"font.size":13,
    "axes.titlesize":15,"axes.labelsize":13,"axes.titleweight":"bold","axes.titlepad":11,
    "legend.fontsize":12,"legend.frameon":False,"axes.spines.top":False,"axes.spines.right":False,
    "axes.edgecolor":"#9caebb","axes.labelcolor":"#102840","text.color":"#102840",
    "axes.axisbelow":True,"grid.color":"#dce6ea","grid.linewidth":.8,"xtick.major.size":0,
    "ytick.major.size":0,"xtick.major.pad":7,"ytick.major.pad":7,"svg.fonttype":"path","svg.hashsalt":"shaya"})
B="#0757AA"
G="#008260"
OR="#CF5316"
INK="#102840"
V="#773D9A"
SKY="#56A8DA"
colors=[B,OR,G,V]
st_colors=[G,OR,B,V]
grad=LinearSegmentedColormap.from_list("wf",[G,"#0b57a1","#8C3CAC","#D34615"])
labels=[f"{l}%" for l in LIMITS]
catalog=[]

def canvas(rows=1,cols=1,w=11,h=5.4,**kw):
    fig,axs=plt.subplots(rows,cols,figsize=(w,h),layout="constrained",**kw)
    fig.get_layout_engine().set(w_pad=.16,h_pad=.12,wspace=.06,hspace=.05)
    for a in np.ravel(axs):
        a.grid(axis="y")
    return fig,axs

def publish(fig,name,caption,source):
    fig.savefig(FIG/(name+".png"),dpi=330,facecolor="white")
    fig.savefig(FIG/(name+".svg"),metadata={"Date":None},facecolor="white")
    if os.getenv("B_PREVIEW"):
        folder=ROOT/"audit/preview"
        folder.mkdir(exist_ok=True)
        fig.savefig(folder/(name+".png"),dpi=76)
    plt.close(fig)
    catalog.append([name,caption,source])
    print(name,flush=True)

def season_axis(a,calendar,top=False):
    ticks=[0,26,59,89,115,135,168]
    dates=pd.date_range(start=calendar.start.iloc[0],periods=169)
    a.set_xticks(ticks,[dates[i].strftime("%m/%d") for i in ticks])
    a.set_xlim(-.5,168.5)
    for j,row in enumerate(calendar.itertuples()):
        if j:
            a.axvline(row.dap_start-.5,color="#89A0B4",lw=1,ls="--",zorder=0)
        if top:
            a.text((row.dap_start+row.dap_end)/2,1.04,row.stage,ha="center",va="bottom",
                   transform=a.get_xaxis_transform(),color=INK,fontweight="bold")

def series():
    # Select the corrected series from the formal B ledger, without reading the full file into RAM.
    parts=[]
    with pd.read_csv(OUT/"daily_tracking.csv",chunksize=50000) as stream:
        for chunk in stream:
            parts.append(chunk[(chunk.year==YEAR)&(chunk.scenario==BASE)])
            if chunk.year.max()>YEAR:
                break
    d=pd.concat(parts,ignore_index=True)
    check(len(d)==169,"日序列不完整")
    save(d,"reference_daily.csv")
    dates=pd.read_csv(DATA/"stage_calendar.csv")
    cal=dates[dates.year==YEAR]
    x=np.arange(len(d))
    fig,ax=canvas(3,1,h=8,sharex=True)
    ax[0].bar(x,d.rain_mm,width=.92,color=G,label="降雨")
    ax[0].plot(x,d.irrigation_mm,color=B,lw=1.8,drawstyle="steps-mid",label="灌溉")
    ax[0].set_ylabel("水量（mm/d）")
    ax[1].plot(x,d.et_mm,color=INK,lw=1.9,label="蒸散")
    ax[1].plot(x,d.trans_mm,color=OR,lw=1.35,ls="--",label="蒸腾")
    ax[1].plot(x,d.evap_mm,color=G,lw=1.5,label="土壤蒸发")
    ax[1].set_ylabel("耗水（mm/d）")
    ax[2].plot(x,d.storage_mm,color=B,lw=2.4)
    ax[2].axhline(130,ls=":",color=OR,label="全剖面凋萎点储水量")
    ax[2].set_ylabel("剖面储水（mm）")
    ax[2].set_xlabel(f"{YEAR} 年日期（月/日）")
    for j,a in enumerate(ax):
        season_axis(a,cal,j==0)
        a.set_ylim(top=a.get_ylim()[1]*(1.3 if j<2 else 1.05))
        a.legend(loc="upper right",ncol=3)
    publish(fig,"01_daily","基准逐日水量与 1 m 剖面储水","reference_daily")
    st=read("stage_summary")
    st=st[(st.year==YEAR)&(st.scenario==BASE)].sort_values("stage_id")
    fig,a=canvas()
    for k,(col,c,lab) in enumerate([("cwu_blue_m3_ha",B,"蓝水"),("cwu_green_m3_ha",G,"绿水")]):
        bars=a.bar(np.arange(4)+(k-.5)*.36,st[col],width=.34,color=c,label=lab)
        a.bar_label(bars,fmt="%.1f",padding=5)
    a.set(xticks=range(4),xticklabels=STAGES,ylim=(0,st.cwu_blue_m3_ha.max()*1.18),ylabel="阶段蒸散耗水（m³/ha）")
    a.legend(ncol=2,loc="upper left")
    publish(fig,"02_stage","基准分阶段蓝绿水消耗","stage_summary")
    fig,a=canvas()
    a.stackplot(x,d.storage_irrig_mm,d.storage_green_mm,d.storage_ground_mm,
                colors=[B,G,V],labels=["灌溉来源","降雨来源","地下水来源（本情景为零）"])
    a.plot(x,d.storage_mm,lw=1.4,color=INK)
    season_axis(a,cal,True)
    a.set(ylim=(0,345),ylabel="1 m 剖面各来源储水量（mm）",xlabel=f"{YEAR} 年日期（月/日）")
    a.legend(ncol=3,loc="upper right")
    publish(fig,"03_storage","基准剖面水源组成，初始绿水占 50%","reference_daily")

def response():
    r=read("irrigation_response")
    r=r[r.year==YEAR]
    fig,axs=canvas(2,2,w=11,h=7,sharey=True)
    for k,a in enumerate(axs.flat):
        z=r[r.stage_id==k+1]
        a.plot(z.q_stage_mm,z.yield_seed_t_ha,"o-",lw=2.3,ms=7,color=st_colors[k])
        b=z[z.factor==1].iloc[0]
        a.axhline(b.yield_seed_t_ha,ls=":",lw=1.3,color="#778B99")
        a.scatter([b.q_stage_mm],[b.yield_seed_t_ha],s=112,c="white",edgecolors=INK,lw=2.7,zorder=4)
        a.set_title(STAGES[k],loc="left",color=st_colors[k])
        a.xaxis.set_major_locator(MaxNLocator(5))
    fig.supxlabel("受扰动阶段实际灌溉量（mm）    空心点为基准",fontsize=13)
    fig.supylabel("全季籽棉产量（t/ha）",fontsize=13)
    publish(fig,"04_response","单阶段调整后的全季籽棉产量","irrigation_response")
    r=read("marginal_product")
    fig,a=canvas(h=5.4)
    for k,name in enumerate(STAGES):
        z=r[r.stage_id==k+1].sort_values("year")
        y=z.mp_center_kg_m3
        a.plot([k,k],[y.min(),y.max()],lw=3,color=st_colors[k],zorder=1)
        a.scatter(k+np.linspace(-.12,.12,len(y)),y,s=24,color=st_colors[k],alpha=.38,edgecolors="none")
        v=y[z.year==YEAR].iloc[0]
        a.scatter(k,v,marker="D",s=105,color=INK,edgecolors="white",zorder=3)
        a.text(k+.19,v,f"{v:.3f}",va="center",fontweight="bold")
    a.set(xticks=range(4),xticklabels=STAGES,xlim=(-.45,3.65),ylim=(0,1.42),ylabel="局部边际产量（kg 籽棉/m³ 灌溉水）")
    a.scatter([],[],s=45,color=SKY,label="各气象年及其极差")
    a.scatter([],[],s=80,color=INK,marker="D",label=f"{YEAR} 年")
    a.legend(loc="upper right")
    publish(fig,"05_marginal","基准上下 10% 的中心差分与 25 年极差","marginal_product")
    f=read("fixed_total")
    f=f[f.year==YEAR]
    fig,a=canvas(w=11,h=6)
    for j,(c,sym,label) in enumerate(zip((B,G,OR),("o","s","^"),("减少","不变","增加"))):
        base=f[f.scenario==BASE].iloc[0]
        z=f[np.sign((f.q4_mm-base.q4_mm).round(6))==j-1]
        a.scatter(z.yield_change_pct,z.wf_change_pct,color=c,marker=sym,s=75,
                  edgecolors="white",lw=.8,label="吐絮期"+label,zorder=3)
    a.axvline(0,ls="--",color="#8496A5")
    a.axhline(0,ls="--",color="#8496A5")
    a.scatter(0,0,s=240,marker="*",color=INK,zorder=5,label="基准")
    for i,(row,offset) in enumerate([(f.loc[f.yield_change_pct.idxmax()],(-93,12)),
                    (f.loc[f.wf_change_pct.idxmin()],(-70,-22)),(f.loc[f[f.yield_change_pct>0].blue_saving_pct.idxmax()],(6,-24))]):
        a.annotate(row.scenario+(["  最高产","  最低足迹","  增产且少耗蓝水"][i]),(row.yield_change_pct,row.wf_change_pct),
                   xytext=offset,textcoords="offset points",fontsize=11.5,fontweight="bold")
    a.set(xlabel="相对基准的籽棉产量变化（%）",ylabel="消耗性水足迹变化（%）")
    a.margins(x=.08,y=.16)
    a.legend(ncol=4,loc="lower center",bbox_to_anchor=(.5,1))
    publish(fig,"06_fixed","固定 400 mm 时的产量与单位耗水变化","fixed_total")

def frontier(p):
    s=read("season_summary")
    s=s[s.year==YEAR]
    f=read("pareto_solutions")
    f=f[f.year==YEAR]
    b=s[s.scenario==BASE].iloc[0]
    fig,axes=canvas(1,2,w=13,h=5.8)
    for j,a in enumerate(axes):
        a.scatter(s.cwu_blue_m3_ha,s.yield_seed_t_ha,s=24,c="#B0C1CE",alpha=.8,label="全部候选")
        pts=a.scatter(f.cwu_blue_m3_ha,f.yield_seed_t_ha,s=48 if j else 38,c=f.wf_consumptive_m3_t,cmap=grad,
                      label="非支配",lw=.5,edgecolors="white",zorder=3)
        a.scatter(p.cwu_blue_m3_ha,p.yield_seed_t_ha,facecolors="none",edgecolors=INK,lw=1.7,s=150,
                  label="约束解",zorder=5)
        a.scatter(b.cwu_blue_m3_ha,b.yield_seed_t_ha,c=OR,edgecolors="white",s=205,marker="*",label="基准",zorder=6)
        a.set_xlabel("蓝水消耗（m³/ha）")
        a.set_title("全部日程" if j==0 else "约束解附近",loc="left")
        if j:
            a.set(xlim=(3620,4050),ylim=(5.40,6.01))
            for r in p.itertuples():
                a.annotate(f"{r.loss_limit_pct}%",(r.cwu_blue_m3_ha,r.yield_seed_t_ha),xytext=(-18,17),
                           textcoords="offset points",ha="right",fontweight="bold",
                           arrowprops={"arrowstyle":"-","shrinkB":8,"color":INK})
        else:
            a.set_ylabel("籽棉产量（t/ha）")
            a.legend(loc="lower right",ncol=2,fontsize=11)
    cb=fig.colorbar(pts,ax=list(axes),shrink=.9,aspect=25,pad=.03)
    cb.solids.set_rasterized(False)
    cb.set_label("消耗性水足迹（m³/t 籽棉）")
    publish(fig,"07_pareto","三目标非支配集的二维投影，颜色代表水足迹","pareto_solutions")
    fig,axes=canvas(1,2,w=12,h=5.7,gridspec_kw={"width_ratios":[1.1,1]})
    delta=p[Q].to_numpy()-b[Q].to_numpy(float)
    for a,mat,ylabel in [(axes[0],np.vstack([b[Q].to_numpy(float),p[Q].to_numpy()]),"阶段施水量（mm）"),
                          (axes[1],delta,"相比基准的增减量（mm）")]:
        for j,name in enumerate(STAGES):
            a.bar(np.arange(len(mat))+(j-1.5)*.19,mat[:,j],width=.18,color=st_colors[j],label=name)
        a.set_xticks(range(len(mat)),(["基准"] if len(mat)==5 else [])+labels)
        a.set_ylabel(ylabel)
        a.set_xlabel("允许减产幅度")
        a.axhline(0,color="#879DAA",lw=1)
    axes[0].legend(loc="upper left",ncol=2)
    axes[0].set_ylim(0,350)
    publish(fig,"08_strategy","基准与各减产约束解的分期灌溉量","yield_constraint_solutions")
    fig,a=canvas()
    for j,(k,c,label) in enumerate([("irrigation_saving_pct",SKY,"少施灌溉水"),("blue_saving_pct",B,"少耗蓝水")]):
        bars=a.bar(np.arange(4)+(j-.5)*.35,p[k],width=.33,color=c,label=label)
        a.bar_label(bars,fmt="%.2f",padding=5,fontsize=13)
    a.set(xticks=range(4),xticklabels=[x+"   "+y for x,y in zip(labels,p.scenario)],ylim=(0,8.6),
          xlabel="允许减产幅度与对应日程",ylabel="相对基准的节省率（%）")
    a.legend(loc="upper left",ncol=2)
    publish(fig,"09_savings","少施灌溉水与少耗蓝水的差异","baseline_vs_optimized")

def sensitivity(p):
    r=read("sensitivity_results")
    b=r[(r.year==YEAR)&(r.scenario==BASE)]
    z=read("initial_source_solutions")
    fig,ax=canvas(1,2,w=12,h=5.7)
    for var,label,c in [("wf_blue_m3_t","蓝水",B),("wf_green_m3_t","绿水",G),("wf_consumptive_m3_t","合计",INK)]:
        ax[0].plot(b.initial_green_fraction*100,b[var],"o-",lw=2.4,color=c,label=label)
    ax[0].set(ylabel="基准水足迹（m³/t 籽棉）",ylim=(0,1180))
    ax[0].legend(ncol=3,loc="upper center")
    for j,r in enumerate(p.itertuples()):
        part=z[(z.year==YEAR)&(z.loss_limit_pct==r.loss_limit_pct)]
        ax[1].plot(part.initial_green_fraction*100,part.blue_saving_pct,ls="-",lw=2.3,
                   color=colors[j],label=f"{labels[j]}  {r.scenario}",marker=["o","s","^","D"][j])
    ax[1].set(ylabel="各约束解的蓝水节省率（%）",ylim=(0,12))
    ax[1].legend(loc="upper left",ncol=2,fontsize=11)
    for a in ax:
        a.set(xticks=[0,25,50,75,100],xlabel="初始储水中绿水比例（%）")
    publish(fig,"10_sensitivity","初始绿水比例与基准水足迹、节水率","initial_source_solutions")
    t=read("weather_transfer")
    year=sorted(t.year.unique())
    ok=t.pivot(index="loss_limit_pct",columns="year",values="both")
    fig,ax=canvas(w=13,h=4.4)
    ax.grid(False)
    ax.pcolormesh(np.arange(26)-.5,np.arange(5)-.5,ok.to_numpy().astype(int),
                  cmap=ListedColormap(["#FBE2C8",B]),vmin=0,vmax=1,shading="flat",rasterized=False)
    ax.set_ylim(3.5,-.5)
    ax.set_xticks(range(25),[str(y)[-2:] for y in year])
    ax.set_yticks(range(len(p)),[f"{l}   {sid}" for l,sid in zip(labels,p.scenario)])
    for j in range(4):
        for k in range(25):
            ax.text(k,j,"是" if ok.iloc[j,k] else "否",color="white" if ok.iloc[j,k] else "#833809",
                    ha="center",va="center",fontsize=10)
        ax.text(24.9,j,f"{ok.iloc[j].sum()} / 25",ha="left",va="center",fontweight="bold")
    for k in range(25):
        ax.axvline(k-.5,lw=1,color="white")
    for k in range(5):
        ax.axhline(k-.5,lw=2,color="white")
    ax.set(xlim=(-.5,27),xlabel="气象年份（2000—2024，横轴取年份后两位）")
    ax.set_title("固定采用 2015 年选出的日程，当年能否同时守住产量门槛并节省蓝水？",loc="left")
    ax.spines[["bottom","left"]].set_visible(False)
    publish(fig,"11_weather","各年分别核对固定日程的产量门槛和蓝水节省","weather_transfer")

def draw():
    FIG.mkdir(parents=True,exist_ok=True)
    catalog.clear()
    p=read("yield_constraint_solutions")
    p=p[p.year==YEAR].sort_values("loss_limit_pct")
    series()
    response()
    frontier(p)
    sensitivity(p)
    save(pd.DataFrame(catalog,columns=["file","caption","source_table"]),DATA/"figure_index.csv")

if __name__=="__main__":
    draw()
