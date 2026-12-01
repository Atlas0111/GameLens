"""Deterministic observed-session social overlay; no fabricated peers."""
from collections import defaultdict
from datetime import datetime,timedelta
from acquisition import stable_id
from agent_engine import uniform
from canonical_config import read

def schedule_social(events,seed,universe,cluster_plan=None,scenario=None):
    cfg=read("config/liveops_rules.json");servers={};sessions={};unlocks={};active=set();crashed=set()
    for e in sorted(events,key=lambda r:(r["event_timestamp"],r["event_id"])):
        p=e["player_id"];sid=e["session_id"];name=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"])
        if name=="account_created":servers[p]=v["server_id"]
        elif name=="session_start":sessions[sid]=[e,t,None]
        elif name=="session_end":sessions[sid][2]=t
        elif name=="level_started":active.add(sid)
        elif name=="game_crashed":crashed.add(sid)
        elif name=="feature_unlocked":unlocks.setdefault((p,v["feature_id"]),t)
    result=[];guilds={};members={};friends=set();groups=defaultdict(list)
    def draw(p,sub,t):return uniform(seed,universe,p,"social:"+sub,t,0)
    def emit(source,name,t,props):
        e={k:source[k] for k in ("universe_id","scenario_id","player_id","platform","region","game_version","schema_version","session_id")}
        if scenario:e["scenario_id"]=scenario.tag(name,t.date(),props)
        e.update(event_name=name,event_id=stable_id(universe,seed,source["player_id"],name,t.isoformat(),props),event_timestamp=t.isoformat(),ingested_at=(t+timedelta(seconds=1)).isoformat(),properties=props);result.append(e)
    eligible=[]
    for sid,(source,start,end) in sessions.items():
        if sid not in active or sid in crashed or not end:continue
        p=source["player_id"];t=end-timedelta(seconds=1,microseconds=500000)
        if start<t and unlocks.get((p,"guild"),end)<t:eligible.append((t,sid,source,start,end))
        if start<t and unlocks.get((p,"coop"),end)<t:groups[(servers[p],start.date(),start.hour)].append((source,start,end))
    for t,sid,src,_,_ in sorted(eligible,key=lambda x:(x[0],x[1])):
        p=src["player_id"];server=servers[p]
        if p in members:
            if draw(p,"leave",t)<cfg["guild_leave_probability"]:
                emit(src,"guild_left",t,{"guild_id":members.pop(p)})
        else:
            probability=scenario.guild(t.date(),cfg["guild_join_probability"]) if scenario else cfg["guild_join_probability"]
            if cluster_plan:
                # Same server UI for all nonmembers; exposure only for frozen analysis members.
                if cluster_plan.anchor<=t.date()<cluster_plan.stop:
                    cluster_plan.expose(p,t.date(),t-timedelta(microseconds=2),lambda n,ts,v,sid:emit(src,n,ts,v),sid)
                if cluster_plan.treated(server,t.date()):probability=cluster_plan.cfg["recommendation_join_probability"]
            if draw(p,"join",t)>=probability:continue
            guild=guilds.get(server)
            if guild is None:
                guild=server+":guild";guilds[server]=guild
                emit(src,"guild_created",t-timedelta(microseconds=1),{"guild_id":guild})
            members[p]=guild
            emit(src,"guild_joined",t,{"guild_id":guild,"interaction_id":sid+":guild_join"})
    for key,rows in sorted(groups.items()):
        rows.sort(key=lambda r:r[0]["player_id"])
        for a,b in zip(rows[::2],rows[1::2]):
            x,st1,en1=a;y,st2,en2=b;p=x["player_id"];q=y["player_id"]
            t=min(en1,en2)-timedelta(seconds=2)
            if p==q or t<=max(st1,st2,unlocks[(p,"coop")],unlocks[(q,"coop")]) or draw(p,"coop",t)>=cfg["coop_match_probability"]:continue
            party=stable_id(universe,"party",p,q,t.isoformat());mission=party+":mission"
            emit(x,"party_created",t,{"interaction_id":party+":create","party_id":party})
            for src in (x,y):
                who=src["player_id"]
                emit(src,"coop_completed",t+timedelta(microseconds=1),{"interaction_id":party+":"+who,"party_id":party,"level_id":"L01","mission_id":mission})
            pair=tuple(sorted((p,q)))
            if pair not in friends:
                friends.add(pair);emit(x,"friend_added",t+timedelta(microseconds=2),{"interaction_id":party+":friend","other_player_id":q})
    return result
