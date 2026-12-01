"""E04 pricing mechanism in an isolated candidate fixture."""
from datetime import timedelta
from canonical_config import read
from pilot.assignment import Registry

UNIVERSE="aether-e04-fixture-v1"
class PricingTrial:
    def __init__(self,universe,pid,region):
        policy=read("contracts/experiment_policy_phase0c.json")
        policy["enrollment_override"]={}
        self.registry=Registry(policy,read("contracts/experiments.json"))
        self.rules=read("config/pricing_experiment_rules.json")
        self.universe=universe;self.pid=pid;self.region=region
        self.store_days=set();self.row=None;self.exposed=False
    def begin_day(self,day,t,emit):
        if self.row is not None:return
        eligible=any(1<=(day-d).days<=7 for d in self.store_days)
        self.row=self.registry.enroll(self.universe,"E04",self.pid,self.region,day,(self.pid,),eligible)
        if self.row:
            r=self.row
            emit("experiment_assigned",t,{"experiment_id":"E04","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"],"unit_type":"player","stratum_id":r.stratum})
    def in_window(self,day):
        return self.row is not None and self.row.day<=day<self.row.day+timedelta(days=self.row.followup_days)
    def store(self,day,t,emit,sid):
        self.store_days.add(day)
        if not self.in_window(day) or self.exposed:return False
        r=self.row;eid=r.unit+":E04:exposure"
        self.registry.expose(r.universe,"E04",r.unit,r.unit,r.variant,day,eid)
        emit("experiment_exposed",t,{"exposure_id":eid,"experiment_id":"E04","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"]},sid)
        self.exposed=True
        return True
    def price(self,sku,day):
        if sku["id"]!=self.rules["sku_id"]:return sku["price_minor"]
        if sku["price_minor"]!=self.rules["control_price_minor"]:raise ValueError("baseline price drift")
        if self.in_window(day) and self.exposed and self.row.variant=="treatment":return self.rules["treatment_price_minor"]
        return sku["price_minor"]
