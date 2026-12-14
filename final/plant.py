"""Feedback model. Vectorised over schedules and climates. Water depths in mm."""
from inputs import *
cfg=json.loads((HERE/'design.json').read_text(encoding='utf8'))
COST=cfg['farmer']
STLEN=np.bincount(ST)
def offseason(field):
    z=D[field]
    return D.assign(v=z.where(D.DOY>268,0)).groupby('Year').v.sum().values+np.roll(
        D.assign(v=z.where(D.DOY<100,0)).groupby('Year').v.sum().values,-1)
OFFP=offseason('PRECTOTCORR')
OFFET=offseason('ET0')
def stress(v,lo,hi,f):
    z=np.clip((v-lo)/(hi-lo),0,1)
    return 1-np.expm1(f*z)/np.expm1(f) if f else 1-z
def settings(options):
    return {**cfg['physics'],**options}
def crop(x,y,*,film=0,wet=0,policy=None,detail=False,**options):
    p=settings(options)
    y=np.asarray(y,int)
    n=len(y)
    q=np.broadcast_to(x,(n,169)).astype(float).T.copy(order='C')
    rain,etr,low,high=(v[y].T.copy(order='C') for v in [old.PC,old.ET0,COLD,HOT])
    if 'met' in p:rain,etr,low,high=p['met']
    # Two patches of the evaporating layer. Wet fraction does not change water delivered to roots.
    fw=p['wet']-.1*wet*p['gain']
    transmission=.30-film*.70*(.83-.75)/.75*p['gain']
    zero=np.zeros(n)
    cc=zero.copy(); bio=zero.copy(); d=zero+p['d0']
    hw=zero.copy(); hd=zero.copy(); seed=zero.copy()
    tag=zero+1; g=zero.copy()
    cmax=zero.copy(); damaged=zero.copy(); memory=zero.copy()
    bud=zero.copy(); fruit=zero.copy(); hi=zero.copy()
    acc=np.zeros((9,n))
    ksums=np.zeros((4,n));csums=ksums.copy()
    record=[]
    cap=1000*(.30-p['wp'])*old.Z
    assert p['d0']<=cap[0]
    if policy is not None:policy.reset(n)
    for t in range(169):
        if policy is not None:
            q[t]=policy.act(t,d,cap[t],cc,etr,rain)
        a=q[t]; j=ST[t]; et=etr[t]
        b=300-d
        vol=b+a+rain[t]
        tag=tag*b/vol
        g=(g*b+rain[t])/vol
        dp=np.maximum(0,vol-300)
        dr=300-vol+dp
        u=dr/cap[t]
        ke=stress(u,.20,.70,3.)
        ks=stress(u,p['psto'],1,p['shape'])
        sen=stress(u,.75,1,2.5)
        # Water and accumulated heat constrain establishment. Missed days cannot be backdated.
        if t<26:
            seed+=np.clip(((low[t]+high[t])/2-12)/6,0,1)*ke
            new=(cc==0)&(seed>=p['emerge']*.75)&(t>=p['emerge']-1)
            cc=np.where(new,6*180000/1e8,cc)
        memory=np.where(u>.75,memory+1,np.maximum(0,memory-2))
        if t<116:
            # Integrate the two branches of the AquaCrop canopy expansion curve in effective time.
            cx=p['canopy']
            z=np.exp(p['cgc']*ke)
            v=cc*z
            cc=np.where(cc>=cx/2,cx-(cx-cc)/z,
                        np.where(v<=cx/2,v,cx-.25*cx*cx/np.maximum(v,1e-10)))
        if t>=135:
            h=lambda day: max(0,1-.05*np.expm1(3.33*.02917*day/(p['canopy']+2.29)))
            cc*=h(t-134)/h(t-135)
        loss=p['memory']*(1-sen)*np.minimum(1,memory/5)
        cc*=1-loss
        damaged+=loss
        cmax=np.maximum(cmax,cc)
        # The shallow reservoirs determine evaporation demand; the common column pays the flux once.
        hw=np.maximum(0.,hw-rain[t]-a/fw); hd=np.maximum(0.,hd-rain[t])
        pot=1.1*et*(1-cc)*transmission
        ew=np.minimum(26-hw,pot*np.minimum(1,(26-hw)/17))
        ed=np.minimum(26-hd,pot*np.minimum(1,(26-hd)/17))
        ev=fw*ew+(1-fw)*ed
        tr=1.1*cc*et*ks
        scale=np.minimum(1,np.maximum(0,cap[t]-dr)/np.maximum(ev+tr,1e-12))
        ev*=scale;tr*=scale;hw+=ew*scale;hd+=ed*scale
        d=dr+ev+tr
        bio+=.01*p['wpstar']*tr/np.maximum(.1,et)*(p['ratio'] if t>=63 else 1)
        if j==1:bud+=np.sqrt(ke*ks)/STLEN[1]
        if 63<=t<115:
            poll=stress(u,.85,1,0)
            thermal=np.clip((low[t]-10)/5,0,1)*np.clip((48-high[t])/5,0,1)
            fruit+=poll*thermal*cc/52/p['canopy']
        if t>=63:
            # A new reproductive sink can only be formed in the flowering window.
            # Actual HI is developed incrementally and capped by surviving sites.
            sites=np.minimum(1,3*fruit*(.5+.5*bud))
            fill=np.where(t<135,ks,1-p['sink']*(1-ks))
            hi=np.minimum(p['hi']*sites,hi+p['hi']*fill/105)
        ksums[j]+=ks;csums[j]+=cc
        for k,val in enumerate([ev,tr,dp,tag*ev,tag*tr,g*ev,g*tr,g*dp,tag*dp]):
            acc[k]+=val
        if detail:record.append(np.stack([a,rain[t],300-d,ev,tr,dp,cc,ks,ke,bio,hi,fruit,tag,g,bud]))
    e,tr,dp,ie,it,re,rt,rd,idd=acc
    s=300-d
    r=dict(I=q.sum(0),S0=zero+300-p['d0'],S=s,DP=dp,E=e,T=tr,ET=e+tr,M=bio,HI=hi,Y=bio*hi/.85,
           CC=cmax,buds=bud,fruit=fruit,damage=damaged,initET=ie+it,rainET=re+rt,
           newET=e+tr-ie-it-re-rt,Pe=rain.sum(0),runoff=old.P[y].sum(1)-rain.sum(0),
           Is=tag,Rs=g,IE=ie,IT=it,RE=re,RT=rt,RD=rd,ID=idd)
    for k in range(4):
        r['K'+str(k+1)]=ksums[k]/STLEN[k]
        r['CC'+str(k+1)]=csums[k]/STLEN[k]
    r['err']=s-r['S0']-r['I']-r['Pe']+e+tr+dp
    assert np.max(abs(r['err']))<1e-8 and np.min(q)>-1e-9 and np.min(s)>p['wp']*1000-1e-8
    if detail:return r,q.T,np.array(record).transpose(2,0,1)
    return r,q.T
