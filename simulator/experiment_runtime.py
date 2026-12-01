"""E01 bounded treatment integration; original protocol window, no approval."""
from datetime import date,timedelta
from canonical_config import read
from pilot.assignment import Registry

UNIVERSE="aether-e01-fixture-v1"
class E01:
    def __init__(self,universe,pid,region,day,forced_arm=None):
        policy=read("contracts/experiment_policy_phase0c.json")
        policy["enrollment_override"]={} # original windows only; candidate extension not approved
        self.rules=read("config/treatment_rules.json")
        self.registry=Registry(policy,read("contracts/experiments.json"))
        self.row=self.registry.enroll(universe,"E01",pid,region,day,(pid,),True)
        self.arm=forced_arm if self.row and forced_arm else self.row.variant if self.row else None
        self.forced=forced_arm is not None
        self.exposed=False
    def assign(self,t,emit):
        if self.row:
            r=self.row
            emit("experiment_assigned",t,{"experiment_id":"E01","unit_id":r.unit,"variant":self.arm,"protocol_version":self.rules["version"],"unit_type":"player","stratum_id":r.stratum})
    def expose(self,day,t,emit,sid):
        if self.row is None or self.exposed or day>self.row.day+timedelta(days=self.row.followup_days):return False
        r=self.row;eid=r.unit+":E01:exposure"
        if not self.forced:self.registry.expose(r.universe,"E01",r.unit,r.unit,self.arm,day,eid)
        emit("experiment_exposed",t,{"exposure_id":eid,"experiment_id":"E01","unit_id":r.unit,"variant":self.arm,"protocol_version":self.rules["version"]},sid)
        self.exposed=True
        return True
    def simplified(self):
        return self.exposed and self.arm=="treatment"
    def version(self,default):
        return self.rules["e01"]["treatment_tutorial_version"] if self.simplified() else default
    def omit_redundant(self,state,steps):
        # completed_steps is an internal cursor through the baseline steps, not observed count.
        # No fake tutorial step completion event is emitted.
        if self.simplified() and state.completed_steps<len(steps) and steps[state.completed_steps]==self.rules["e01"]["removed_step"]:
            state.completed_steps+=1
