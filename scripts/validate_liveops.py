"""Independent replay of season and social event invariants."""
import sys,json,hashlib
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from gameplay import generate
from liveops import UNIVERSE,season_at
from social import schedule_social
from canonical_config import GameConfig,read

def main():
    g=GameConfig();events,states=generate(600,liveops=True)
    assert generate(20,liveops=True)==generate(20,reverse=True,liveops=True)
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    counts=Counter();ids=set();servers={};sessions={};unlocks={};xp=defaultdict(Counter);paid=defaultdict(set);entitled={};claimed=set();grants=set();joined=set();missions=set();guilds={};members={};parties={};coop=defaultdict(list);balances=defaultdict(Counter);net=Counter();orders={};refunds=set()
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids;ids.add(e["event_id"])
        p=e["player_id"];sid=e["session_id"];name=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);counts[name]+=1
        if name=="account_created":servers[p]=v["server_id"]
        elif p is not None:assert p in servers
        if name=="session_start":sessions[sid]=[p,t,None]
        elif sid is not None:assert sid in sessions and sessions[sid][0]==p and sessions[sid][2] is None
        if name=="session_end":sessions[sid][2]=t;assert (t-sessions[sid][1]).total_seconds()<=3600
        if name=="feature_unlocked":unlocks[(p,v["feature_id"])]=t
        if name=="pass_progressed":
            assert (p,"season") in unlocks and v["season_id"]==season_at(g,t.date())["season_id"]
            xp[p][v["season_id"]]+=v["xp_delta"]
            assert v["xp_delta"]>0 and v["tier_after"]==xp[p][v["season_id"]]//100<=30
        if name=="purchase_completed":
            m=g.settlement(v["gross_minor"]);orders[v["order_id"]]=(p,m["net_receipts_minor"]);net[p]+=m["net_receipts_minor"]
            if v["sku_id"]=="battle_pass":
                season=season_at(g,t.date())["season_id"];assert (p,"season") in unlocks and season not in paid[p];paid[p].add(season)
        if name=="purchase_refunded":
            oid=v["order_id"];assert oid not in refunds and orders[oid][0]==p;refunds.add(oid);net[p]-=v["refund_minor"]-v["tax_reversal_minor"]-v["fee_reversal_minor"]
        if name=="event_joined":
            assert "2025-01-10"<=t.date().isoformat()<"2025-01-24" and (p,"season") in unlocks and (p,v["liveops_id"]) not in joined
            joined.add((p,v["liveops_id"]))
        if name=="event_mission_completed":
            k=(p,v["liveops_id"]);assert k in joined and k not in missions;missions.add(k)
        if name=="reward_entitled":
            eid=v["entitlement_id"];assert eid not in entitled;entitled[eid]=(p,v)
            if v["reference_type"]=="liveops":assert (p,v["reference_id"]) in missions
            elif v["reward_id"]=="paid_final":assert v["reference_id"] in paid[p] and xp[p][v["reference_id"]]>=3000
            else:assert xp[p][v["reference_id"]]//100>=int(v["reward_id"].split("_")[-1])
        if name=="reward_claimed":
            eid=v["entitlement_id"];assert eid not in claimed and entitled[eid][0]==p
            assert all(v[k]==z for k,z in entitled[eid][1].items());claimed.add(eid)
        if name in ("currency_earned","currency_spent"):
            balances[p][v["currency_id"]]+=v["amount"]*(1 if name=="currency_earned" else -1);assert balances[p][v["currency_id"]]>=0
        if name in ("currency_earned","item_acquired") and v["reason"]=="reward_claim":
            eid=v["reference_id"];assert eid in claimed and eid not in grants and entitled[eid][0]==p;grants.add(eid)
        if name=="guild_created":
            assert v["guild_id"] not in guilds and (p,"guild") in unlocks;guilds[v["guild_id"]]=servers[p]
        if name=="guild_joined":
            assert p not in members and guilds[v["guild_id"]]==servers[p] and (p,"guild") in unlocks;members[p]=v["guild_id"]
        if name=="guild_left":assert members.pop(p)==v["guild_id"]
        if name=="party_created":assert v["party_id"] not in parties;parties[v["party_id"]]=p
        if name=="coop_completed":
            assert v["party_id"] in parties and (p,"coop") in unlocks;coop[v["mission_id"]].append((p,sid,t,v["party_id"]))
        if name=="friend_added":assert servers[p]==servers[v["other_player_id"]]
    for rows in coop.values():
        assert len(rows)==2 and rows[0][0]!=rows[1][0] and servers[rows[0][0]]==servers[rows[1][0]] and rows[0][2:]==rows[1][2:]
        assert all(sessions[s][1]<=t<sessions[s][2] for _,s,t,_ in rows)
    assert set(entitled)==claimed==grants
    for s in states:
        p=s["player_id"];assert s["gold"]==balances[p]["gold"] and s["gems"]==balances[p]["gems"] and s["net_receipts_minor"]==net[p]
        assert s["pass_xp"]==dict(xp[p]) and s["paid_seasons"]==sorted(paid[p])
        assert s["reward_entitlements"]==sum(owner==p for owner,_ in entitled.values())
    assert counts["pass_progressed"]>0 and counts["reward_claimed"]>0
    # Explicit small same-server overlapping fixture exercises pairing even when random sample is sparse.
    fixture=[];t=datetime(2025,1,11,12,tzinfo=timezone.utc)
    for p in ("a","b"):
        for i,(name,props) in enumerate([("account_created",{"server_id":"s1"}),("session_start",{}),("feature_unlocked",{"feature_id":"guild"}),("feature_unlocked",{"feature_id":"coop"}),("level_started",{}),("session_end",{})]):
            fixture.append({"event_id":p+str(i),"universe_id":UNIVERSE,"scenario_id":"S01","player_id":p,"platform":"PC","region":"NA","game_version":"v1.0","schema_version":1,"session_id":None if i==0 else p+"s","event_name":name,"event_timestamp":(t+timedelta(seconds=i*10)).isoformat(),"properties":props})
    # Predeclared seed sweep for a deterministic positive unit fixture, not population calibration.
    results=[schedule_social(fixture,seed,UNIVERSE) for seed in range(10)]
    assert any(sum(e["event_name"]=="coop_completed" for e in r)==2 for r in results)
    for r in results:
        for e in r:schema.validate(e)
    report={"status":"PASS","universe":UNIVERSE,"players":len(states),"events":len(events),"event_types":len(counts),"event_counts":dict(sorted(counts.items())),"paid_pass_purchases":sum(map(len,paid.values())),"reward_claims":len(claimed),"distinct_coop_missions":len(coop),"event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"600 accounts, age-limited fixture; social overlay no causal feedback, extra session time or new XP; sparse matching; pass/event parameters hypothetical; no experiment effects or canonical release."}
    out=R/"build/phase0c/liveops_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
