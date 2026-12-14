"""Two distinct reference comparisons, budget curve and pulse Pareto envelope."""
from operating import *
from uncertainty import BASEID,BLUE,MGT,ALT
def assemble():
    tab=[]
    h=pd.read_csv(HERE.parent/'potential/published/comparison_year.csv')
    for key in ['B193','season0','season_protected0','protected0','protected_evap0']:
        g=h[h.plan==key]
        tab.append([key,'历史季内',g.I.mean(),10*g.B.mean(),g.Y.mean(),g.saveB.mean(),g.loss.max(),g.WF.mean()])
    for table,keys,tag in [('summary',[BASEID,MGT,ALT,BLUE,'roll_both','PI_both_0'],'原模板全年'),
                           ('pair_results',[PULSE,SIMPLE,TRIAL,COMBO,BEST,'both-12885','both-7832'],'分灌全年')]:
        m=read(table).set_index('plan')
        for key in keys:
            g=m.loc[key];tab.append([key,tag,g.I,10*g.BA,g.Y,g.save,g.worst,g.WF])
    save(pd.DataFrame(tab,columns=['方案','对照口径','生育季灌水mm','相应边界蓝水m3每ha','籽棉t每ha','蓝水节省率%','最大减产%','消耗足迹m3每t']),'历次研究对照')
    s=read('pair_selection')
    h=s.query('rule=="feedback"')
    best=[]
    for (cap,key),g in h.groupby(['cap','objective']):
        best.append(g.loc[(g[key]*objectives[key]).idxmin()])
    save(pd.DataFrame(best),'pulse_objectives')
    b=read('pair_results').set_index('plan').loc[PULSE]
    rows=[];front=[]
    for tech in TECH:
        d=pd.read_pickle(CACHE/f'pair_{tech}.pkl')
        g=d[d.fail==0].copy()
        g=g.sort_values(['BA','Y'],ascending=[True,False])
        frontier=g[g.Y>g.Y.cummax().shift(fill_value=-np.inf)]
        front.append(frontier)
        for cap in cfg['drop']:
            x=g[g.worst<=cap+1e-7].copy()
            if not len(x):continue
            for credits in [True,False]:
                fee=cost(tech)
                pay=(-x.delta if credits else fee-x.dI*COST['water']+np.maximum(0,(b.Y-x.Y)*6210)).clip(lower=0)
                for budget in [0,100,180,250,300,350,400,450,465,475,480,500,750,1000,1500,2500,3000]:
                    valid=x[pay<=budget]
                    if not len(valid):continue
                    j=valid.BA.idxmin()
                    rows.append(dict(tech=tech,cap=cap,credit=credits,budget=budget,mincomp=pay.loc[j],dB=x.dB.loc[j],idx=x.idx.loc[j]))
    save(pd.concat(front),'pulse_front')
    y=pd.DataFrame(rows)
    save(y.loc[y.groupby(['cap','credit','budget']).dB.idxmax()],'pulse_budget')
    # Additional lower bounds apply to the pulse reference, without importing historic bounds.
    a=read('pair_annual').query('plan=="pulse"')
    bounds=[]
    for cap in cfg['drop']:
        req=a.Y.values*(1-cap/100)*.85/(.01*21.5*.4)
        t=(np.clip(req[:,None]-np.arange(169)*1.1*.98,0,1.1*.98)*np.sort(old.ET0)).sum(1)
        lower=max(0,(t-a.Pe.values-OFFP).mean())
        z=read('pulse_objectives').query("cap==@cap and objective=='BA'").iloc[0]
        bounds.append(dict(cap=cap,lower=lower*10,known=z.BA*10,gap=(z.BA-lower)*10,maxRatio=100*(1-lower/b.BA),achieved=z.save))
    save(pd.DataFrame(bounds),'pulse_bounds')
    # Summarise weather strata for 12-event comparisons.
    z=read('pair_annual')
    cuts=np.quantile(old.P.sum(1),[.25,.75])
    z['rain']=z.year.map(dict(zip(2000+Y,old.P.sum(1))))
    z['period']=np.where(z.rain<=cuts[0],'dry',np.where(z.rain>=cuts[1],'wet','central'))
    save(z.groupby(['plan','period']).agg(n=('Y','size'),rain=('rain','mean'),dB=('dB','mean'),low=('save','min'),save=('save','mean'),worst=('loss','max')).reset_index(),'pulse_climate')
if __name__=='__main__':assemble()