DAILY='I Pe S E T DP CC K Kexp M HI fruit initial rain buds'.split()
def join(r,years=Y,*,start=None,**options):
    """A row is a whole strategy through consecutive years. Exact fixed point of the tracer map."""
    p=settings(options); n=len(years)
    a={k:v.reshape(-1,n) for k,v in r.items()}
    s=a['S']; P=OFFP[years]; startstore=a['S0']
    spill=np.maximum(0,s+P-300)
    avail=s+P-spill
    # Aggregate winter precipitation, then evaporation, blue refill and a separate leaching event.
    # Late drying after leaching creates the selected spring deficit out of the same winter ET demand.
    e=np.minimum(np.maximum(0,OFFET[years]*p['offK']-p['d0']),avail-1000*p['wp'])
    refill=300-avail+e
    lr=p['ec']/(5*7.7-p['ec'])/p['eff']
    need=lr/(1-lr)*(a['I']+refill)
    leach=need+p['extra']
    assert lr<1
    water=300+leach
    alpha=a['Is']*s/(s+P)*(avail-e)/water
    beta=(a['Rs']*s+P)/(s+P)*(avail-e)/water
    def advance(f):
        for i in range(n):f=f*alpha[:,i]+beta[:,i]
        return f
    f=advance(0)/(1-alpha.prod(1)) if start is None else np.full(len(s),start)
    fs=[]
    for i in range(n):
        fs.append(f);f=f*alpha[:,i]+beta[:,i]
    f0=np.stack(fs,1);f1=alpha*f0+beta
    if start is None:assert np.max(abs(f-f0[:,0]))<1e-10
    g=a['Is']*f0+a['Rs']
    go=(g*s+P)/(s+P)
    ge=a['RE']+a['IE']*f0
    gt=a['RT']+a['IT']*f0
    gd=a['RD']+a['ID']*f0
    gw=go*e+f1*p['d0']
    a.update(f0=f0,f1=f1,GE=ge,GT=gt,BE=a['E']-ge,BT=a['T']-gt,G=ge+gt,B=a['ET']-ge-gt,
             offP=0*s+P,offE=e+p['d0'],offBE=e+p['d0']-gw,offG=gw,refill=refill,leach=leach,
             winterI=refill+leach,IA=a['I']+refill+leach,DA=a['DP']+leach+spill,
             greenDP=gd+go*spill+f1*leach,greenS1=g*s,LR=lr+0*s)
    a.update(BA=a['B']+a['offBE'],GA=a['G']+gw)
    a['errA']=a['IA']+P+a['Pe']-a['BA']-a['GA']-a['DA']
    a['errG']=startstore*(f0-f1)+a['Pe']+P-a['GA']-a['greenDP']
    assert max(abs(a[k]).max() for k in ['errA','errG'])<1e-7
    for key,v in [('WF',a['BA']+a['GA']),('BWF',a['BA']),('GWF',a['GA']),('seasonWF',a['ET'])]:
        a[key]=v*10/np.maximum(1e-10,a['Y'])
    a['margin']=1000*COST['price']*a['Y']-10*COST['water']*a['IA']
    return a
def full(x,years=Y,**kwargs):
    r,q=crop(
        np.broadcast_to(x,(*np.shape(x)[:-2],len(years),169)).reshape(-1,169),
        np.tile(years,len(x) if np.ndim(x)==3 else 1),**kwargs)
    return join(r,years,**kwargs),q.reshape(-1,len(years),169)
