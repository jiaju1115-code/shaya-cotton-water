"""Conservative three-source ledger, with a passive tag for initial water."""
import numpy as np
from .common import EPS, check

def split(available, flux):
    check(np.isfinite(available)&(available>=0),"来源池非有限或负值")
    total=available.sum(axis=-1)
    check((total>0)&(flux>=0)&(flux<=total),"水池为空、出流非法或超额")
    return available / total[...,None]

def trace(initial, green, gw, pe, infiltrated, cr, evap, trans, drainage):
    """Arrays have axes (scenario, day). No adjustment to the externally calculated storage."""
    check(0<=green<=1 and 0<=gw<=1 and initial>0,"初始水源不合法")
    flows=np.stack((pe,infiltrated,cr),axis=-1)
    losses=np.stack((evap,trans,drainage),axis=-1)
    check(np.isfinite(flows)&(flows>=0)&np.isfinite(losses)&(losses>=0),"通量缺测或为负")
    n,days=pe.shape
    pools=np.tile(initial*np.array([green,(1-green)*(1-gw),(1-green)*gw]),(n,1))
    tag=np.full(n,float(initial))
    stores=np.empty_like(flows)
    out=np.empty((n,days,3,3),float)
    initial_et=np.empty((n,days))
    for t in range(days):
        available=pools+flows[:,t]
        withdrawal=losses[:,t].sum(axis=-1)
        f=split(available,withdrawal)
        out[:,t]=losses[:,t,:,None]*f[:,None,:]
        pools=available-out[:,t].sum(axis=1)
        stores[:,t]=pools
        # This overlapping tag is not a fourth physical source. It carries all pre-season water.
        share=tag/available.sum(axis=1)
        initial_et[:,t]=share*(evap[:,t]+trans[:,t])
        tag=tag-share*withdrawal
    check(stores>=0,"来源储水量为负")
    check(np.abs(out.sum(axis=-1)-losses)<=EPS,"逐出流分解不闭合")
    check((initial_et>=0)&(initial_et<=evap+trans+EPS),"初始水标记异常")
    check(initial_et.sum(axis=1)<=initial+EPS,"初始水耗用越界")
    return stores,out,initial_et

def residual(start, end, pe, infiltration, cr, e, t, dp):
    return (end-start)-(pe+infiltration+cr-e-t-dp)

def footprint(blue_mm,green_mm,yield_seed):
    check(np.isfinite(yield_seed)&(yield_seed>0),"非正籽棉产量")
    b,g=10*blue_mm,10*green_mm
    return dict(cwu_blue_m3_ha=b,cwu_green_m3_ha=g,wf_blue_m3_t=b/yield_seed,
                wf_green_m3_t=g/yield_seed,wf_consumptive_m3_t=(b+g)/yield_seed)

def reattribute(blue,green,initial_et,g0,g1):
    """Change only labels. Arguments are volumes in m³/ha."""
    shift=(g1-g0)*initial_et
    return blue-shift,green+shift
