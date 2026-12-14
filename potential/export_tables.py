"""Readable exports. This is a view of the high-precision tables; never optimize rounded depths."""
from core import *
def export():
    key={'base':'基准400','B193':'原B193','four0':'逐年四期保产','season0':'逐年已知天气保产','season_noextra0':'逐年限量保产','season_protected0':'逐年保护前三期保产','budget0':'固定限量保产','protected0':'固定保护前三期保产','protected3':'固定保护前三期容许减产3%','protected_evap0':'固定保护并抑蒸假设','synergy0':'逐年调水并抑蒸假设','causal_base':'因果降雨基准','mpc0':'滚动控制保产目标','mpc3':'滚动控制容许减产3%'}
    d=read('calendar_daily.csv.gz')
    cols=['year','date','doy','stage','rain','ET0']
    q=d[d.plan=='base'][cols].copy().reset_index(drop=True)
    for p,k in key.items():
        a=d[d.plan==p]
        assert np.array_equal(q.date,a.date)
        q[k+'灌水_mm']=a.I.values
    q.stage=q.stage.map({1:'苗期',2:'蕾期',3:'花铃期',4:'吐絮期'})
    q.columns=['年份','日期','年积日','管理期','降水_mm','参考蒸散_mm']+list(q.columns[6:])
    save(q,'逐日灌溉对照.csv')
    c=read('common_summary.csv')
    h=read('potential.csv').copy()
    for fact,label in [(1.,'固定'),(.85,'固定且抑蒸假设')]:
        for g,desc in [('budget','限量'),('protected','保护前三期')]:
            x=c[(c.factor==fact)&(c.guard==g)&(c.objective=='meanB')].sort_values('limit')
            h[label+desc]=x.saveB.values
    h=h.rename(columns=dict(limit='允许减产上限',four='四期总量可变',four400='四期400毫米',season='逐日',season_noextra='逐日限量',season_protected='逐日保护前三期',event='放宽日能力',event_noextra='放宽日能力且限量',event_protected='放宽日能力且保护前三期',synergy='逐日与抑蒸假设',synergy_noextra='逐日限量与抑蒸假设',synergy_protected='逐日保护与抑蒸假设'))
    save(h.round(5),'七档蓝水节省率_百分数.csv')
    m=read('comparison_year.csv');m=m[m.plan.isin(key)].copy()
    m['plan']=m.plan.map(key)
    names={'plan':'方案','year':'年','I':'灌水_mm','I_m3ha':'灌水_m3每ha','B_m3ha':'蓝水消耗_m3每ha','G_m3ha':'绿水消耗_m3每ha','E':'蒸发_mm','T':'蒸腾_mm','BE':'蓝水蒸发_mm','BT':'蓝水蒸腾_mm','GE':'绿水蒸发_mm','GT':'绿水蒸腾_mm','Y':'籽棉_t每ha','BWF':'蓝足迹_m3每t','GWF':'绿足迹_m3每t','WF':'消耗性足迹_m3每t','S0':'初始储水_mm','S1':'季末储水_mm','DP':'深漏_mm','days':'灌水日数','runs':'连续供水段数','Imax':'峰值_mm每日','gap_min':'最短间隔_日','gap_mean':'平均间隔_日','gap_max':'最长间隔_日','first_doy':'首次灌水年积日','last_doy':'末次灌水年积日','longest_dry_gap':'最长无灌水日数','saveB':'蓝水节省率_%','saveI':'灌水节省率_%','loss':'减产率_%','dS':'季末储水差_mm','rainET':'季内降雨蒸散_mm'}
    for i,lab in enumerate(['苗期','蕾期','花铃期','吐絮期'],1):
        for field,n in [('q','灌水_mm'),('K','平均Ks'),('Kmin','最低Ks'),('stress','胁迫日数')]:names[field+str(i)]=lab+n
    save(m[list(names)].rename(columns=names),'关键方案逐年核算.csv')
if __name__=='__main__':export()
