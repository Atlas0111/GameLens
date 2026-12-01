"""Acquisition and identity fixture for canonical foundation; isolated universe."""
from bisect import bisect_right
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from itertools import accumulate
import json
from canonical_config import GameConfig,read,stamp
from agent_engine import uniform

UNIVERSE="aether-acquisition-fixture-v1"
def weighted(draw,items,weights):
    c=list(accumulate(weights));return items[min(bisect_right(c,draw*c[-1]),len(items)-1)]
def event_time(d,h,m=0):
    return datetime(d.year,d.month,d.day,h,m,tzinfo=timezone.utc)
def stable_id(*args):
    return sha256(json.dumps(args,separators=(",",":")).encode()).hexdigest()
class Acquisition:
    def __init__(self,seed=202601,universe=UNIVERSE,scenario=None):
        self.scenario=scenario
        self.g=GameConfig();self.c=read("config/acquisition_rules.json");self.seed=seed;self.u=universe
        self.channels={r["id"]:r for r in self.c["registered_channel_mix"]}
        self.days=[self.g.start+timedelta(days=i) for i in range((self.g.stop-self.g.start).days)]
        monthly=read("config/pilot.json")["registration_weights"]
        self.weights=[monthly[(d.year-self.g.start.year)*12+d.month-self.g.start.month] for d in self.days]
        assert set(self.c["region_weights"])==set(self.g.game["regions"])
        assert set(self.c["platform_weights"])==set(self.g.game["platforms"])
        assert all(0<x["install_conversion"]<=1 and x["weight"]>0 for x in self.channels.values())
    def draw(self,key,name,d="",i=0):
        return uniform(self.seed,self.u,key,"acquisition:"+name,d,i)
    def dimensions(self):
        return {"dim_channel":[dict(universe_id=self.u,channel_id=k,channel_name=v["name"],paid=v["paid"]) for k,v in self.channels.items()],
                "dim_campaign":[dict(universe_id=self.u,campaign_id=k+"_baseline",channel_id=k,valid_from=stamp(self.g.start),valid_to=stamp(self.g.stop)) for k in self.channels]}
    def generate(self,n,order=None):
        events=[]
        def emit(name,t,p,platform,region,props):
            events.append({"event_id":stable_id(self.u,self.seed,name,t.isoformat(),p,props),"universe_id":self.u,"scenario_id":self.scenario.tag(name,t.date(),props) if self.scenario else "S01","player_id":p,"platform":platform,"game_version":self.g.version_at(t.date())["id"],"region":region,"event_name":name,"schema_version":1,"session_id":None,"event_timestamp":t.isoformat(),"ingested_at":(t+timedelta(seconds=1)).isoformat(),"properties":props})
        def install(t,p,platform,region,identity,iid,channel,kind):
            emit("install_attributed",t,p,platform,region,{"install_id":iid,"identity_id":identity,"channel_id":channel,"campaign_id":channel+"_baseline","attribution_type":kind})
        def link(t,p,platform,region,identity,iid):
            emit("account_linked",t,p,platform,region,{"identity_id":identity,"platform_id":platform,"install_id":iid})
        for i in (range(n) if order is None else order):
            p=f"p{i:07d}"
            d=weighted(self.draw(p,"registration"),self.days,self.weights)
            channel=weighted(self.draw(p,"channel"),list(self.channels),self.scenario.channel_weights(d,self.channels) if self.scenario else [x["weight"] for x in self.channels.values()])
            region=weighted(self.draw(p,"region"),list(self.c["region_weights"]),list(self.c["region_weights"].values()))
            platform=weighted(self.draw(p,"platform"),list(self.c["platform_weights"]),list(self.c["platform_weights"].values()))
            j=0
            while self.draw(p,"conversion",d,j)>=self.channels[channel]["install_conversion"]:
                identity=f"{p}-unlinked-{j}"
                install(event_time(d,7),None,platform,region,identity,identity+"-install",channel,"initial")
                j+=1
            identity=p+"-identity";iid=p+"-install"
            install(event_time(d,8),None,platform,region,identity,iid,channel,"initial")
            emit("account_created",event_time(d,9),p,platform,region,{"registration_source":channel,"account_type":"standard","server_id":f"s{int(self.draw(p,'server')*self.g.game['servers']):03d}","consent":self.draw(p,"consent")<self.c["consent_probability"]})
            link(event_time(d,9,1),p,platform,region,identity,iid)
            later=d+timedelta(days=7)
            if later<self.g.stop and self.draw(p,"reinstall")<self.c["reinstall_probability"]:
                install(event_time(later,10),p,platform,region,identity,p+"-reinstall","organic","reinstall")
            later=d+timedelta(days=14)
            if later<self.g.stop and self.draw(p,"cross_platform")<self.c["cross_platform_probability"]:
                other=[x for x in self.g.game["platforms"] if x!=platform]
                alt=other[int(self.draw(p,"cross_platform_choice")*len(other))]
                secondary=p+"-secondary";sid=secondary+"-install"
                install(event_time(later,10),None,alt,region,secondary,sid,"organic","cross_platform")
                link(event_time(later,10,1),p,alt,region,secondary,sid)
        return sorted(events,key=lambda e:(e["event_timestamp"],e["event_id"]))
    def spend(self,n):
        return [dict(universe_id=self.u,date_key=d.isoformat(),channel_id=k,campaign_id=k+"_baseline",region_id=r,
                     spend_minor=round(v["dev_daily_budget_minor"]*n/self.c["dev_budget_registration_target"]*weight*self.weights[i]*(self.scenario.budget(d) if self.scenario else 1)))
                for i,d in enumerate(self.days) for k,v in self.channels.items() if v["paid"] for r,weight in self.c["region_weights"].items()]

