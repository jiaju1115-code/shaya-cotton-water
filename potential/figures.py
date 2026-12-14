from core import *
os.environ['MPLCONFIGDIR']=str(C/'mpl')
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
F=ROOT/'figures'
fonts={f.name for f in font_manager.fontManager.ttflist}
font=next(n for n in ['Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC','SimHei','SimSun'] if n in fonts)
mpl.rcParams.update({'font.family':font,'font.size':11,'axes.labelsize':11,'axes.titleweight':'bold','axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#bac9d4','text.color':'#122e43','axes.labelcolor':'#122e43','axes.unicode_minus':False,'axes.axisbelow':True,'axes.grid':True,'grid.color':'#dfe8ec','svg.hashsalt':'shaya2026','svg.fonttype':'path'})
B='#0869A9';G='#078573';O='#C95513';P0='#6744A8';INK='#16354C';R='#A1233D'
def out(fig,name):
    if name.startswith('02'):fig.subplots_adjust(left=.062,right=.99,top=.94,bottom=.062,hspace=.32,wspace=.10)
    else:fig.tight_layout(pad=1.1)
    fig.savefig(F/(name+'.png'),dpi=310,facecolor='white')
    fig.savefig(F/(name+'.svg'),metadata={'Date':None})
    plt.close(fig)
def lines():
    d=read('potential.csv')
    z=read('optimality.csv').query('family=="season" and stock==1')
    fig,ax=plt.subplots(figsize=(10.5,4.6))
    for key,col,label,mark in [('season',B,'逐日调水','o'),('season_noextra',G,'逐日调水，灌水不超过 400 mm','s'),('four',P0,'四期配水','^'),('season_protected',O,'限量并保护前三期','D')]:
        ax.plot(d.limit,d[key],marker=mark,lw=2.2,color=col,label=label,ms=5.4)
        if key!='season_noextra':ax.text(10.2,d[key].iloc[-1],f'{d[key].iloc[-1]:.2f}%',va='center',fontsize=10,color=col)
    ax.plot(z.limit,z.saving_ceiling,'--',color=INK,lw=1.6,label='数学上限，尚未实现')
    ax.set(xlabel='相对同年基准允许的减产幅度（%）',ylabel='蓝水消耗平均降幅（%）',xlim=(-.2,11.45),ylim=(0,40),xticks=L)
    ax.legend(ncol=3,loc='upper center',bbox_to_anchor=(.5,1.24),frameon=False,fontsize=10.3)
    out(fig,'01_tradeoff')
def fronts():
    fig,axes=plt.subplots(5,5,figsize=(16.2,13.9),sharex=True,sharey=True)
    for file,key,col,label in [('four','four',P0,'四期配水'),('season','season',B,'全季日程'),('season_protected','season_protected',O,'兼顾前三期')]:
        d=read(file+'_front.csv.gz');d=d[(d.family==key)&(d.stock==1)]
        for ax,(year,x) in zip(axes.flat,d.groupby('year')):
            ax.plot(x.B_m3ha,x.Y,color=col,lw=1.4,label=label,marker='.' if col==O else None,ms=3)
    for k,ax in enumerate(axes.flat):
        ax.scatter(BASE_R[k,1]*10,BASE_R[k,3],s=30,c=INK,marker='x',label='原基准',zorder=6)
        ax.set_title(str(YRS[k]),loc='left',fontsize=12)
        ax.set_xlim(left=0);ax.tick_params(labelsize=9)
    fig.supxlabel('蓝水蒸散消耗（m³/ha）',y=.005)
    fig.supylabel('籽棉产量（t/ha）',x=.005)
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.999),ncol=4,frameon=False)
    out(fig,'02_frontier_25')
