"""Transfer check using all listed trials. Calibration diagnostic is kept separate."""
from plant import *
def three(x,y,ac):
    rr,di=old.run(x,y,detail=True)
    orig=dict(zip(old.COLS,rr.T))
    orig['ET']=orig['E']+orig['T']
    orig['CC']=np.full(len(y),old.cc.max())
    orig['HI']=np.full(len(y),.4)
    for j in range(4):
        orig['CC'+str(j+1)]=np.full(len(y),old.cc[ST==j].mean())
        orig['K'+str(j+1)]=di[:,ST==j,8].mean(1)
    a,_=crop(x,y)
    ar,_=crop(rounded(x),y)
    data=[]
    for model,r in [('original',orig),('feedback',a),('AC73',ac),('rounded',ar)]:
        z=pd.DataFrame({k:np.asarray(r[k]) for k in 'I Y E T ET HI CC CC1 CC2 CC3 CC4 K1 K2 K3 K4'.split()})
        z['model']=model;z['year']=y+2000;data.append(z)
    return pd.concat(data,ignore_index=True)
def validate():
    ac=read('ac_reference')
    rows,x=field()
    df=three(x,rows.year.to_numpy()-2000,ac.loc[ac.plan.str.startswith('trial')].sort_values('plan'))
    df['key']=np.tile(rows.index,4)
    df=df.merge(rows[['site','arm','Y','ET']],left_on='key',right_index=True,suffixes=('','obs'))
    df['split']=np.where(df.key<3,'fit','transfer')
    # Derive a transfer scale with and without the pre-set plausibility interval.
    train=df.query("model=='feedback' and split=='fit'")
    wp=21.5*(train.Y@train.Yobs)/(train.Y@train.Y)
    fit=df.query("model=='feedback'").copy()
    fit['model']='scale_fit';fit.Y*=np.clip(wp,15,21.5)/21.5
    print('unconstrained WP equivalent',wp)
    df=pd.concat([df,fit])
    save(df,'validation')
    score=[]
    for (model,split),g in df.groupby(['model','split']):
        for key in ['Y','ET']:
            err=g[key]-g[key+'obs']
            score.append(dict(model=model,split=split,n=len(g),target=key,bias=err.mean(),MAE=err.abs().mean(),RMSE=np.sqrt((err**2).mean()),WPfit=wp))
    save(pd.DataFrame(score),'scores')
    # Ambiguous date and text/table discrepancy in the publication.
    x[0,(pd.Timestamp('20190624').dayofyear-100)]=0
    x[0,(pd.Timestamp('20190807').dayofyear-100)]=30
    alt,_=crop(x,rows.year.to_numpy()-2000)
    temp=rows[['year','arm','Y','ET']].copy()
    temp.loc[[3,4],'Y']=[6.81,6.83];temp['Ysim']=alt['Y'];temp['ETsim']=alt['ET']
    save(temp,'extraction_sensitivity')
    out=[]
    for key,x in cases().items():
        h=three(x,Y,ac.query('plan==@key'))
        h['plan']=key;out.append(h)
    c=pd.concat(out,ignore_index=True)
    c=c.merge(c[c.plan=='base'][['model','year','Y']],on=['model','year'],suffixes=('','base'))
    c['loss']=100*(1-c.Y/c.Ybase)
    save(c,'models')
    print(c[c.plan=='late'].groupby('model').loss.agg(['mean','min','max',lambda x:sum(x<=0)]))
    # Stress episodes, rewatering and duration with equal removed-and-replaced water.
    w={}
    for j in range(4):
        for f in [.2,.5,1.]:
            a=BASE.copy();a[ST==j]*=1-f
            w[f'cut{j+1}_{f}']=a
            if j<3:
                z=a.copy();z[ST==3]+=(400-z.sum())*BASE[ST==3]/BASE[ST==3].sum()
                w[f'refill{j+1}_{f}']=z
    for k,idx in [('long',np.arange(75,96)),('short',np.arange(63,126,3))]:
        a=BASE.copy();a[idx]*=1-42/a[idx].sum();a[ST==3]+=42*BASE[ST==3]/BASE[ST==3].sum()
        w[k]=a
    hist=[]
    for k,x in {'base':BASE,**w}.items():
        b,_=full(x)
        f=pd.DataFrame({t:v[0] for t,v in b.items()});f['year']=Y+2000;f['plan']=k;hist.append(f)
    save(pd.concat(hist),'stress')
    assert ac.balance.abs().max()<.31 and (ac.saltIn-ac.saltOut-ac.saltEnd).abs().max()<.003
if __name__=='__main__':validate()
