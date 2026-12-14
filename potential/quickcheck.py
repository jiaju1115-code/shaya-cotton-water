"""Portable smoke test against pinned public examples. No optimization or test-set fitting."""
from core import *
from control import prefix_test
from adjoint import check_grad
from member_b.balance import trace
src=ROOT/'published' if (ROOT/'published').exists() else RES
def quick():
    check_inputs()
    z=pd.read_csv(src/'comparison_summary.csv').set_index('plan')
    fixed=pd.read_csv(src/'fixed_calendar.csv')
    for name in ['base','B193','budget0','protected0','protected3','protected_evap0']:
        f,d=frame(fixed[name].to_numpy(),IDX,e=.85 if 'evap' in name else 1.)
        vals=compare(f)
        for k in ['I','B_m3ha','Y','saveB','mean_loss','worst_loss','dS']:
            np.testing.assert_allclose(vals[k],z.loc[name,k],atol=1e-7)
    weights=pd.read_csv(src/'locked_rules.csv',float_precision='round_trip')
    from policy import PARAM,execute
    h=weights.query("family=='mpc' and limit==0 and objective=='meanB' and stock==1")
    r=execute(np.repeat(h[PARAM].to_numpy(),25,axis=0),IDX,'mpc')
    np.testing.assert_allclose(r[:,1].mean()*10,z.loc['mpc0','B_m3ha'],atol=1e-7)
    prefix_test()
    if src!=RES:check_grad()
    else:print('Precomputed gradient and numerical checks in results/checks.json')
    print('Fixed and causal replays match the archived comparison.')
if __name__=='__main__':quick()
