"""Remaining experiment mechanism batch: isolated candidate fixtures."""
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from acquisition import stable_id
from canonical_config import read
from pilot.assignment import Registry

def universe_for(exp):return f"aether-{exp.lower()}-fixture-v1"
def utc(d):return datetime(d.year,d.month,d.day,tzinfo=timezone.utc)
def odds(p,m):
    if not 0<=p<=1 or m<=0:raise ValueError("invalid probability")
    return p*m/(1-p+p*m)
def registry():
    policy=read("contracts/experiment_policy_phase0c.json");policy["enrollment_override"]={}
    return Registry(policy,read("contracts/experiments.json"))
class PlayerTrial:
    def __init__(self,exp,pid,region,consent,device):
        if exp not in ("E08","E09","E11"):raise ValueError("not a player trial")
        self.exp=exp;self.pid=pid;self.region=region;self.u=universe_for(exp);self.consent=consent;self.device=device
        self.reg=registry();self.cfg=read("config/experiment_batch_rules.json")[exp];self.row=None;self.exposed=False;self.opened=False
    def assign(self,day,s,eng,emit):
        if self.row:return
        recent=any(1<=(day-d).days<=7 for d in s.recent_days)
        eligible={"E08":recent and s.level<10,"E09":self.consent and eng.activated(s) and s.last_active is not None and 7<=(day-s.last_active).days<=29,"E11":self.device=="low" and day>s.registered_on and recent}[self.exp]
        self.row=self.reg.enroll(self.u,self.exp,self.pid,self.region+":"+self.device if self.exp=="E11" else self.region,day,(self.pid,),eligible)
        if self.row:
            r=self.row;emit("experiment_assigned",utc(day),{"experiment_id":self.exp,"unit_id":r.unit,"variant":r.variant,"protocol_version":"batch-fixture-v1","unit_type":"player","stratum_id":r.stratum})
            if self.exp=="E09" and r.variant=="treatment":
                t=utc(day)+timedelta(seconds=2);props={"campaign_id":self.cfg["campaign_id"]}
                self.expose(day,t,emit,None);emit("notification_sent",t+timedelta(seconds=1),props)
                if eng.draw(s,"e09_optout",day)<self.cfg["optout_probability"]:
                    self.consent=False;emit("notification_opted_out",t+timedelta(seconds=2),props)
                elif eng.draw(s,"e09_open",day)<self.cfg["open_probability"]:
                    self.opened=True;emit("reactivation_opened",t+timedelta(seconds=2),props)
    def in_window(self,day):return self.row is not None and self.row.day<=day<self.row.day+timedelta(days=self.row.followup_days)
    def expose(self,day,t,emit,sid):
        if self.exposed or not self.in_window(day):return False
        r=self.row;eid=self.pid+":"+self.exp+":exposure"
        self.reg.expose(self.u,self.exp,r.unit,self.pid,r.variant,day,eid)
        emit("experiment_exposed",t,{"experiment_id":self.exp,"unit_id":r.unit,"variant":r.variant,"protocol_version":"batch-fixture-v1","exposure_id":eid},sid)
        self.exposed=True;return True
    def treated(self,day):return self.in_window(day) and self.exposed and self.row.variant=="treatment"
    def activity_multiplier(self,day):
        return self.cfg["open_activity_odds_multiplier"] if self.exp=="E09" and self.opened and self.row.day==day else 1
    def quest_gold(self,day):
        return self.cfg["treatment_quest_gold"] if self.treated(day) else self.cfg["quest_gold"]
    def crash_probability(self,day,base):
        return base*self.cfg["crash_multiplier"] if self.treated(day) else base
    def latency(self,day):return self.cfg["optimized_latency_ms"] if self.treated(day) else self.cfg["base_latency_ms"]

class ClusterPlan:
    def __init__(self,exp,events,seed):
        if exp not in ("E10","E12"):raise ValueError("not cluster trial")
        self.exp=exp;self.u=universe_for(exp);self.seed=seed
        self.anchor=date(2025,10,1) if exp=="E10" else date(2025,11,1)
        self.stop=self.anchor+timedelta(days=14 if exp=="E10" else 28)
        self.cfg=read("config/experiment_batch_rules.json")[exp];self.reg=registry()
        servers={};registered={};level=defaultdict(lambda:1);recent=set();members=set()
        for e in sorted(events,key=lambda x:(x["event_timestamp"],x["event_id"])):
            t=datetime.fromisoformat(e["event_timestamp"])
            if t>=utc(self.anchor):break
            p=e["player_id"];n=e["event_name"];v=e["properties"]
            if n=="account_created":servers[p]=v["server_id"];registered[p]=t.date()
            elif n=="player_level_up":level[p]=v["new_level"]
            elif n=="level_started" and self.anchor-timedelta(days=7)<=t.date():recent.add(p)
            elif n=="guild_joined":members.add(p)
            elif n=="guild_left":members.discard(p)
        grouped=defaultdict(list)
        for p in sorted(recent):
            if p not in servers or registered[p]+timedelta(days=45)<self.anchor:continue
            if exp=="E10" and (level[p]<8 or p in members):continue
            grouped[servers[p]].append(p)
        self.rows={};self.member_rows={};self.exposed=set()
        for server,people in sorted(grouped.items()):
            r=self.reg.enroll(self.u,exp,server,"small" if len(people)<5 else "medium" if len(people)<20 else "large",self.anchor,people,True)
            self.rows[server]=r
            for p in people:self.member_rows[p]=r
    def assignments(self):
        t=utc(self.anchor);out=[]
        for server,r in sorted(self.rows.items()):
            props={"experiment_id":self.exp,"unit_id":server,"variant":r.variant,"protocol_version":"batch-fixture-v1","unit_type":"server","stratum_id":r.stratum}
            out.append({"event_id":stable_id(self.u,self.seed,self.exp,server,"assignment"),"universe_id":self.u,"scenario_id":"S01","player_id":None,"platform":None,"game_version":None,"region":None,"event_name":"experiment_assigned","schema_version":1,"session_id":None,"event_timestamp":t.isoformat(),"ingested_at":(t+timedelta(seconds=1)).isoformat(),"properties":props})
        return out
    def stop_for(self,p,default):return max(default,self.stop) if p in self.member_rows else default
    def treated(self,server,day):return self.anchor<=day<self.stop and server in self.rows and self.rows[server].variant=="treatment"
    def expose(self,p,day,t,emit,sid):
        if p not in self.member_rows or p in self.exposed or not self.anchor<=day<self.stop:return False
        r=self.member_rows[p];eid=p+":"+self.exp+":exposure"
        self.reg.expose(self.u,self.exp,r.unit,p,r.variant,day,eid)
        emit("experiment_exposed",t,{"experiment_id":self.exp,"unit_id":r.unit,"variant":r.variant,"protocol_version":"batch-fixture-v1","exposure_id":eid},sid)
        self.exposed.add(p);return True

def campaign_cap(exp,plan,server,day,canonical):
    if exp!="E12":return canonical
    c=read("config/experiment_batch_rules.json")["E12"];anchor=date(2025,11,1)
    if day<anchor:return min(canonical,c["old_cap"])
    if plan and plan.treated(server,day) and day<anchor+timedelta(days=c["stagger_days"]):return min(canonical,c["first_cap"])
    return min(canonical,c["final_cap"])
