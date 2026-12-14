"""Finite, deterministic calendars. Refine near the reference-year feasible minima only."""
from itertools import product
from .common import DAY,CFG,BASE,YEAR,LIMITS,Q,STAGES,EPS,np,pd,check
from .adapter import originals,q_of,from_q
from .simulate import simulate

def pareto_mask(frame):
    """For each row, strict Pareto dominance by at least one strictly better coordinate."""
    check(frame.year.nunique()==1,"禁止跨年筛选")
    a=frame[["wf_consumptive_m3_t","cwu_blue_m3_ha","yield_seed_t_ha"]].to_numpy(float)
    check(np.isfinite(a),"目标无效")
    a[:,2]*=-1
    return np.array([not np.any(np.all(a<=x,axis=1)&np.any(a<x,axis=1)) for x in a])

def recommend(frame,limit):
    check(frame.year.nunique()==1,"禁止混合气象年")
    f=frame[frame.status=="valid"]
    b=f[f.scenario==BASE]
    check(len(b)==1,"基准缺失或重复")
    floor=b.yield_seed_t_ha.iloc[0]*(1-limit/100)
    eligible=f[f.yield_seed_t_ha>=floor]
    chosen=eligible.sort_values(["cwu_blue_m3_ha","wf_consumptive_m3_t","yield_seed_t_ha","scenario"],
                                ascending=[True,True,False,True]).iloc[0].copy()
    chosen["loss_limit_pct"]=limit
    chosen["yield_floor_t_ha"]=floor
    chosen["eligible_alternatives"]=len(eligible)-1
    return chosen

class Design:
    def __init__(self):
        self.schedules=originals()
        self.base=q_of(self.schedules[BASE])
        self.index={tuple(x[DAY].round(10)):k for k,x in self.schedules.items()}
        self.info={k:dict(origin="A",experiment="original",parent="",nominal_mm=int(k.split("_")[0][1:]),
                    nominal_N=int(k.split("_N")[1])) for k in self.schedules}
        self.responses=[]
        self.interaction=[]
        self.log=[]
        self.max_rate=max(irr.max() for irr in self.schedules.values())
        f=CFG["grid_factors"]
        self.low=np.array([min(f),min(f),CFG["main_stage_min_factor"],min(f)])
        self.high=max(f)

    def add(self,q,group,parent=""):
        q=np.asarray(q)
        # Respect search ranges. The original A day-rate envelope is not a measured capacity.
        if (q.sum()<min(CFG["joint_totals_mm"])-EPS or np.any(q<self.base*self.low-EPS)
            or np.any(q>self.base*self.high+EPS)):
            return None
        if group not in ("single","interaction") and q.sum()>self.base.sum()+EPS:
            return None
        sched=from_q(q)
        if sched.max()>self.max_rate+EPS:
            return None
        key=tuple(sched[DAY].round(10))
        if key in self.index:
            return self.index[key]
        sid="B%03d"%(len(self.schedules)-11)
        self.index[key]=sid
        self.schedules[sid]=sched
        self.info[sid]=dict(origin="B",experiment=group,parent=parent,nominal_mm=q.sum(),nominal_N=12)
        return sid

    def coarse(self):
        for j,name in enumerate(STAGES):
            for factor in CFG["single_factors"]:
                if j==2:
                    factor=max(factor,self.low[2])
                q=self.base.copy()
                q[j]*=factor
                sid=self.add(q,"single")
                check(sid is not None,"单阶段设计越界")
                self.responses.append([sid,j+1,name,float(factor)])
        for a,b in product([0.9,1,1.1],repeat=2):
            sid=self.add(self.base*[1,a,b,1],"interaction")
            check(sid is not None,"交互设计越界")
            self.interaction.append([sid,a,b])
        for total in CFG["joint_totals_mm"]:
            for f1,f2,f4 in product(CFG["grid_factors"],repeat=3):
                q=self.base*[f1,f2,1,f4]
                q[2]=total-q[0]-q[1]-q[3]
                self.add(q,"fixed" if total==400 else "reduced")

    def refine(self):
        for step in CFG["refine_steps_mm"]:
            frame,_=simulate(YEAR,self.schedules)
            check(frame.status.eq("valid"),"粗筛中出现异常情景")
            for limit in LIMITS:
                winner=recommend(frame,limit)
                self.log.append(dict(year=YEAR,step_mm=step,limit_pct=limit,search_size=len(frame),
                                center=winner.scenario,center_blue_m3_ha=winner.cwu_blue_m3_ha))
                # Local moves keep A's N12 template. Coordinates from another timing must not be mixed.
                if self.info[winner.scenario]["nominal_N"]!=12:
                    winner=recommend(frame[frame.scenario.map(lambda k:self.info[k]["nominal_N"]==12)],limit)
                center=winner[Q].to_numpy(float)
                for sign,k in product([-1,1],range(4)):
                    delta=sign*step*np.eye(4)[k]
                    self.add(center+delta,"refined",winner.scenario)
                    if k!=2:
                        delta[2]=-sign*step
                        self.add(center+delta,"refined_transfer",winner.scenario)
                # A finer one-dimensional scan along the largest stage, down to the previous step.
                if step==CFG["refine_steps_mm"][-1]:
                    for offset in np.arange(2*step,CFG["refine_steps_mm"][0]+step,step):
                        self.add(center-np.eye(4)[2]*offset,"refined",winner.scenario)

    def tables(self):
        meta=[]
        for key,irr in self.schedules.items():
            info=self.info[key]
            n=info["nominal_N"]
            meta.append(dict(scenario=key,**info,applied_mm=irr.sum(),active_days=int((irr>0).sum()),
                max_day_mm=irr.max(),template_blocks=sum(max(1,round(n*f)) for f in [.1,.2,.6,.1]),
                template_block_days=round(168/n),**dict(zip(Q,q_of(irr)))))
        meta=pd.DataFrame(meta)
        rows=pd.DataFrame(self.responses,columns=["scenario","stage_id","perturbed_stage","factor"])
        interactions=pd.DataFrame(self.interaction,columns=["scenario","f2","f3"])
        return meta,rows,interactions,pd.DataFrame(self.log)

if __name__=="__main__":
    ds=Design()
    ds.coarse()
    ds.refine()
    meta,resp,_,log=ds.tables()
    s,_=simulate(YEAR,ds.schedules)
    print(meta.groupby("experiment").size(),len(s))
    print(log.to_string(index=False))
    print(pd.DataFrame([recommend(s,l) for l in LIMITS])[["scenario",*Q,"irrigation_mm","yield_seed_t_ha","cwu_blue_m3_ha","wf_consumptive_m3_t"]])
    print(resp.merge(s)[["perturbed_stage","factor","irrigation_mm","yield_seed_t_ha","wf_consumptive_m3_t"]])