def mechanism():
    z=read('mechanism.csv').set_index('plan')
    plans=['base','B193','season0','season_protected0','budget0','protected0','protected_evap0']
    tags=['基准','原 B193','逐年已知天气','逐年保护前三期','固定日程','固定保护前三期','固定保护＋抑蒸情景']
    z=z.loc[plans]
    fig,ax=plt.subplots(figsize=(10,4.2))
    pos=np.arange(len(z))
    for c,lab,col,left in [('B_m3ha','蓝水蒸散',B,np.zeros(len(z))),('G_m3ha','绿水蒸散',G,z.B_m3ha)]:
        ax.barh(pos,z[c],left=left,height=.62,color=col,label=lab)
        for i,(v,l) in enumerate(zip(z[c],left)):ax.text(l+v/2,i,f'{v:,.0f}',color='white',ha='center',va='center',weight='bold')
    ax.set(yticks=pos,yticklabels=tags,xlabel='年均蒸散消耗（m³/ha）',xlim=(0,6000));ax.invert_yaxis();ax.yaxis.grid(False)
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.0),frameon=False,ncol=2)
    out(fig,'03_composition')
    fig,ax=plt.subplots(figsize=(10,4.3))
    view=z.iloc[1:];pos=np.arange(len(view));cols=['save_E','save_T','gain_G'];labels=['土壤蒸发减少','作物蒸腾减少','绿水蒸散增加']
    for j,(key,lab,col) in enumerate(zip(cols,labels,[O,B,G])):
        ax.barh(pos+(j-1)*.23,view[key]*10,height=.22,color=col,label=lab)
    ax.scatter(view.dB_m3ha,pos,s=35,color=INK,marker='D',label='蓝水总降幅',zorder=5)
    ax.axvline(0,color='#668599',lw=1);ax.set(yticks=pos,yticklabels=tags[1:],xlabel='相对同年基准的平均变化（m³/ha），负值表示抵消节水')
    ax.yaxis.grid(False);ax.invert_yaxis();ax.legend(ncol=4,loc='lower left',bbox_to_anchor=(0,1),frameon=False,fontsize=10)
    out(fig,'04_mechanism')
def stable():
    z=read('comparison_year.csv')
    fig,ax=plt.subplots(figsize=(11,4.4))
    for tag,desc,col,mk in [('season0','逐年已知天气',B,'o'),('budget0','固定日程',G,'s'),('mpc0','滚动控制，因果基准',O,'^'),('protected0','固定保护前三期',P0,'D')]:
        s=z[z.plan==tag];ax.plot(s.year,s.saveB,color=col,marker=mk,lw=1.9,ms=4,label=desc)
    ax.axvspan(2019.5,2024.5,color='#fff1d7',zorder=-2)
    ax.set(xticks=YRS[::2],xlim=(1999.7,2024.4),ylim=(-8,24),ylabel='蓝水消耗降幅（%）')
    ax.text(2022,21,'动态策略留出期',color=O,ha='center',fontsize=10)
    ax.legend(ncol=4,bbox_to_anchor=(.5,1.02),loc='lower center',frameon=False,fontsize=10)
    out(fig,'05_stability')
def calendar():
    d=read('calendar_daily.csv.gz')
    fig,axs=plt.subplots(2,1,figsize=(11,5.25),sharex=True)
    for a in axs:
        for k,(low,high,name) in enumerate([(100,126,'苗期'),(126,159,'蕾期'),(159,235,'花铃期'),(235,269,'吐絮期')]):
            if k%2==0:a.axvspan(low-.5,high-.5,color='#edf4f7')
            if a is axs[0]:a.text((low+high)/2,436,name,ha='center',fontsize=10)
    for plan,label,col in [('base','基准',INK),('season0','逐年已知天气',B),('budget0','固定日程',G),('protected_evap0','固定保护＋抑蒸情景',O)]:
        s=d[d.plan==plan].groupby('doy')[['I','Ks']].mean()
        axs[0].plot(s.index,s.I.cumsum(),color=col,lw=2,label=label)
        axs[1].plot(s.index,s.Ks,color=col,lw=1.9)
    axs[0].set(ylabel='累计施水（mm）',ylim=(0,485));axs[1].set(ylabel='平均水分胁迫系数',xlabel='年内第几天',xlim=(100,268),xticks=[100,112,126,145,159,180,200,220,235,250,268],ylim=(0,1.06))
    axs[0].legend(ncol=4,bbox_to_anchor=(.5,1.01),loc='lower center',frameon=False,fontsize=10)
    out(fig,'06_schedule')
def sensitivity():
    d=read('sensitivity_summary.csv')
    a=d[(d.plan=='season0')&~d.param.isin(['wpm','g0'])]
    names={'nominal':'原参数','raw':'易利用水比例','wp':'萎蔫点','d0':'初始亏缺','e':'蒸发乘数','penalty':'花铃期惩罚系数'}
    pos=np.arange(len(a));fig,ax=plt.subplots(figsize=(9.5,4.8))
    bars=ax.barh(pos,a.pass0,color=[B if key=='nominal' else G if v==25 else O for key,v in zip(a.param,a.pass0)],height=.64)
    ax.set(yticks=pos,yticklabels=[names[x]+('' if x=='nominal' else ' '+str(y)) for x,y in zip(a.param,a.value)],xlim=(0,27),xlabel='维持产量的年份数（共 25 年）')
    ax.yaxis.grid(False);ax.bar_label(bars,padding=5);ax.invert_yaxis();out(fig,'07_sensitivity')
if __name__=='__main__':
    lines();fronts();mechanism();stable();calendar();sensitivity()
