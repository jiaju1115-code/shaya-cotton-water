"""Additional operational comparator. The archived 400 mm file is still the main reference."""
from practical import *
def regular():
    x=np.zeros(169)
    x[52:152:9]=400/12
    return rounded(x)
def batch(z,f,w,b,b0):
    a,x=full(np.broadcast_to(z[:,None,:],(len(z),25,169)),film=f,wet=w)
    judge(a,x,b,cost(list(TECH)[2*w+f]))
    g=stats(a)
    g['deficit']=np.maximum(0,b['S']-a['S']).max(1)
    g['deficit0']=np.maximum(0,b0['S']-a['S']).max(1)
    g['safe0']=(a['S']>=b0['S']-1e-7).all(1)
    g['count']=(z>0).sum(1)
    g['limit']=np.maximum.reduce([np.maximum(0,b['K'+str(j)]-a['K'+str(j)]-.03).max(1) for j in [1,2,3]])
    return g
def refine_pool(z,d,rng):
    top=[]
    for maxloss in [0,2,5]:
        for penalty in [0,1]:
            score=d.BA+np.maximum(0,d.worst-maxloss)*5+5*d.deficit+1.8*d.fail+penalty*4*d.deficit0
            top.extend(score.nsmallest(24).index)
    p=z[rng.choice(np.unique(top),size=2304)].copy()
    for a in p:
        for _ in range(rng.integers(1,6)):
            i,j=rng.choice(np.flatnonzero(a),2,replace=False)
            k=rng.integers(1,5)
            if rng.random()<.4:
                dst=i+rng.choice([-k,k])
                if dst in range(153) and not a[dst]:
                    a[dst]=a[i];a[i]=0
            else:
                if a[i]-k>=23 and a[j]+k<=42:
                    a[i]-=k
                    if rng.random()<.8:a[j]+=k
        if a.sum()<400 and rng.random()<.6:
            j=rng.choice(np.flatnonzero(a))
            a[j]+=min(400-a.sum(),rng.integers(1,6),42-a[j])
    a=np.unique(p,axis=0)
    return a[[np.diff(row.nonzero()[0]).max()<=11 and np.diff(row.nonzero()[0]).min()>=4 for row in a]]
def robust(tech):
    b,_=full(regular());b0,_=full(BASE)
    f,w=TECH[tech];seed=cfg['seed']+522
    rng=np.random.default_rng(seed)
    z=np.vstack([regular(),*compact()])
    tab=[];xx=[]
    for it in range(6):
        if it>0:z=refine_pool(np.vstack(xx),pd.concat(tab,ignore_index=True),rng)
        d=pd.concat([batch(z[i:i+512],f,w,b,b0) for i in range(0,len(z),512)],ignore_index=True)
        d['step']=it
        tab.append(d);xx.append(z)
        print(tech,it,len(d),d[(d.fail==0)&(d.worst<=1e-7)].save.max(),flush=True)
    g=pd.concat(tab,ignore_index=True);x=np.vstack(xx)
    g['idx']=np.arange(len(x));g['tech']=tech
    subset=g[(g.fail==0)&(g.worst<=10+1e-7)]
    baseline=old.run(regular(),Y)
    y=[]
    for i in range(0,len(subset),512):
        a=old.run(np.repeat(x[subset.idx[i:i+512]],25,axis=0),np.tile(Y,len(subset[i:i+512])))
        loss=100*(1-a[:,3].reshape(-1,25)/baseline[:,3])
        y.append(loss.max(1))
    g.loc[subset.index,'oldWorst']=np.concatenate(y)
    np.savez_compressed(CACHE/f'pair_{tech}.npz',x=x.astype(np.uint8))
    g.to_pickle(CACHE/f'pair_{tech}.pkl')
