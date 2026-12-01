"""Isolated E06 season reward ladder candidate."""
from datetime import timedelta
from math import exp
from canonical_config import read
from pilot.assignment import Registry

UNIVERSE="aether-e06-fixture-v1"
class PassTrial:
    def __init__(self,universe,pid,region):
        policy=read("contracts/experiment_policy_phase0c.json");policy["enrollment_override"]={}
        self.registry=Registry(policy,read("contracts/experiments.json"))
        self.rules=read("config/pass_experiment_rules.json")
        self.u=universe;self.pid=pid;self.region=region;self.row=None;self.exposed=False
    def begin_day(self,day,t,emit,state,eligible):
        if self.row is not None:return
        eligible=eligible and any(1<=(day-d).days<=7 for d in state.recent_days)
        self.row=self.registry.enroll(self.u,"E06",self.pid,self.region,day,(self.pid,),eligible)
        if self.row:
            r=self.row
            emit("experiment_assigned",t,{"experiment_id":"E06","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"],"unit_type":"player","stratum_id":r.stratum})
    def in_window(self,day):
        return self.row is not None and self.row.day<=day<self.row.day+timedelta(days=self.row.followup_days)
    def expose(self,day,t,emit,sid):
        if not self.in_window(day) or self.exposed:return False
        r=self.row;eid=r.unit+":E06:exposure"
        self.registry.expose(r.universe,"E06",r.unit,r.unit,r.variant,day,eid)
        emit("experiment_exposed",t,{"exposure_id":eid,"experiment_id":"E06","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"]},sid)
        self.exposed=True
        return True
    def treated(self,day):
        return self.in_window(day) and self.exposed and self.row.variant=="treatment"
    def reward_tier(self,day):
        return self.rules["treatment_reward_tier"] if self.treated(day) else self.rules["control_reward_tier"]
    def purchase_probability(self,day,sku,base,owns_cosmetic):
        if not 0<=base<=1:raise ValueError("invalid base probability")
        if sku!="battle_pass" or owns_cosmetic or not self.treated(day):return base
        factor=exp(self.rules["pass_purchase_log_odds_bonus"])
        return base*factor/(1-base+base*factor)
