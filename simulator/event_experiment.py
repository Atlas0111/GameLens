"""E07 server-randomized event availability with frozen pre-event eligibility."""
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from acquisition import stable_id
from canonical_config import read
from pilot.assignment import Registry
UNIVERSE="aether-e07-fixture-v1"
ANCHOR=date(2025,1,10)
STOP=ANCHOR+timedelta(days=28)
def utc(day):return datetime(day.year,day.month,day.day,tzinfo=timezone.utc)
class EventPlan:
    def __init__(self,events,seed):
        self.rules=read("config/event_experiment_rules.json")
        policy=read("contracts/experiment_policy_phase0c.json");policy["enrollment_override"]={}
        self.registry=Registry(policy,read("contracts/experiments.json"))
        self.seed=seed;self.servers={};registered={};levels=defaultdict(lambda:1);recent=set()
        for e in sorted(events,key=lambda x:(x["event_timestamp"],x["event_id"])):
            t=datetime.fromisoformat(e["event_timestamp"])
            if t>=utc(ANCHOR):break
            p=e["player_id"];n=e["event_name"];v=e["properties"]
            if n=="account_created":self.servers[p]=v["server_id"];registered[p]=t.date()
            elif n=="player_level_up":levels[p]=v["new_level"]
            elif n=="level_started" and ANCHOR-timedelta(days=7)<=t.date()<ANCHOR:recent.add(p)
        members=defaultdict(list)
        for p in sorted(recent):
            if p in self.servers and registered[p]+timedelta(days=45)>=ANCHOR and levels[p]>=10:members[self.servers[p]].append(p)
        self.rows={};self.member_rows={}
        for server,people in sorted(members.items()):
            stratum="small" if len(people)<5 else "medium" if len(people)<20 else "large"
            r=self.registry.enroll(UNIVERSE,"E07",server,stratum,ANCHOR,people,True)
            self.rows[server]=r
            for p in r.members:self.member_rows[p]=r
        self.exposed=set()
    def assignments(self):
        out=[]
        for server,r in sorted(self.rows.items()):
            props={"experiment_id":"E07","unit_id":server,"variant":r.variant,"protocol_version":self.rules["version"],"unit_type":"server","stratum_id":r.stratum}
            t=utc(ANCHOR)
            out.append({"event_id":stable_id(UNIVERSE,self.seed,"E07",server,"assignment"),"universe_id":UNIVERSE,"scenario_id":"S01","player_id":None,"platform":None,"region":None,"game_version":None,"event_name":"experiment_assigned","schema_version":1,"session_id":None,"event_timestamp":t.isoformat(),"ingested_at":(t+timedelta(seconds=1)).isoformat(),"properties":props})
        return out
    def stop_for(self,p,default):
        return max(default,STOP) if p in self.member_rows else default
    def available(self,server,day):
        r=self.rows.get(server)
        return r is not None and r.variant=="treatment" and ANCHOR<=day<ANCHOR+timedelta(days=14)
    def expose(self,p,day,t,emit,sid):
        r=self.member_rows.get(p)
        if r is None or p in self.exposed or not ANCHOR<=day<ANCHOR+timedelta(days=14):return False
        eid=p+":E07:exposure"
        self.registry.expose(UNIVERSE,"E07",r.unit,p,r.variant,day,eid)
        emit("experiment_exposed",t,{"experiment_id":"E07","unit_id":r.unit,"variant":r.variant,"protocol_version":self.rules["version"],"exposure_id":eid},sid)
        self.exposed.add(p);return True
