"""Select candidates, then rebuild every reported schedule and all annual accounts."""
from search import *
def build():
    vectors={};data=[];pi={};summary=[];sel=[];evals={};nondom=[]
    def put(name,x,tech='plain',group='fixed',mode=''):
        evals[name]=(np.broadcast_to(x,(25,169)),tech,group,mode)
        return name
    for tech in TECH:
        z=np.load(CACHE/(tech+'.npz'))
        vectors[tech]=z['x'].astype(float)
        g=pd.read_pickle(CACHE/(tech+'.pkl'))
        g['plan']=tech+'_'+g.key.astype(str)
        data.append(g)
        # Perfect prior knowledge, rank within each technical configuration.
        for k,cap in enumerate(cfg['drop']):
            if np.isfinite(z['best'][k]).all():
                put(f'PI_{tech}_{cap}',z['chosen'][k],tech,'oracle')
        for stage in ['four','fixed']:
            pool=g[g.family==stage]
            for cap in cfg['drop']:
                for key in objectives:
                    ix=winner(pool,key,cap)
                    plan=None
                    if ix is not None:plan=put(g.plan[ix],vectors[tech][ix],tech,stage)
                    sel.append(dict(family=stage,tech=tech,cap=cap,objective=key,plan=plan))
    d=pd.concat(data,ignore_index=True)
    d=d[d.fail==0].copy()
    # Include robust, early cutoff, and relaxed protection comparisons.
    for group,m in [('all',d),('early',d[d.early]),('hard',d[d.tight==25])]:
        for cap in cfg['drop']:
            for key in (objectives if group=='all' else ['BA']):
                ix=winner(m,key,cap)
                name=None
                if ix is not None:
                    r=m.loc[ix];name=put(r.plan,vectors[r.tech][r.key],r.tech,r.family)
                sel.append(dict(family=group,tech='any',cap=cap,objective=key,plan=name))
    select=pd.DataFrame(sel)
    save(select,'selection')
    def best(cap=0,obj='BA'):
        return select.query('family=="all" and cap==@cap and objective==@obj').iloc[0].plan
    # Factorial contrasts at identical timing, both at incumbent and optimized dates.
    for tech in TECH:
        put('single_'+tech,BASE,tech,'legacy')
        put('factor_'+tech,evals[best()][0],tech,'matched')
    for k in ['late','protect','B193']:
        put(k,cases()[k],'plain','legacy')
    for item in json.loads((TAB/'frozen.json').read_text('utf8')):
        kind=item['kind'];t=item['tech']
        _,q=simulate(np.array([item['pars']]),kind,t)
        put(kind+'_'+t,q[0],t,'dynamic',kind)
    for tech,g in d.groupby('tech'):
        for cl,h in [('strict',g[g.worst<=1e-7]),('all',g)]:
            h=h.sort_values(['BA','Y'],ascending=[True,False])
            h=h[h.Y>h.Y.cummax().shift(fill_value=-np.inf)]
            h=h.copy();h['class']=cl
            nondom.append(h)
    front=pd.concat(nondom)
    save(front,'front')
    fe=front.plan.unique()
    def encode(x):return ' '.join(f'{i+1}/{v:g}' for i,v in enumerate(x) if v)
    save(pd.DataFrame([dict(plan=s,events=encode(vectors[s.split('_')[0]][int(s.split('_')[1])])) for s in fe]),'front_pulses')
    # Find a water-saving compromise that also avoids failure in the historical crop model.
    # Old model cannot represent narrower wetting. Leave it unchanged, including for film.
    for tech in TECH:
        g=d[(d.tech==tech)&(d.worst<=1e-7)&(d.low>0)]
        temp=g.nsmallest(150,'BA')
        for key in ['delta','low']:
            temp=pd.concat([temp,g.nlargest(70,key)])
        temp=pd.concat([temp,g.nsmallest(90,'worst')]).drop_duplicates('plan')
        if not len(temp):continue
        a=old.run(np.repeat(vectors[tech][temp.key],25,0),np.tile(Y,len(temp)))
        r=100*(1-a[:,3].reshape(-1,25)/old.BASE_R[:,3])
        temp=temp.copy();temp['old_max']=r.max(1);temp['old_avg']=r.mean(1)
        summary.append(temp)
        for k,h in enumerate([temp.nsmallest(1,'old_max'),temp[temp.old_max<=0].nsmallest(1,'BA'),
                              temp[temp.old_max<=3].nsmallest(1,'BA')]):
            for _,row in h.iterrows():put(row.plan,vectors[tech][row.key],tech,row.family)
    if summary:save(pd.concat(summary),'legacy_screen')
    for _,row in read('pilot_calendar').iterrows():
        put(row.plan,row.iloc[2:].to_numpy(float),row.tech,'pilot')
    for t in TECH:
        put('match_'+t,evals['pilot_joint_both'][0],t,'matched')
    # All finalists are recalculated. Values are always relative to the matched feedback base.
    b,_=full(BASE)
    records=[];pulses=[]
    for tech in TECH:
        keys=[k for k,v in evals.items() if v[1]==tech]
        xs=np.stack([evals[k][0] for k in keys])
        f,w=TECH[tech]
        a,q=full(xs,film=f,wet=w)
        fee=np.array([cost(tech,evals[k][3]) for k in keys])[:,None]
        judge(a,q,b,fee)
        for i,k in enumerate(keys):
            g=pd.DataFrame({label:v[i] for label,v in a.items()})
            g.insert(0,'year',Y+2000);g.insert(0,'plan',k)
            g['tech']=tech;g['family']=evals[k][2];g['fee']=float(fee[i,0])
            for j in range(4):g['q'+str(j+1)]=q[i,:,ST==j].sum(0)
            intervals=[np.diff(np.flatnonzero(one)) for one in q[i]]
            g['maxdose']=q[i].max(1);g['events']=(q[i]>0).sum(1)
            g['minGap']=[t.min() for t in intervals];g['maxGap']=[t.max() for t in intervals]
            g['grossP']=old.P.sum(1)
            records.append(g)
            for y in Y:pulses.append(dict(plan=k,year=y+2000,pulses=encode(q[i,y])))
    r=pd.concat(records,ignore_index=True)
    # Avoid truncating legacy pulse precision in machine replays: restore from historical archive.
    save(r,'annual');save(pd.DataFrame(pulses),'pulses')
    group=r.groupby('plan')
    sm=group.mean(numeric_only=True)
    sm['tech']=group.tech.first();sm['family']=group.family.first()
    sm['worst']=group.loss.max();sm['low']=group.save.min();sm['p10']=group.save.quantile(.10);sm['p90']=group.save.quantile(.90)
    sm['ok']=group.passNonY.sum()
    for cap in cfg['drop']:
        sm[f'pass{cap}']=(r.passNonY&(r.loss<=cap+1e-7)).groupby(r.plan).sum()
    save(sm.reset_index(),'summary')
    for _,z in select.dropna().iterrows():assert sm.loc[z.plan,f'pass{z.cap:g}']==25,z
    print('feasible designs',len(d),'plans',len(evals))
    print(select.query('family=="all" and objective=="BA"').merge(sm.reset_index(),on='plan')[['cap','plan','save','dB','dI','loss','worst','delta']])
    print(sm.loc[sm.family=='dynamic',['ok','pass0','loss','worst','save']])
