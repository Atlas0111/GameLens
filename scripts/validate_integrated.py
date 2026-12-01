"""Full-horizon candidate, independent event reconciliation and maturity-aware diagnostics."""
import sys,json,hashlib,time
from pathlib import Path
from collections import defaultdict,Counter
from datetime import date,datetime,timedelta
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from gameplay import generate
from canonical_config import GameConfig,read
from scenario_policy import ScenarioPolicy
from acquisition import Acquisition
from event_validation import EventValidator
from partitioned_pipeline import source_hash

def focused(policy,g):
    d=date.fromisoformat
    assert policy.tutorial(d("2024-02-01"),.8)==.68 and policy.tutorial(d("2024-06-01"),.8)==.8
    assert policy.combat_odds(d("2024-03-01"),3)==.70 and policy.combat_odds(d("2024-03-01"),6)==1
    assert policy.gold(d("2025-02-01"),25)==32 and policy.gold(d("2025-05-01"),25)==25
    assert policy.price(d("2024-09-01"),"cosmetic_basic",299)==249 and policy.price(d("2024-11-01"),"cosmetic_basic",299)==299
    assert not policy.pass_available(d("2024-10-31")) and policy.pass_available(d("2024-11-01"))
    assert abs(policy.crash(d("2025-05-01"),"low",.04)-.1)<1e-12
    assert policy.payment(d("2025-06-13"),.12)==.55 and policy.payment(d("2025-06-14"),.12)==.12
    assert policy.budget(d("2025-07-01"))==1.4 and policy.budget(d("2025-10-01"))==1
    assert policy.activity(d("2025-08-01"),True)==.75 and policy.activity(d("2025-08-01"),False)==1
    assert policy.guild(d("2025-10-01"),.45)==.65 and policy.guild(d("2025-12-01"),.45)==.45
    assert g.version_at(d("2025-04-30"))["available_level_cap"]==40 and g.version_at(d("2025-05-01"))["available_level_cap"]==50
    for key,(a,b) in policy.windows.items():
        assert policy.on(key,a) and policy.on(key,b) and not policy.on(key,a-timedelta(days=1)) and not policy.on(key,b+timedelta(days=1))
    disabled=ScenarioPolicy(False);assert disabled.gold(d("2025-02-01"),25)==25 and disabled.pass_available(d("2024-01-01"))
    return True