def select():
    acc=[];trace=[];choices={'pulse':(regular(),'plain')}
    for t in TECH:
        g=pd.read_pickle(CACHE/f'pair_{t}.pkl')
        x=np.load(CACHE/f'pair_{t}.npz')['x'].astype(float)
        choices['same_'+t]=(regular(),t)
        if t in ['film','both']:
            # Predefined physical mapping, same as in the main engine. Old model
            # has no wet-patch representation, so leave that process unchanged.
            h=g[(g.fail==0)&(g.worst<=1e-7)&(g.low>0)].copy()
            for gain in [1.,.5]:
                yy=old.run(np.repeat(x[h.idx],25,0),np.tile(Y,len(h)),e=1-gain*.7*.08/.75/.3)
                h['oldFilm'+str(gain)]=(100*(1-yy[:,3].reshape(-1,25)/old.run(regular(),Y)[:,3])).max(1)
            a,_=full(np.broadcast_to(x[h.idx,None,:],(len(h),25,169)),film=1,wet=int(t=='both'),gain=.5)
            h['weakY']=(100*(1-a['Y']/full(regular())[0]['Y'])).max(1)
            save(h,'conditional_'+t)
            for hh in [h[h['oldFilm1.0']<=0],h[(h['oldFilm0.5']<=0)&(h.weakY<=0)],h[(h['oldFilm1.0']<=0)&(h.worst<=-1)]]:
                if len(hh):
                    j=hh.BA.idxmin()
                    choices[t+'-'+str(j)]=(x[j],t)
        for i,h in g.groupby('step'):
            trace.append(dict(tech=t,step=i,n=len(h),feasible=((h.fail==0)&(h.worst<=1e-7)).sum(),best=h[(h.fail==0)&(h.worst<=1e-7)].BA.min()))
        for cap in cfg['drop']:
            eligible=g[(g.fail==0)&(g.worst<=cap+1e-7)]
            for rule,h in [('feedback',eligible),('dual',eligible[eligible.oldWorst<=cap+1e-7]),('stock',eligible[eligible.safe0])]:
                for obj in (objectives if rule=='feedback' else ['BA']):
                    if len(h):
                        j=winner(h,obj,cap)
                        name=t+'-'+str(j)
                        choices[name]=(x[j],t)
                        r=g.loc[j].to_dict()
                    else:name=None;r={}
                    acc.append(dict(rule=rule,plan=name,cap=cap,objective=obj,**{**r,'tech':t}))
            if cap==0:
                for j in eligible[eligible.oldWorst<=1e-7].nlargest(1,'low').index:choices[t+'-'+str(j)]=(x[j],t)
    save(pd.DataFrame(acc),'pair_selection')
    save(pd.DataFrame(trace),'pair_search')
    save(pd.DataFrame([dict(plan=k,tech=t,**{str(i+1):v for i,v in enumerate(z)}) for k,(z,t) in choices.items()]),'pair_calendar')
    table(choices)
def table(choices):
    from uncertainty import MGT,ALT,BLUE,PICK
    sm=read('summary').set_index('plan')
    for k in [MGT,ALT,BLUE,PICK,'plain_23243','roll_both']:
        choices[k]=(fetch(k),sm.loc[k,'tech'])
    hist=[]
    b,_=full(regular());base0,_=full(BASE)
    for k,(x,t) in choices.items():
        f,w=TECH[t]
        a,q=full(x,film=f,wet=w)
        judge(a,q,b,cost(t,'roll' if k=='roll_both' else ''))
        a['legacyOK']=(a['S']>=base0['S']-1e-7)&(a['Y']>=base0['Y']-1e-7)
        df=pd.DataFrame({var:v[0] for var,v in a.items()})
        df['plan']=k;df['tech']=t;df['year']=Y+2000;hist.append(df)
    df=pd.concat(hist);save(df,'pair_annual')
    g=df.groupby('plan')
    m=g.mean(numeric_only=True)
    m['low']=g.save.min();m['worst']=g.loss.max();m['ok']=g.passNonY.sum();m['tech']=g.tech.first()
    m['bothPass']=g.legacyOK.sum()
    save(m.reset_index(),'pair_results')
    print(m.query('ok==25 and worst<1e-7').nlargest(5,'save')[['save','worst','low','dB','dI','bothPass']])
def getx(k):
    h=read('pair_calendar').set_index('plan')
    return h.loc[k].iloc[1:].values.astype(float)
def extra():
    import ac73
    s=read('pair_selection')
    h=s.query('cap==0 and objective=="BA"').dropna(subset=['plan'])
    keys=list(dict.fromkeys(['pulse']+h.plan.tolist()))
    for t in ['film','both']:
        g=read('conditional_'+t)
        for hh in [g[g['oldFilm1.0']<=0],g[(g['oldFilm0.5']<=0)&(g.weakY<=0)],g[(g['oldFilm1.0']<=0)&(g.worst<=-1)]]:
            if len(hh):keys.append(t+'-'+str(hh.nsmallest(1,'BA').idx.iloc[0]))
    rows=[]
    for k in dict.fromkeys(keys):
        x=getx(k)
        for mul in ([70,77] if k.startswith(('both-','film-')) else [70]):
            rows.extend((k+('+M' if mul==77 else ''),2000+i,x,mul,0.) for i in Y)
    ac73.run(rows,'ac_paired')
if __name__=='__main__':
    if 'select' in sys.argv:select()
    elif 'ac' in sys.argv:extra()
    else:
        for t in sys.argv[1:] or TECH:robust(t)
