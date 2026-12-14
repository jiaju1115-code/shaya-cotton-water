"""Pre-specified limits and a causal pulse controller."""
from plant import *
from scipy.stats import qmc
TECH={'plain':(0,0),'film':(1,0),'wet':(0,1),'both':(1,1)}
def cost(tech,controller=''):
    f,w=TECH[tech]
    return f*COST['film']+w*COST['wet']+(controller!='')*COST['feedback']+(controller=='roll')*COST['forecast']
def judge(a,q,b,fee=0):
    """All comparisons are against the same years and parameters."""
    # Baseline failure gives an undefined percentage and never qualifies as a successful pair.
    loss=100*(1-a['Y']/np.where(b['Y']>1e-8,b['Y'],np.nan))
    saveb=100*(1-a['BA']/b['BA'])
    dx=q>1e-6
    dd=np.diff(np.maximum.accumulate(dx*np.arange(1,170),axis=2),axis=2)
    gear=(q.max(2)<=cfg['pulse'][1]+1e-7)&(np.where(dx,q,99).min(2)>=cfg['pulse'][0]-1e-7)&(
        np.where(dd>0,dd,999).min(2)>=cfg['gap'])&dx[:,:,:cfg['first_by']].any(2)&~dx[:,:,cfg['last_day']:].any(2)
    minK=np.minimum.reduce([a['K'+str(j)]-b['K'+str(j)] for j in [1,2,3]])
    minC=np.minimum.reduce([a['CC'+str(j)]-b['CC'+str(j)] for j in [1,2,3]])
    agr=(minK>=-cfg['K_tolerance']-1e-8)&(minC>=-cfg['C_tolerance']-1e-8)
    stock=a['S']>=b['S']-1e-7
    quota=(a['I']<=cfg['budget']+1e-7)&(a['leach']>=a['LR']*a['IA']-1e-7)
    ok=gear&agr&stock&quota
    a.update(gear=gear,agr=agr,stock=stock,quota=quota,passNonY=ok,minK=minK,minC=minC,
        loss=loss,save=saveb,saveI=100*(1-a['IA']/b['IA']),delta=a['margin']-b['margin']-fee,
        dB=10*(b['BA']-a['BA']),dI=10*(b['IA']-a['IA']))
def stats(a):
    m={k:a[k].mean(1) for k in 'BA IA BWF WF Y I E T S save saveI loss delta dB dI'.split()}
    m.update(worst=a['loss'].max(1),low=a['save'].min(1),ok=a['passNonY'].sum(1),fail=(~a['passNonY']).sum(1),
             gapS=(~a['stock']).sum(1),gear=(~a['gear']).sum(1),gapK=(~a['agr']).sum(1))
    return pd.DataFrame(m)
def sobol(n,d,seed):
    return qmc.Sobol(d,scramble=True,seed=seed).random_base2(n)
class Control:
    def __init__(self,pars,kind):
        self.pars=pars;self.kind=kind
    def reset(self,n):
        z=np.repeat(self.pars,n//len(self.pars),axis=0)
        self.thr=.14+z[:,:4]*.69
        if self.kind=='one':self.thr[:]=self.thr[:,:1]
        self.dose=np.round(23+z[:,4]*19)
        self.first=np.round(24+z[:,5]*30).astype(int)
        self.end=np.round(148+5*z[:,6]).astype(int)
        self.tail=np.round(34+8*z[:,7])
        self.budget=np.round(339+61*z[:,8])
        self.reserve=np.round(4+4*z[:,9])
        self.used=np.zeros(n);self.last=np.full(n,-100)
    def act(self,t,d,z,cc,et,rain):
        # Only observations through the end of t-1. Tail funding is reserved at planting.
        day=t+1
        k=self.thr[:,ST[t]]
        allow=(day-self.last>=4)&(day<=self.end-self.reserve-4)
        fire=(d>=k*z)
        amount=np.minimum(self.dose,np.maximum(23,np.rint(d)))
        if self.kind=='roll' and t>=3:
            # Three-day receding horizon. Persistence for ET0, 1/3 of past 3-day rain total
            # over horizon. Choose the least pulse minimising underfill and excess storage loss.
            demand=(.26+.84*cc)*et[t-3:t].mean(0)-rain[t-3:t].mean(0)/3
            best=np.full_like(d,np.inf)
            for v in [0,23,30,36,42]:
                deficit=np.maximum(d-v,0)
                score=.12*v+np.maximum(0,v-d)
                for _ in range(3):
                    deficit=np.maximum(0,deficit+demand)
                    score=score+np.maximum(0,deficit-k*z)**2/10
                choose=(score<best)&(v<=self.dose)
                best=np.where(choose,score,best)
                amount=np.where(choose,v,amount)
            fire=amount>0
        if self.kind=='rain' and t>=2:
            fire&=(rain[t-2:t].sum(0)<2)|(d>.68*z)
        q=np.where(allow & ((day==self.first)|((day>self.first)&fire)),
                   np.minimum(np.maximum(23,amount),self.budget-2*self.tail-self.used),0)
        q=np.where((day==self.end)|(day==self.end-self.reserve),self.tail,q)
        q=np.where(q>=23,q,0)
        self.used+=q;self.last=np.where(q>0,day,self.last)
        return q
def simulate(pars,kind,tech,years=Y,**opts):
    f,w=TECH[tech]
    x=np.broadcast_to(0.,(len(pars),len(years),169))
    return full(x,years,policy=Control(pars,kind),film=f,wet=w,**opts)
def tune():
    # No end-of-split off-season rainfall from the subsequent holdout enters ranking:
    # mask the last seasonal bridge in the score. Rank using season B (source = fixed 50%
    # green for this training proxy), not the circular tracer, which uses later seasons.
    records=[]; chosen=[]
    for tech in ['plain','both','film','wet']:
        for kind in ['one','stage','rain','roll']:
            p=sobol(10,10,cfg['seed']+37)
            ix=np.arange(len(p))
            for split,yrs in [('train',Y[:15]),('validation',Y[15:20])]:
                b,_=full(BASE,yrs)
                a,q=simulate(p[ix],kind,tech,yrs)
                judge(a,q,b)
                proxy=(a['ET']-a['rainET']-.5*a['initET']).mean(1)
                score=proxy+500*(~a['passNonY']).sum(1)+50*np.maximum(0,a['loss'].max(1))
                rank=np.lexsort((ix,score))
                for v in rank[:16]:
                    records.append(dict(tech=tech,mode=kind,split=split,index=ix[v],score=score[v],train_proxy=proxy[v],
                                        worst=a['loss'][v].max(),passNonY=a['passNonY'][v].sum(),n=len(yrs)))
                ix=ix[rank[:32 if split=='train' else 1]]
            chosen.append(dict(tech=tech,kind=kind,index=int(ix[0]),pars=p[ix[0]].tolist()))
    save(pd.DataFrame(records),'tuning')
    (TAB/'frozen.json').write_text(json.dumps(chosen,indent=2),'utf8')
if __name__=='__main__':tune()
