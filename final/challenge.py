"""A single counterexample excludes an all-year guarantee. No ranking on a subset."""
from paired import *
import ac73
def screen():
    b=read('ac_paired').query('plan=="pulse"').set_index('year').Y
    plans={};tested=[]
    for t in ['film','both']:
        g=read('conditional_'+t)
        x=np.load(CACHE/f'pair_{t}.npz')['x']
        for j in g[(g['oldFilm0.5']<=0)&(g.weakY<=0)].idx:
            plans[t+'-'+str(j)]=x[j]
    remaining=set(plans)
    # Challenge year diagnosed from the first multi-model comparison.
    for title,yrs in [('sentinel',[2005]),('other',[2001,2019,2004,2017,2010]),
                      ('rest',[i+2000 for i in Y if i+2000 not in [2005,2001,2019,2004,2017,2010]])]:
        print('remaining',len(remaining),flush=True)
        if not remaining:break
        rows=[(k,y,plans[k],77,0) for k in sorted(remaining) for y in yrs]
        ac73.run(rows,'challenge_'+title)
        a=read('challenge_'+title);a['loss']=100*(1-a.Y/a.year.map(b))
        remaining-=set(a[a.loss>1e-7].plan)
        tested.append(a)
    h=pd.concat(tested)
    save(h.groupby('plan').agg(n=('year','size'),worst_tested=('loss','max'),failed=('loss',lambda v:(v>1e-7).sum())).reset_index(),'challenge')
    print('survived',sorted(remaining))
    save(pd.DataFrame([dict(plan=k,events=' '.join(f'{j+1}/{int(v)}' for j,v in enumerate(x) if v)) for k,x in plans.items()]),'challenge_pulses')
if __name__=='__main__':screen()
