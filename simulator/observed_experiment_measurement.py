"""Observed-event adapters for the existing E01 and E07 bounded fixtures.

Only explicit observed runs supplied by existing validators. No private forced-arm input.
Per-fixture coverage derives from registered observation horizon and frozen E07 roster;
this is not a general missing-telemetry detection system.
"""
from collections import defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from canonical_config import read,GameConfig
from experiment_measurement import Unit,analyze
from experiment_decision import assess
from pilot.assignment import Registry
from event_experiment import EventPlan,ANCHOR,STOP,utc,UNIVERSE as E07_UNIVERSE
from experiment_runtime import UNIVERSE as E01_UNIVERSE

def observed(events,universe,experiment,version):
    seen=set();assignments={};exposures=defaultdict(list);registered={}
    for e in events:
        if e["universe_id"]!=universe or e["event_id"] in seen:raise ValueError("mixed universe or duplicate event")
        seen.add(e["event_id"])
        name=e["event_name"];p=e["player_id"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"])
        if name=="account_created":
            if p in registered:raise ValueError("duplicate registration")
            registered[p]=t
        if name not in ("experiment_assigned","experiment_exposed"):continue
        if v["experiment_id"]!=experiment or v["protocol_version"]!=version:raise ValueError("mixed experiment or version")
        unit=v["unit_id"]
        if name=="experiment_assigned":
            if unit in assignments:raise ValueError("duplicate assignment")
            assignments[unit]=(e,t)
        else:exposures[unit].append((e,t))
    if set(exposures)-set(assignments):raise ValueError("orphan exposure")
    return assignments,exposures,registered

def trace(report,events,coverage):
    report["observed_event_sha256"]=sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    report["observation_coverage_basis"]=coverage
    return report

def e01(events,seed=202601):
    version=read("config/treatment_rules.json")["version"]
    assignments,exposures,registered=observed(events,E01_UNIVERSE,"E01",version)
    policy=read("contracts/experiment_policy_phase0c.json");policy["enrollment_override"]={}
    registry=Registry(policy,read("contracts/experiments.json"))
    cutoff=GameConfig().stop
    active=defaultdict(set)
    for e in events:
        if e["event_name"]=="level_started":active[e["player_id"]].add(datetime.fromisoformat(e["event_timestamp"]).date())
    units=[]
    for unit,(e,t) in sorted(assignments.items(),key=lambda x:(x[1][1],x[0])):
        v=e["properties"]
        if v["unit_type"]!="player" or e["player_id"]!=unit or unit not in registered or registered[unit]>=t:raise ValueError("invalid E01 assignment")
        r=registry.enroll(E01_UNIVERSE,"E01",unit,v["stratum_id"],t.date(),(unit,),True)
        if r is None or r.variant!=v["variant"]:raise ValueError("assignment differs from randomized registry")
        day=t.date()+timedelta(days=7)
        # Current fixture observes every registration for 45 days, bounded by game stop.
        complete=min(cutoff,registered[unit].date()+timedelta(days=45))
        if day>=complete:raise ValueError("fixture lacks complete E01 outcome window")
        for ex,et in exposures[unit]:
            if ex["player_id"]!=unit or ex["properties"]["variant"]!=r.variant or not t<=et or et.date()>day:raise ValueError("invalid E01 exposure")
        units.append(Unit(unit,"player",r.stratum,r.variant,t.date(),(unit,),True,bool(exposures[unit]),float(day in active[unit]),1.))
    report=analyze(E01_UNIVERSE,"E01",version,units,cutoff,seed)
    report["decision_diagnostics"]=assess(report,units)
    return trace(report,events,"45-day observed fixture; complete assignment D7 UTC day; registry arms verified")

def e07(events,plan,seed=202601):
    version=read("config/event_experiment_rules.json")["version"]
    assignments,exposures,registered=observed(events,E07_UNIVERSE,"E07",version)
    # Reconstruct the frozen roster independently from pre-anchor observed history.
    replay=EventPlan(events,seed)
    if replay.rows!=plan.rows or set(assignments)!=set(plan.rows):raise ValueError("frozen roster mismatch")
    postings=defaultdict(int)
    for e in events:
        p=e["player_id"];t=datetime.fromisoformat(e["event_timestamp"]);v=e["properties"]
        if p not in plan.member_rows or not utc(ANCHOR)<=t<utc(STOP):continue
        if e["event_name"]=="purchase_completed":postings[p]+=v["gross_minor"]-v["tax_minor"]-v["fee_minor"]
        elif e["event_name"]=="purchase_refunded":postings[p]-=v["refund_minor"]-v["tax_reversal_minor"]-v["fee_reversal_minor"]
    units=[]
    for unit,r in sorted(plan.rows.items()):
        e,t=assignments[unit];v=e["properties"]
        if e["player_id"] is not None or t!=utc(ANCHOR) or (v["variant"],v["unit_type"],v["stratum_id"])!=(r.variant,"server",r.stratum):raise ValueError("invalid E07 assignment")
        if any(p not in registered or plan.stop_for(p,registered[p].date()+timedelta(days=45))<STOP for p in r.members):raise ValueError("incomplete frozen roster observation")
        for ex,et in exposures[unit]:
            if ex["player_id"] not in r.members or ex["properties"]["variant"]!=r.variant or not utc(ANCHOR)<=et<utc(ANCHOR+timedelta(days=14)):raise ValueError("invalid E07 exposure")
        units.append(Unit(unit,"server",r.stratum,r.variant,r.day,r.members,True,bool(exposures[unit]),sum(postings[p] for p in r.members)/100.,float(len(r.members))))
    report=analyze(E07_UNIVERSE,"E07",version,units,STOP,seed)
    # Same qualified-activity event definition as mart_player_daily.
    qualified={"level_started","level_completed","level_failed","level_abandoned","xp_earned","player_level_up","equipment_upgraded","mission_completed","coop_completed"}
    active=defaultdict(set)
    for e in events:
        p=e["player_id"];t=datetime.fromisoformat(e["event_timestamp"])
        if p in plan.member_rows and utc(ANCHOR)<=t<utc(STOP) and e["event_name"] in qualified:
            active[p].add(t.date())
    guard=[(u.variant,sum(len(active[p]) for p in u.members),len(u.members)) for u in units]
    report["decision_diagnostics"]=assess(report,units,{"experiment_active_days":guard})
    # Descriptive assigned-player ratios, not ITT contrasts. USD already converted once.
    mature=[u for u in units if u.mature]
    players=sum(len(u.members) for u in mature)
    report["supplemental_metrics"]={
        "experiment_net_receipts_per_eligible":sum(u.numerator for u in mature)/players if players else None,
        "experiment_active_days":sum(len(active[p]) for u in mature for p in u.members)/players if players else None,
        "arms":{arm:{"qualified_active_days":sum(len(active[p]) for u in mature if u.variant==arm for p in u.members)} for arm in ("control","treatment")},
        "net_receipts_unit":"USD_per_eligible_player","activity_unit":"days_per_eligible_player"}
    from e07_incremental_receipts import build as build_incremental
    report["incremental_receipts"]=build_incremental(report)
    return trace(report,events,"frozen pre-anchor server roster; fixture extends observation to exact exclusive 28-day midnight")
