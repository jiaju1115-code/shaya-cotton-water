from core import *
import shutil
def certify():
    check_inputs()
    assert not (PE<0).any() and np.all(PE<=P+1e-10)
    rows=[]
    for label,a in {**O,'B193':np.zeros(367)}.items():
        if label=='B193':a[DAY]=B193
        r,day=run(a[DAY],IDX,detail=True)
        for i,y in enumerate(YRS):
            z,q=m.simulate(weather(y),a)
            q=np.array(q)
            err=np.max(abs(day[i][:,[1,2,3,8,10,11,12]]-q[:,[6,2,1,3,5,10,7]]))
            rows.append([label,y,a.sum(),err,abs(z['Yseed']-r[i,3]),abs(r[i,18])])
    df=pd.DataFrame(rows,columns=['plan','year','I','max_daily_error','yield_error','balance'])
    assert df.iloc[:,3:].to_numpy().max()<1e-8
    save(df,'audit.csv')
    original=pd.read_csv(REF/'examples/paired_calendars.csv')
    for label,a in [('I400_N12',BASE),('B193',B193)]:
        old=original[original.scenario==label].sort_values('year')
        assert np.max(abs(old.cwu_blue_m3_ha.values-run(a,IDX)[:,1]*10))<1e-7
    gap=TT/(.65*170*Z)
    assert gap.max()<.5 and (EE/17).max()<1
    r=run(BASE,IDX,causal_rain=True)
    w=pd.DataFrame(dict(year=YRS,P=P.sum(1),Pe=PE.sum(1),causal_Pe=PC.sum(1),
          maximum_day_reassignment=abs(PE-PC).max(1),Y=BASE_R[:,3],causal_Y=r[:,3],
          B=BASE_R[:,1]*10,causal_B=r[:,1]*10,offseason_rain=[np.nan]+[m.d.loc[((m.d.Year==y-1)&(m.d.DOY>268))|((m.d.Year==y)&(m.d.DOY<100)),'PRECTOTCORR'].sum() for y in YRS[1:]]))
    for j in range(4):w['Pe'+str(j+1)]=PE[:,ST==j].sum(1)
    save(w,'rain_audit.csv')
    # Prefix rain cannot depend on suffix. Block total conservation applies to whole 10-d blocks.
    for t in [100,126,173,232,268]:
        v=RAW.copy();v[:,t:]=0
        np.testing.assert_array_equal(causal(v)[:,:t-99],PC[:,:t-99])
    stamp=dict(parent=CFG['parent'],design=sha(ROOT/'design.json'),source=sha(REF/'member_a/run_model.py'),
               cap=CAP,Q=Q.tolist(),qmax=QMAX.tolist(),max_T_slope=gap.max(),max_E_slope=(EE/17).max(),
               seasonal_clip_guard=(gap.max()+.5),max_error=df.max_daily_error.max(),baseline=BASE_R.mean(0).tolist())
    for name in ['readback.json','A_reproduction.csv']:
        p=REF/'build/audit'/name
        if p.exists():shutil.copyfile(p,RES/('parent_'+name))
    print(stamp)
    (RES/'audit.json').write_text(json.dumps(stamp,indent=2))
def bounds():
    rows=[]
    for i in IDX:
        cost=1/U[i];order=np.argsort(cost); maxy=TT[i]*U[i]
        for pct in L:
            order=np.argsort(cost)
            goal=BASE_R[i,3]*(1-pct/100)
            acc=np.cumsum(maxy[order])-maxy[order]
            used=np.minimum(maxy[order],np.maximum(0.,goal-acc))
            assert abs(used.sum()-goal)<1e-9
            tr=cost[order]@used
            g=150+PE[i].sum()
            # A lower stock of 130 mm and proportional outflows bound the accessible green fraction.
            lb=max(0.,tr-g*(1-np.exp(-tr/130.)),tr*.5*np.exp(-PE[i].sum()/130))
            # A second, time-weighted bound using the upper envelope of the green concentration.
            minblue=.5*np.cumprod(130/(130+PE[i]))
            order=np.argsort(cost*minblue)
            prev=np.cumsum(maxy[order])-maxy[order]
            lb2=(cost*minblue)[order]@np.clip(goal-prev,0,maxy[order])
            rows.append([YRS[i],pct,goal,tr,g,max(0,tr-g)*10,lb*10,lb2*10,max(lb,lb2)*10,
                         100*(1-max(lb,lb2)/BASE_R[i,1])])
    save(pd.DataFrame(rows,columns='year limit targetY minT green_supply simple_lb mix_lb timed_lb LB_m3ha saving_ceiling'.split()),'bounds.csv')
if __name__=='__main__':certify();bounds()
