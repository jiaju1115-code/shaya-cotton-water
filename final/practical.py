"""Tighter pilot screen. Prospective calendars, max 11 d, first by day 50."""
from evaluate import *
def compact():
    # regular starts, slight jitter; progressively larger pulses towards peak demand.
    for n in range(11,16):
        u=sobol(12,36,cfg['seed']+100+n)
        first=np.floor(24+27*u[:,0])
        last=np.floor(148+6*u[:,1])
        days=np.rint(first[:,None]+(last-first)[:,None]*np.linspace(0,1,n))
        days[:,1:-1]+=np.rint(3*u[:,2:n]-1.5)
        days[:,-2]=np.maximum(days[:,-2],last-np.floor(4+5*u[:,17]))
        dose=np.clip(np.rint((345+55*u[:,18]**.45)[:,None]/n+(u[:,19:19+n]-.5)*11),23,42)
        dose[:,-2:]=np.rint(32+10*u[:,34:36])
        for _ in range(36):
            mask=dose.sum(1)>400
            if not mask.any():break
            dose[mask,np.argmax(dose[mask,:-2],axis=1)]-=1
        ok=(np.diff(days).min(1)>=4)&(np.diff(days).max(1)<=11)&(dose.min(1)>=23)&(dose.sum(1)<=400)
        q=np.zeros((ok.sum(),169))
        q[np.arange(ok.sum())[:,None],days[ok].astype(int)-1]=dose[ok]
        yield q
def pilot():
    x=np.vstack(list(compact()))
    print('compact',len(x),flush=True)
    b,_=full(BASE)
    records=[];choices={}
    for tech,(f,w) in TECH.items():
        block=[]
        for j in range(0,len(x),512):
            z=x[j:j+512]
            a,q=full(np.broadcast_to(z[:,None,:],(len(z),25,169)),film=f,wet=w)
            judge(a,q,b,cost(tech))
            block.append(stats(a))
        g=pd.concat(block,ignore_index=True)
        g['key']=np.arange(len(g))
        u=g[(g.fail==0)&(g.worst<1e-7)&(g.low>0)]
        print(tech,len(u),u.save.max(),flush=True)
        if len(u)==0:continue
        a=old.run(np.repeat(x[u.key],25,0),np.tile(Y,len(u)))
        loss=100*(1-a[:,3].reshape(-1,25)/old.BASE_R[:,3])
        u=u.copy();u['old_max']=loss.max(1);u['old_avg']=loss.mean(1)
        u['tech']=tech;records.append(u)
        for key,j in [('best',u.nsmallest(1,'BA')),('joint',u[u.old_max<=1e-7].nsmallest(1,'BA')),
                      ('stable',u.nsmallest(1,'old_max'))]:
            if len(j):
                i=j.key.iloc[0];choices[f'pilot_{key}_{tech}']=(tech,x[i])
                print(key,int(i),round(j.save.iloc[0],2),round(j.old_max.iloc[0],2),flush=True)
    tab=pd.concat(records)
    save(tab,'shortlist')
    save(pd.DataFrame([dict(plan=k,tech=t,**{str(i+1):v for i,v in enumerate(z)}) for k,(t,z) in choices.items()]),'pilot_calendar')
    info=dict(n=len(x),per=max(np.diff(z.nonzero()[0]).max() for z in x))
    print(info)
    (TAB/'pilot_size.json').write_text(json.dumps(info,default=int),'utf8')
if __name__=='__main__':pilot()
