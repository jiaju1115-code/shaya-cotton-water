"""Offline acceptance tests. No refitting or model downloads."""
from operating import *
def check():
    for prefix,base in [('', 'single_plain'),('pair_',PULSE)]:
        h=read(prefix+'annual')
        assert (h.groupby('plan').year.nunique()==25).all()
        assert not h.duplicated(['plan','year']).any()
        assert (h[['BA','IA','Y','E','T','BE','BT','G','DP','S','WF']].min()>-1e-6).all()
        assert h.CC.max()<=.98+1e-8 and h.HI.max()<=.4+1e-8
        assert (h[['err','errA','errG']].abs().max()<1e-7).all()
        assert abs(h.IA+h.Pe+h.offP-h.DA-h.BA-h.GA).max()<1e-6
        assert abs((h.BA+h.GA)*10/h.Y-h.WF).max()<1e-5
        assert abs(h.BT+h.BE+h.offBE-h.BA).max()<1e-6
        assert abs(h.ET-h.initET-h.newET-h.rainET).max()<1e-6
        m=read('pair_results' if prefix else 'summary').set_index('plan')
        for col in ['Y','IA','BA','dI','dB','delta','save','loss','WF']:
            assert (h.groupby('plan')[col].mean()-m[col]).abs().max()<1e-5
        assert (h.leach+1e-6>=h.IA*h.LR).all()
        for row in read(prefix+'selection').dropna(subset=['plan']).itertuples():
            a=m.loc[row.plan]
            assert a.ok==25 and a.worst<=row.cap+1e-6
        b,_=full(BASE if not prefix else regular())
        for k in ([base,'plain_19988','both_22385','roll_both','PI_both_0'] if not prefix else [PULSE,TRIAL,COMBO,BEST,SIMPLE]):
            f,w=TECH[m.loc[k,'tech']]
            r,q=full(getx(k) if prefix else fetch(k),film=f,wet=w)
            judge(r,q,b)
            for col in ['BA','IA','Y','S','loss','WF','dB','dI','passNonY']:
                assert np.allclose(h.loc[h.plan==k,col].values,r[col][0],rtol=0,atol=2e-6),(k,col)
        print(prefix or 'history',len(h),'annual rows, max residual (mm)',h.errA.abs().max())
    for table in ['salt_year','pulse_salt']:
        z=read(table)
        assert z.err.abs().max()<1e-6
        assert abs(z.kg0+z.kg_in-z.kg_out-z.kg_next).max()<1e-4
        assert (z.loc[(z.rule!='LR')&z.bracketed,'ECpeak_proxy']<=7.70001).all()
        print(table,'max residual (kg/ha)',z.err.abs().max())
    for key in ['ac_reference','ac_finalists','ac_pilot','ac_paired','challenge_sentinel']:
        a=read(key)
        assert a.balance.abs().max()<.31 and (a.saltIn-a.saltEnd-a.saltOut).abs().max()<.003
        assert abs(a.Y*.85-a.dry).max()<.002 and a.CC.max()<=1
    c=read('challenge');assert (c.failed>=1).all() and len(c)==188
    bound=read('bounds')
    assert (bound.gap>0).all() and bound.lower.is_monotonic_decreasing
    for file in ['income','pulse_income']:
        a=read(file);assert (a.expected>=0).all() and abs(a.break_even-a.fee-a.delta).max()<1e-5
    # A perturbed future must not alter the controller's actions through the perturbation date.
    for kind in ['one','stage','rain','roll']:
        params=sobol(3,10,731217)
        q=[]
        for change in [False,True]:
            met=[np.repeat(a[0,:,None],len(params),1) for a in [old.PC,old.ET0,COLD,HOT]]
            if change:met[0][72:]+=7;met[1][72:]*=.5
            q.append(crop(0,np.zeros(len(params),int),met=met,policy=Control(params,kind))[1])
        assert np.array_equal(q[0][:,:73],q[1][:,:73])
    print('All paired-account, controller, constraint and readback checks passed.')
    print(read('pair_results').set_index('plan').loc[[PULSE,TRIAL,COMBO,BEST],['BA','IA','Y','dB','dI','save','delta']].round(3).to_string())
if __name__=='__main__':check()
