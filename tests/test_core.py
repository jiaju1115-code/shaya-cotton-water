"""Small artificial fixtures only, never written into the research ledgers."""
import numpy as np
import pandas as pd
import pytest
from member_b.balance import trace, residual, footprint, reattribute
from member_b.design import pareto_mask,recommend
from member_b.common import DAY,ST,BASE,CFG
from member_b.adapter import originals,q_of,from_q,weather,model
from member_b.simulate import simulate

def test_complete_mixing():
    def row(v):
        return np.array([[v]],float)
    # Initial 100 = 50 green + 25 irrigation + 25 capillary. Then add 20, 10, 10.
    stores,out,tag=trace(100,.5,.5,*map(row,(20,10,10,8,12,4)))
    np.testing.assert_allclose(out[0,0],[[4,2,2],[6,3,3],[2,1,1]])
    np.testing.assert_allclose(stores[0,0],[58,29,29])
    assert tag.item()==pytest.approx(20*100/140)

def test_carry_over_and_new_source():
    pe=np.array([[50.,0.]])
    z=np.zeros_like(pe)
    stores,out,tag=trace(50,0,0,pe,z,z,z,np.array([[0.,20.]]),z)
    assert out[0,1,1,0]==10
    assert stores[0,1].sum()==80
    assert tag[0,1]==10

def test_no_double_runoff():
    assert residual(300,302,4,5,0,1,4,2)==0
    assert residual(300,302,4,5,0,1,4,3)==1

def test_sources_and_units():
    x=footprint(300.,120.,6.)
    assert x["wf_blue_m3_t"]==500 and x["wf_green_m3_t"]==200 and x["wf_consumptive_m3_t"]==700
    with pytest.raises(ValueError):
        footprint(300,120,0.)

@pytest.mark.parametrize("v",[-.01,np.nan,110.])
def test_reject_invalid_outflows(v):
    z=np.zeros((1,1))
    with pytest.raises(ValueError):
        trace(100,.5,0,z,z,z,z,z,np.array([[v]]))

@pytest.mark.parametrize("g",[0.,.25,.5,.75,1.])
def test_passive_tag_matches_direct_tracking(g):
    p=np.array([[0.,15.,7.,0.]])
    irr=np.array([[3.,0.,1.,1.]])
    z=np.zeros_like(p)
    flux=(p,irr,z,irr,irr+1.,p/3)
    _,out,tag=trace(100,.5,0,*flux)
    st,actual,_=trace(100,g,.5,*flux)
    b,t=reattribute(out[:,:,:2,1:].sum(axis=(2,3)),out[:,:,:2,0].sum(axis=2),tag,.5,g)
    np.testing.assert_allclose(b,actual[:,:,:2,1:].sum(axis=(2,3)),atol=1e-12)
    np.testing.assert_allclose(t,actual[:,:,:2,0].sum(axis=2),atol=1e-12)
    assert (st>=0).all()

def fixture_options():
    return pd.DataFrame(dict(year=[2015]*5,scenario=[BASE,"dominated","tied","water","higher"],
        status=["valid"]*5, wf_consumptive_m3_t=[100,110,100,102,103],
        cwu_blue_m3_ha=[300,310,300,250,301],yield_seed_t_ha=[5,5,5,4.95,6]))

def test_dominance_and_boundaries():
    x=fixture_options()
    assert pareto_mask(x).tolist()==[True,False,True,True,True]
    assert recommend(x,1).scenario=="water"
    assert recommend(x,0).scenario==BASE
    x.loc[3,"status"]="failed_balance"
    assert recommend(x,1).scenario==BASE

def test_cross_year_forbidden():
    x=fixture_options()
    x.loc[0,"year"]=2016
    with pytest.raises(ValueError):
        pareto_mask(x)
    with pytest.raises(ValueError):
        recommend(x,0)

def test_template_and_calendar():
    b=originals()[BASE]
    assert np.bincount(ST).tolist()==[26,33,76,34]
    assert (DAY[0],DAY[-1])==(100,268)
    assert b.sum()==pytest.approx(400)
    assert originals()["I400_N9"].sum()<400
    q=q_of(b)*[1,.8,1,1]
    irr=from_q(q)
    np.testing.assert_allclose(q_of(irr),q)
    np.testing.assert_array_equal(b[DAY[ST!=1]],irr[DAY[ST!=1]])
    assert np.array_equal(b>0,irr>0)

def test_physics_and_output_instrumentation():
    m=model()
    native,daily=m.run_season(m.d[m.d.Year==2015],400,12)
    x,_,stage,d,b=simulate(2015,{BASE:originals()[BASE]},include_daily=True)
    np.testing.assert_allclose(d.et_mm,[daily[t-1][1] for t in DAY])
    assert x.yield_seed_t_ha.item()==pytest.approx(native["Yseed"])
    assert x.yield_lint_t_ha.item()==pytest.approx(native["Yseed"]*.40)
    assert b.residual_mm.abs().max()<1e-10 and not b.anomaly.any()
    assert stage.wf_consumptive_m3_t.sum()==pytest.approx(x.wf_consumptive_m3_t.item())
    assert np.allclose(d.storage_mm,d.storage_green_mm+d.storage_irrig_mm+d.storage_ground_mm)
    assert d.runoff_mm.isna().all()