def evaluate(n,seed):
    g=GameConfig();policy=ScenarioPolicy();assert focused(policy,g)
    start=time.perf_counter();events,states=generate(n,seed,integrated=True)
    schema=EventValidator(read("contracts/event.schema.json"))
    registered={};consent={};active=defaultdict(set);levels=defaultdict(lambda:1);xp=Counter();gold=Counter();gems=Counter();inventory=defaultdict(Counter);orders={};refunds=set();net=Counter();wins=Counter();fails=Counter();sessions={};heartbeat=set();attempts={};terminal=set();claims=set();entitlements={};notified=set();opened=set();transactions=set();seen=set();counts=Counter();tags=Counter();month=defaultdict(Counter);month_players=defaultdict(set);skus={x["id"]:x for x in g.rules["skus"]};channels=Counter()
    for e in events:
        schema.validate(e);assert e["universe_id"]==policy.cfg["universe"] and e["event_id"] not in seen;seen.add(e["event_id"])
        t=datetime.fromisoformat(e["event_timestamp"]);d=t.date();m=d.isoformat()[:7];p=e["player_id"];sid=e["session_id"];name=e["event_name"];v=e["properties"]
        assert g.start<=d<g.stop;assert e["scenario_id"]==policy.tag(name,d,v);counts[name]+=1;tags[e["scenario_id"]]+=1
        if name=="account_created":
            assert p not in registered;registered[p]=d;consent[p]=v["consent"];month[m]["registrations"]+=1;channels[v["registration_source"]]+=1
        elif p is not None:assert p in registered and registered[p]<=d
        if name=="session_start":assert sid not in sessions;sessions[sid]=[p,t,None];month[m]["sessions"]+=1
        elif sid is not None:assert sid in sessions and sessions[sid][0]==p and sessions[sid][1]<=t and sessions[sid][2] is None
        if name=="session_end":
            sessions[sid][2]=t;assert sid in heartbeat and 0<(t-sessions[sid][1]).total_seconds()<=3600
        elif name=="heartbeat":
            assert sid not in heartbeat and datetime.fromisoformat(v["interval_start"])==sessions[sid][1]
            assert v["active_seconds"]==int((t-sessions[sid][1]).total_seconds());heartbeat.add(sid);month[m]["foreground_seconds"]+=v["active_seconds"]
        elif name=="level_started":
            assert v["attempt_id"] not in attempts;attempts[v["attempt_id"]]=(p,sid,v["level_id"]);active[p].add(d);month_players[m].add(p)
            assert int(v["level_id"][1:])<=g.version_at(d)["available_level_cap"]
        elif name in ("level_completed","level_failed"):
            a=v["attempt_id"];assert attempts[a]==(p,sid,v["level_id"]) and a not in terminal;terminal.add(a)
            if name=="level_completed":wins[p]+=1
            else:fails[p]+=1
        elif name=="xp_earned":xp[p]+=v["xp_delta"]
        elif name=="player_level_up":
            assert levels[p]==v["old_level"] and v["new_level"]==g.level_for_xp(xp[p],d);levels[p]=v["new_level"]
        elif name in ("currency_earned","currency_spent"):
            k=v["currency_txn_id"];assert k not in transactions;transactions.add(k)
            delta=v["amount"]*(1 if name=="currency_earned" else -1)
            bal=gold if v["currency_id"]=="gold" else gems;bal[p]+=delta;assert bal[p]>=0
            if v["reason"]=="combat_win":
                lvl=int(attempts[v["reference_id"]][2][1:])
                assert delta==policy.gold(d,g.win_reward(lvl)["gold"])
            if v["currency_id"]=="gold":month[m]["gold_sources" if delta>0 else "gold_sinks"]+=abs(delta)
        elif name=="purchase_completed":
            oid=v["order_id"];assert oid not in orders
            price=policy.price(d,v["sku_id"],skus[v["sku_id"]]["price_minor"])
            expected=g.settlement(price);assert all(v[k]==expected[k] for k in ("gross_minor","tax_minor","fee_minor"))
            if v["sku_id"]=="battle_pass":assert policy.pass_available(d)
            orders[oid]=(p,expected);net[p]+=expected["net_receipts_minor"];month[m]["net_receipts_minor"]+=expected["net_receipts_minor"];month[m]["gross_minor"]+=price
        elif name=="purchase_refunded":
            oid=v["order_id"];owner,a=orders[oid];assert owner==p and oid not in refunds;refunds.add(oid)
            assert (v["refund_minor"],v["tax_reversal_minor"],v["fee_reversal_minor"])==(a["gross_minor"],a["tax_minor"],a["fee_minor"])
            net[p]-=a["net_receipts_minor"];month[m]["net_receipts_minor"]-=a["net_receipts_minor"]
        elif name in ("item_acquired","item_consumed"):
            inventory[p][v["item_id"]]+=v["quantity"]*(1 if name=="item_acquired" else -1);assert inventory[p][v["item_id"]]>=0
        elif name=="pass_progressed":assert policy.pass_available(d)
        elif name=="reward_entitled":
            eid=v["entitlement_id"];assert eid not in entitlements;entitlements[eid]=p
        elif name=="reward_claimed":
            eid=v["entitlement_id"];assert entitlements[eid]==p and eid not in claims;claims.add(eid)
        elif name=="notification_sent":
            assert consent[p] and p not in notified and policy.on("S14",d) and active[p] and 7<=(d-max(active[p])).days<=29;notified.add(p)
        elif name=="reactivation_opened":assert p in notified and p not in opened;opened.add(p)
        elif name=="game_crashed":month[m]["crashes"]+=1
    assert set(attempts)==terminal and set(entitlements)==claims and all(v[2] for v in sessions.values())
    assert len(registered)==len(states)==n
    for s in states:
        p=s["player_id"];assert s["observed_until_exclusive"]==g.stop.isoformat()
        assert (s["gold"],s["gems"],s["xp"],s["level"],s["wins"],s["failures"],s["active_days"],s["net_receipts_minor"])==(gold[p],gems[p],xp[p],levels[p],wins[p],fails[p],len(active[p]),net[p])
        assert all(inventory[p][k]==v for k,v in s["inventory"].items()) and all(s["inventory"].get(k,0)==v for k,v in inventory[p].items())
    assert sum(net.values())==sum(m["net_receipts_minor"] for m in month.values())
    retention={}
    for lag in (1,7,30,90):
        mature=[p for p,d in registered.items() if d+timedelta(days=lag)<g.stop]
        retained=sum(registered[p]+timedelta(days=lag) in active[p] for p in mature)
        retention[f"D{lag}"]={"mature":len(mature),"retained":retained,"rate":retained/len(mature) if mature else None}
    # Diagnostic recruitment from actual pre-event baseline, not the planning proxy.
    e07=date(2025,1,10);e10=date(2025,10,1);e12=date(2025,11,1)
    # Level/guild membership as of anchors requires chronological replay, not terminal state.
    recruitment={}
    for exp,anchor,min_level in (("E07",e07,10),("E10",e10,8),("E12",e12,1)):
        lv=defaultdict(lambda:1);server={};member=set()
        for e in events:
            d=datetime.fromisoformat(e["event_timestamp"]).date()
            if d>=anchor:break
            p=e["player_id"];v=e["properties"];name=e["event_name"]
            if name=="account_created":server[p]=v["server_id"]
            elif name=="player_level_up":lv[p]=v["new_level"]
            elif name=="guild_joined":member.add(p)
            elif name=="guild_left":member.discard(p)
        eligible=[p for p in server if lv[p]>=min_level and any(anchor-timedelta(days=7)<=d<anchor for d in active[p]) and (exp!="E10" or p not in member)]
        recruitment[exp]={"eligible_players":len(eligible),"eligible_servers":len({server[p] for p in eligible}),"status":"diagnostic_not_power"}
    spend=Acquisition(seed,policy.cfg["universe"],scenario=policy).spend(n)
    for row in spend:month[row["date_key"][:7]]["marketing_spend_minor"]+=row["spend_minor"]
    for m in month:month[m]["distinct_active_players"]=len(month_players[m])
    return {"status":"PASS","universe":policy.cfg["universe"],"players":n,"seed":seed,"calendar_start":g.start.isoformat(),"calendar_end_exclusive":g.stop.isoformat(),"observed_account_days":sum((g.stop-d).days for d in registered.values()),"events":len(events),"event_types":len(counts),"event_counts":dict(counts),"scenario_event_counts":dict(tags),"retention":retention,"registered_channel_mix":dict(channels),"activated_players":sum(s["activated"] for s in states),"distinct_payers":len({p for p,a in orders.values()}),"net_receipts_minor":sum(net.values()),"recruitment_diagnostics":recruitment,"months":dict(sorted(month.items())),"sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"logical_sha256":source_hash(events),"elapsed_seconds":round(time.perf_counter()-start,3),"limitations":"Full calendar 300-account candidate, not calibrated; no joint experiment assignments, daily state table, streaming or DEV/STANDARD acceptance. Scenario tags are contextual, not effects."}

def main():
    assert generate(12,202601,integrated=True)==generate(12,202601,reverse=True,integrated=True)
    n=read("config/integrated_rules.json")["smoke_accounts"]
    report=evaluate(n,202601)
    out=R/"build/phase0c/integrated_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