def project(events,as_of_exclusive,universe=UNIVERSE):
    """Replay verified identity events at fixed UTC cutoff; reject conflicts."""
    players={};history={};identities={};installs={};initial={};seen={}
    for e in sorted(events,key=lambda x:(x["event_timestamp"],x["event_id"])):
        if e["universe_id"]!=universe:raise ValueError("mixed universe")
        t=datetime.fromisoformat(e["event_timestamp"])
        if t>=as_of_exclusive or datetime.fromisoformat(e["ingested_at"])>=as_of_exclusive:continue
        eid=e["event_id"]
        if eid in seen:
            if seen[eid]!=e:raise ValueError("conflicting event ID")
            continue
        seen[eid]=e
        name=e["event_name"];p=e["player_id"];v=e["properties"];ts=e["event_timestamp"]
        if name=="account_created":
            if p in players:raise ValueError("duplicate account")
            players[p]=dict(universe_id=universe,player_id=p,registered_at=ts,registration_region_id=e["region"],registration_platform_id=e["platform"],server_id=v["server_id"],account_type=v["account_type"])
            history[p]=dict(universe_id=universe,player_id=p,valid_from=ts,valid_to=None,region_id=e["region"],platform_id=e["platform"],consent=v["consent"],server_id=v["server_id"])
        elif name=="install_attributed":
            iid=v["install_id"];identity=v["identity_id"];kind=v["attribution_type"]
            if iid in installs:raise ValueError("duplicate install")
            if kind=="reinstall":
                if identity not in identities or identities[identity][-1]["player_id"]!=p or p not in players:raise ValueError("unverified reinstall")
            else:
                if identity in identities or p is not None or kind not in ("initial","cross_platform"):raise ValueError("invalid anonymous identity")
                identities[identity]=[dict(universe_id=universe,identity_id=identity,valid_from=ts,valid_to=None,player_id=None,platform_id=e["platform"])]
            if identities[identity][-1]["platform_id"]!=e["platform"]:raise ValueError("identity platform mismatch")
            installs[iid]=dict(universe_id=universe,install_id=iid,identity_id=identity,player_id=p,installed_at=ts,channel_id=v["channel_id"],campaign_id=v["campaign_id"],region_id=e["region"],attribution_type=kind,is_initial_attribution=False)
        elif name=="account_linked":
            iid=v["install_id"];identity=v["identity_id"]
            if p not in players or iid not in installs or identity not in identities:raise ValueError("orphan link")
            r=installs[iid];old=identities[identity][-1]
            if r["identity_id"]!=identity or old["platform_id"]!=v["platform_id"] or v["platform_id"]!=e["platform"] or old["player_id"] is not None or old["valid_from"]>=ts:raise ValueError("invalid link")
            if r["attribution_type"]=="initial":
                if p in initial:raise ValueError("second initial attribution")
                initial[p]=iid;r["is_initial_attribution"]=True
            elif p not in initial:raise ValueError("secondary before initial")
            old["valid_to"]=ts;identities[identity].append(dict(old,valid_from=ts,valid_to=None,player_id=p))
            r["player_id"]=p
        else:raise ValueError("unsupported event")
    return {"dim_player":list(players.values()),"dim_player_history":list(history.values()),"dim_identity":[r for rows in identities.values() for r in rows],"fact_install":list(installs.values())}
