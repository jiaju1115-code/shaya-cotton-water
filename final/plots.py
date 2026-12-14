"""All chart data come from the deposited tables. Use a locally installed CJK font."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from operating import *
from uncertainty import MGT,BASEID,BLUE,ALT
from uncertainty import MGT,BASEID,BLUE,ALT
font=next((n for n in ['Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC','SimHei','PingFang SC'] if n in {f.name for f in font_manager.fontManager.ttflist}),None)
if not font:raise RuntimeError('Install Noto Sans CJK SC before rendering.')
plt.rcParams.update({'font.family':font,'axes.unicode_minus':False,'font.size':11,'axes.labelsize':11,'legend.fontsize':10,'figure.dpi':120,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#aec3cd','text.color':'#132f42','axes.labelcolor':'#132f42',
                     'xtick.color':'#132f42','ytick.color':'#132f42','legend.frameon':False,'svg.fonttype':'path','svg.hashsalt':'shaya','axes.titleweight':'bold','axes.titlesize':12})
blue='#166398';gold='#c66b1c';teal='#008676';dark='#213e61';red='#b54138';violet='#75549c';pale='#aec9dc'
def grid(n=1,h=3.7,vertical=False):
    f,ax=plt.subplots(n if vertical else 1,1 if vertical else n,figsize=(9,h),layout='constrained')
    for a in np.ravel(ax):
        a.grid(axis='y',color='#dce6e9',lw=.7);a.set_axisbelow(True);a.tick_params(length=2)
    return (f,ax)
def emit(f,name):
    for ext,metadata in [('png',{}),('svg',{'Date':None})]:f.savefig(HERE/'figures'/(name+'.'+ext),dpi=360,facecolor='white',metadata=metadata)
    plt.close(f)
def curve(a,x,y,label,c,marker='o'):
    a.plot(x,y,c=c,lw=2,marker=marker,markersize=4,label=label)
def zero(a):a.axhline(0,c=dark,lw=.8)
mods=[('original','原模型',dark),('feedback','生理反馈',teal),('AC73','AquaCrop 7.3 修补版',gold)]
fig,ax=grid(2,3.45)
h=read('models')
for k,n,c in mods:
    d=h[h.model==k].groupby('plan').mean(numeric_only=True)
    x=[240,320,360,400,440,480]
    curve(ax[0],x,d.loc[['base' if i==400 else 'I'+str(i) for i in x],'Y'],n,c)
    curve(ax[1],range(4),100*d.loc[['base','late'],'CC1 CC2 CC3 CC4'.split()].iloc[1],n,c)
ax[0].set(xlabel='按原模板缩放的季灌水量（mm）',ylabel='籽棉产量（t/ha）',xticks=x)
ax[0].legend(loc='upper left',fontsize=9)
ax[1].set(xticks=range(4),xticklabels=['苗期','蕾期','花铃期','吐絮期'],ylabel='极端延迟日程下平均冠层覆盖（%）',ylim=(-2,102))
emit(fig,'01_模型与冠层')
fig,ax=grid(2,3.45);h=read('validation')
for a,key,lab,lim in zip(ax,['Y','ET'],['籽棉产量（t/ha）','蒸散量（mm）'],[(3.3,7.15),(390,662)]):
    a.plot(lim,lim,ls='--',color='#7e8c99',lw=1.2)
    for k,n,c in mods:
        d=h.query('model==@k')
        for part,m in [('fit','o'),('transfer','^')]:
            y=d[d.split==part];a.scatter(y[key+'obs'],y[key],marker=m,color=c,s=36,edgecolor='white',linewidth=.5,label=n if part=='fit' else None)
    a.set(xlabel='观测'+lab,ylabel='模拟'+lab,xlim=lim,ylim=lim)
ax[1].legend(loc='lower right',fontsize=9)
ax[0].text(.04,.07,'圆点为标度检查组，三角为迁移组',transform=ax[0].transAxes,fontsize=9)
emit(fig,'02_间接验证')
s=read('stress').groupby('plan').Y.mean()
fig,a=grid(h=3.1);x=np.arange(4);w=.23
for j,(lab,c,v) in enumerate([('阶段减半',blue,.5),('阶段停灌',red,1.),('停灌量在吐絮期补回',teal,1.)]):
    ids=x[:3 if j==2 else 4]
    values=[s[('refill' if j==2 else 'cut')+str(i+1)+'_'+str(v)] for i in ids]
    a.bar(ids+(j-1)*w,values,width=w,color=c,label=lab)
a.axhline(s.base,color=dark,ls='--',lw=1.3,label='原模板对应基准')
a.set(xticks=x,xticklabels=['苗期','蕾期','花铃期','吐絮期'],ylabel='籽棉产量（t/ha）',ylim=(0,7.1))
a.legend(ncol=4,loc='upper center',columnspacing=1.2)
emit(fig,'03_补水响应')
z=read('pair_results').set_index('plan')
fig,a=grid(h=3.05)
for j,k in enumerate([PULSE,COMBO]):
    r=z.loc[k]
    for side,pieces in enumerate([[(r.I,blue,'季内灌水'),(r.winterI,dark,'冬春灌水'),(r.Pe+r.offP,teal,'降雨')],
                                     [(r['T'],blue,'蒸腾'),(r.E,teal,'季内蒸发'),(r.offE,gold,'季外蒸发'),(r.DA,violet,'排水')]]):
        start=0;level=3-j*2-side
        for l,c,n in pieces:
            a.barh(level,l,left=start,height=.68,color=c,edgecolor='white')
            if l>42:a.text(start+l*.5,level,f'{n} {l:.1f}',color='white',ha='center',va='center',fontsize=9.5,fontweight='bold')
            else:a.text(start+l*.5,level+.37,f'{l:.1f}',ha='center',va='bottom',fontsize=8.5)
            start+=l
a.set(yticks=range(4),yticklabels=['397 出量','397 入量','400 出量','400 入量'],xlabel='跨季水深（mm）',xlim=(0,690),ylim=(-.52,3.55))

from matplotlib.patches import Patch
a.legend(handles=[Patch(color=gold,label='休闲期蒸发'),Patch(color=violet,label='深层排水')],loc='upper center',bbox_to_anchor=(.5,1.18),ncol=2)
emit(fig,'04_跨季平衡')
keys=[SIMPLE,'wet-11983','film-11938',BEST,TRIAL,COMBO,'both-12885','both-7832']
labels=['仅调日程','缩小湿区','扩大膜面','389 组合','398 覆膜','397 组合','灌水最少','足迹最低']
fig,a=grid(h=3.25);x=np.arange(len(keys));r=z.loc[keys]
for j,(k,n,c) in enumerate([('dB','蓝水消耗减少',blue),('dI','全年灌水减少',teal)]):
    bars=a.bar(x+(j-.5)*.36,r[k],width=.35,color=c,label=n)
    a.bar_label(bars,fmt='%.0f',fontsize=9,padding=2)
a.set(xticks=x,xticklabels=labels,ylabel='相对分灌基准减少（m³/ha）',ylim=(0,171));a.legend(ncol=2,loc='upper left')
emit(fig,'05_措施对比')
fig,a=grid(h=3.25)
g=read('bounds');p=read('pulse_bounds')
for h,k,n,c in [(g,'oracle','原模板参照 · 逐年先知',violet),(g,'achievedMean','原模板参照 · 统一日程',dark),
                (p,'achieved','分灌参照 · 统一日程',teal)]:
    curve(a,h.cap,h[k],n,c)
a.set(xticks=g.cap,xticklabels=['0','0.5','1','2','3','5','10'],xlabel='每一年允许的最大减产率（%）',ylabel='平均蓝水节省率（%）',ylim=(0,16))
a.legend(ncol=3,loc='upper left')
emit(fig,'06_减产界限')
fig,ax=grid(2,3.35)
for a,path,title in zip(ax,['front','pulse_front'],['相对原模板的可行集','相对分灌日程的可行集']):
    h=read(path)
    if path=='front':h=h[h['class']=='all']
    h=h.sort_values('BA');h=h[h.Y>h.Y.cummax().shift(fill_value=0)]
    curve(a,h.BA*10,h.Y,'已搜索非支配点',blue,'')
    a.scatter(h.BA*10,h.Y,color=blue,s=9)
    t=(read('summary').set_index('plan') if path=='front' else z)
    for i,(k,n,c) in enumerate(zip(([BASEID,BLUE,MGT] if path=='front' else [PULSE,BEST,COMBO]),['对照','模型内严格保产','试验候选'],[red,teal,gold])):
        a.scatter(t.loc[k,'BA']*10,t.loc[k,'Y'],marker='D',color=c,label=n,s=40,zorder=4)
    a.set(title=title,xlabel='全年蓝水消耗（m³/ha）',ylabel='25 年平均籽棉产量（t/ha）')
ax[0].legend(fontsize=8.6,loc='upper left',labelspacing=.2)
emit(fig,'07_非支配前沿')
fig,a=grid(h=3.05);keys=[PULSE,TRIAL,COMBO,BEST,'both-7832'];x=np.arange(len(keys));r=z.loc[keys]
for key,n,c in [('BWF','蓝水',blue),('GWF','绿水',teal)]:
    bars=a.barh(x,r[key],left=0 if key=='BWF' else r.BWF,height=.62,color=c,label=n)
    a.bar_label(bars,fmt='%.1f',label_type='center',color='white',fontsize=10)
a.set(yticks=x,yticklabels=['分灌基准','398 覆膜','397 组合','389 组合','足迹最低'],xlabel='单位籽棉消耗性水足迹（m³/t）',xlim=(0,1040))
a.invert_yaxis();a.legend(loc='upper center',bbox_to_anchor=(.5,1.18),ncol=2)
emit(fig,'08_单位耗水')
fig,ax=grid(2,3.25)
for a,k in zip(ax,[COMBO,BEST]):
    fx=['BE','BT','offBE','BA'];v=(z.loc[PULSE,fx].astype(float)-z.loc[k,fx].astype(float))*10
    bars=a.bar(range(4),v,color=[teal if i>=0 else red for i in v.iloc[:3]]+[blue],width=.64)
    zero(a);a.bar_label(bars,fmt='%+.1f',padding=3,fontsize=10)
    a.set(xticks=range(4),xticklabels=['土壤蒸发','蒸腾','季外蒸发','合计'],ylabel='减少的蓝水消耗（m³/ha）',ylim=(-91,178),title=f'{z.loc[k,"I"]:.0f} mm 组合方案')
emit(fig,'09_蓝水分解')
fig,ax=grid(3,5.55,True);d=pd.read_csv(TAB/'pulse_daily.csv.gz');d=d[d.date.str.startswith('2005')]
for i,(k,name,c) in enumerate([(PULSE,'400 mm 分灌基准',dark),(COMBO,'397 mm 组合',teal)]):
    h=d[d.plan==k];ax[0].bar(h.day+i*1.55-.75,h.I,width=1.55,color=c,label=name)
    ax[1].plot(h.day,h.S,color=c,lw=1.6)
    ax[2].plot(h.day,100*h.CC,color=c,lw=1.6)
    ax[2].plot(h.day,100*h.K,color=c,lw=1,ls=':',alpha=.9)
for a,label in zip(ax,['灌水（mm）','储水（mm）','冠层与供水（%）']):
    a.set(ylabel=label,xlim=(0,170))
    for x in [26,59,135]:a.axvline(x,color='#93a8b4',ls='--',lw=.8)
ax[0].legend(loc='upper left',fontsize=9);ax[2].set(xlabel='播种后天数（实线为冠层覆盖，点线为气孔供水系数）')
emit(fig,'10_失败年过程')
fig,ax=grid(2,3.5);h=read('pair_annual')
for k,n,c in [(COMBO,'397 组合',teal),(BEST,'389 组合',blue)]:
    r=h[h.plan==k]
    curve(ax[0],r.year,r.save,n,c)
ax[0].set(xlabel='气象年份',ylabel='全年蓝水节省率（%）',xticks=[2000,2006,2012,2018,2024],ylim=(0,3.7));ax[0].legend(ncol=2,fontsize=9)
s=read('pulse_sensitivity');idx=['central','absent','weak','early','spring15','spring30','memory8','stomata55']
for i,(k,c) in enumerate([(COMBO,teal),(BEST,blue)]):
    a=s[s.plan==k].set_index('test').loc[idx];bars=ax[1].barh(np.arange(len(idx))+.36*(i-.5),a.ok,height=.34,color=c)
    ax[1].bar_label(bars,fontsize=8,padding=2)
ax[1].set(yticks=range(len(idx)),yticklabels=['中心','技术失效','效果减半','提前出苗','少存 15 mm','少存 30 mm','加速早衰','气孔更敏感'],xlabel='同时达标年数（25 年中）',xlim=(0,28));ax[1].invert_yaxis()
emit(fig,'11_稳定性')
fig,ax=grid(2,3.4);m=read('pulse_income').set_index('plan')
ids=[TRIAL,COMBO,BEST,'both-11977','both-7602']
for k,n,c in zip(ids,['398','397','389','允减 3%','允减 10%'],[gold,teal,blue,violet,red]):
    u=m.loc[k];ax[0].scatter(u.dB,u.delta,color=c,s=48)
    ax[0].annotate(n,(u.dB,u.delta),xytext=(4,-14) if k==COMBO else (-5,9),textcoords='offset points',ha='left' if k==COMBO else 'right',fontsize=9)
zero(ax[0]);ax[0].set(xlabel='蓝水节省（m³/ha）',ylabel='部分净收益变化（元/ha）',xlim=(0,365),ylim=(-2900,1150))
b=read('pulse_budget')
for cap,c in [(0,teal),(3,blue),(10,violet)]:
    v=b[(b.cap==cap)&b.credit].sort_values('budget')
    ax[1].step(v.budget,v.dB,where='post',lw=2,color=c,label=f'允许减产 {cap}%')
ax[1].set(xlabel='可用补偿预算（元/ha）',ylabel='预算内蓝水减少（m³/ha）',ylim=(0,390))
ax[1].legend(loc='lower right',fontsize=9)
emit(fig,'12_经济与补偿')
