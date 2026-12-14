"""Partial budgets per hectare, CNY. Actual local margins are not observed."""
from uncertainty import *
def budget():
    d=read('annual')
    b=d[d.plan==BASEID].set_index('year')
    d['revenue']=d.Y*1000*COST['price']
    d['water']=d.IA*10*COST['water']
    d['valueY']=d.revenue-d.year.map(b.Y)*1000*COST['price']
    d['waterProfit']=d.dI*COST['water']
    d['break_even']=d.valueY+d.waterProfit
    d['comp']=np.maximum(0,-d.delta)
    d['flatY']=np.maximum(0,d.fee-d.waterProfit)
    assert abs(d.break_even-d.fee-d.delta).max()<1e-4
    cols='dB dI Y fee revenue water valueY waterProfit break_even delta comp flatY'.split()
    save(d[['year','plan']+cols],'income_year')
    m=d.groupby('plan')[cols].mean()
    m['expected']=np.maximum(0,-m.delta)
    m['noGain']=np.maximum(0,m.fee-m.waterProfit)
    for k in ['dB','dI']:
        denom=m[k].where(m[k]>1e-6)
        m['cost_'+k]=-m.delta/denom
        m['price_'+k]=m.expected/denom
        m['noGain_'+k]=m.noGain/denom
    save(m.reset_index(),'income')
    choices=[]
    for k,row in m.iterrows():
        for price,water,feeScale,credit in product([5.,6.21,7.],[0,.1471,.236],[.5,1,2],[0,1]):
            # Conservative case credits no gains; observed modelled losses are still charged.
            margin=row.waterProfit/COST['water']*water+min(row.valueY,row.valueY*credit)*price/6.21-row.fee*feeScale
            choices.append(dict(plan=k,price=price,water=water,scale=feeScale,credit=credit,
                                delta=margin,minimum=max(0,-margin),unit=max(0,-margin)/row.dB if row.dB>1e-6 else np.nan))
    save(pd.DataFrame(choices),'price_grid')
    # Budget-constrained selection among evaluated regular and frozen control options.
    s=read('summary').set_index('plan')
    curves=[]
    for cap in [0,3,10]:
        pool=m[(s['pass'+str(cap)]==25)&s.family.isin(['four','fixed','pilot','dynamic'])&(m.dB>0)]
        for key in ['expected','noGain']:
            for allowed in [0,100,200,300,400,450,475,500,600,1000,1500]:
                g=pool[pool[key]<=allowed].nlargest(1,'dB')
                if not len(g):continue
                r=g.iloc[0]
                curves.append(dict(cap=cap,rule=key,budget=allowed,plan=r.name,cost=r[key],dB=r.dB,dI=r.dI))
    save(pd.DataFrame(curves),'compensation')
    print(m.loc[[MGT,ALT,PICK,BLUE,'both_22485','roll_both']].round(2).to_string())
if __name__=='__main__':budget()
