"""Isolated E05 store navigation candidate."""
from datetime import timedelta
from canonical_config import read
from pilot.assignment import Registry

UNIVERSE="aether-e05-fixture-v1"
class NavigationTrial:
    def __init__(self,universe,pid,region):
        policy=read("contracts/experiment_policy_phase0c.json");policy["enrollment_override"]={}
        self.registry=Registry(policy,read("contracts/experiments.json"))
        self.rules=read("config/navigation_experiment_rules.json")
        self.u=universe;self.pid=pid;self.region=region;self.row=None;self.exposed=False
    def begin_day(self,day,t,emit,state,ever_paid):
        if self.row is not None:return
        eligible=not ever_paid and any(1<=(day-d).days<=7 for d in state.recent_days)
        self.row=self.registry.enroll(self.u,"E05",self.pid,self.region,day,(self.pid,),eligible)
        if self.row:
            r=self.row;emit("experiment_assigned",t,{"experiment_id":"E05","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"],"unit_type":"player","stratum_id":r.stratum})
    def in_window(self,day):
        return self.row is not None and self.row.day<=day<self.row.day+timedelta(days=self.row.followup_days)
    def store(self,day,t,emit,sid):
        if not self.in_window(day) or self.exposed:return False
        r=self.row;eid=r.unit+":E05:exposure"
        self.registry.expose(r.universe,"E05",r.unit,r.unit,r.variant,day,eid)
        emit("experiment_exposed",t,{"exposure_id":eid,"experiment_id":"E05","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"]},sid)
        self.exposed=True
        return True
    def treated(self,day):
        return self.in_window(day) and self.exposed and self.row.variant=="treatment"
    def surface(self,day):
        return self.rules["treatment_surface"] if self.treated(day) else self.rules["control_surface"]
    def discovers(self,day,u):
        if not 0<=u<1:raise ValueError("invalid draw")
        p=self.rules["treatment_discovery_probability"] if self.treated(day) else self.rules["control_discovery_probability"]
        return u<p