def fetch(plan):
    if plan.startswith('single_'):return prior(6)
    if plan in ['late','protect','B193']:return cases()[plan]
    pulses=read('pulses').query('plan==@plan')
    assert len(pulses)==25
    x=np.zeros((25,169))
    for j,line in enumerate(pulses.pulses):
        for pair in line.split():
            day,v=pair.split('/');x[j,int(day)-1]=float(v)
    return x
def finalists():
    s=read('selection')
    h=s[((s.family=='all')&s.cap.isin([0,3]))|((s.cap==0)&(s.objective=='BA')&(s.tech.isin(['plain','both'])))]
    sm=read('summary')
    extras=sm[~sm.plan.isin(s.plan)&sm.family.isin(['four','fixed'])].plan
    return list(dict.fromkeys(['single_plain']+h.plan.dropna().tolist()+extras.tolist()+['roll_both','stage_plain','PI_both_0','roll_plain','stage_both']))
def independent(pilot=False):
    import ac73
    # Calendar-only portability test without claiming identical technology across models.
    sm=read('summary').set_index('plan')
    rows=[];other=[]
    for k in (read('pilot_calendar').plan if pilot else finalists()):
        xs=fetch(k);f,w=TECH[sm.loc[k,'tech']]
        for i,x in enumerate(xs):
            rows.append((k,i+2000,x,70,0))
            if f:rows.append((k+'+M',i+2000,x,77,0))
        a=old.run(xs,Y)
        for i in Y:other.append(dict(plan=k,year=2000+i,oldY=a[i,3],oldB=a[i,1],oldI=a[i,0],oldS=a[i,4]))
    save(pd.DataFrame(other),'original_pilot' if pilot else 'original_check')
    ac73.run(rows,'ac_pilot' if pilot else 'ac_finalists')
if __name__=='__main__':
    if 'ac' in sys.argv:independent('pilot' in sys.argv)
    else:build()
