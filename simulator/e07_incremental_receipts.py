"""E07 candidate scaling of player-weighted ITT, not a confirmatory decision."""
from math import isfinite,isclose
from fractions import Fraction
from canonical_config import read

def need(ok,msg):
    if not ok:raise ValueError(msg)

def policy():
    p=read("contracts/e07_incremental_receipts_candidate.json")
    need(p=={"schema":"e07_incremental_receipts_candidate_v1","status":"unapproved_candidate","experiment":"E07","universe":"aether-e07-fixture-v1","randomized_unit":"server","estimand_unit":"eligible_player","target_population":"frozen_treatment_eligible_players","window_start":"2025-01-10","window_end_exclusive":"2025-02-07","effect_unit":"USD_per_eligible_player","total_unit":"USD","formula":"player_weighted_itt_effect_times_frozen_treatment_eligible_players","non_event_attribution":"blocked_no_exclusive_event_sku_mapping","publication_allowed":False},"E07 candidate policy changed")
    return p

def scale(effect,control_players,treatment_players):
    need(all(type(n) is int and n>=0 for n in (control_players,treatment_players)),"invalid target counts")
    if not control_players or not treatment_players:
        need(effect is None,"effect without both arms")
        return None
    need(type(effect) in (int,float) and isfinite(effect),"invalid eligible-player effect")
    return effect*treatment_players

def build(report):
    p=policy()
    need(report["experiment"]==p["experiment"] and report["universe"]==p["universe"] and report["randomized_unit"]=="server" and report["as_of_exclusive"]==p["window_end_exclusive"] and report["outcome_id"]=="experiment_net_receipts_per_eligible" and report["censored_units"]==0,"E07 scope mismatch")
    arms=report["arms"]
    n=arms["control"]["mature_players"];t=arms["treatment"]["mature_players"]
    return {"policy":p["schema"],"target_population":p["target_population"],"target_players":t,"control_players":n,"unit":"USD","value":scale(report["experiment_itt_effect"],n,t),"publication_allowed":False}

def reconcile(report,outer):
    p=policy();actual=report["incremental_receipts"]
    need(actual==build(report),"incremental candidate metadata/value mismatch")
    a,b=(outer[k] for k in ("control","treatment"))
    n,t=a["frozen_players"],b["frozen_players"]
    need(actual["control_players"]==n and actual["target_players"]==t,"target population mismatch")
    need(all(type(r["net_receipts_minor"]) is int for r in (a,b)),"invalid signed net receipts")
    expected=float(Fraction(b["net_receipts_minor"],100)-Fraction(a["net_receipts_minor"]*t,100*n)) if n and t else None
    v=actual["value"]
    need(v is None if expected is None else type(v) in (float,int) and isclose(v,expected,rel_tol=1e-10,abs_tol=1e-10),"incremental receipts reference mismatch")
    return v

def focused():
    assert scale(.5,10,30)==15
    assert scale(-.5,10,30)==-15
    assert scale(0.,10,30)==0.
    assert scale(None,0,30) is None
    for args in ((1,0,3),(None,2,3),(float("nan"),2,3),(1,True,3)):
        try:scale(*args)
        except ValueError:pass
        else:raise AssertionError("invalid incremental input accepted")
    p=policy()
    r={"experiment":"E07","universe":p["universe"],"randomized_unit":"server","as_of_exclusive":p["window_end_exclusive"],"outcome_id":"experiment_net_receipts_per_eligible","censored_units":0,"arms":{"control":{"mature_players":2},"treatment":{"mature_players":3}},"experiment_itt_effect":-1.5}
    r["incremental_receipts"]=build(r)
    outer={"control":{"frozen_players":2,"net_receipts_minor":500},"treatment":{"frozen_players":3,"net_receipts_minor":300}}
    assert reconcile(r,outer)==-4.5
    outer["treatment"]["net_receipts_minor"]=301
    try:reconcile(r,outer)
    except ValueError:pass
    else:raise AssertionError("tampered receipt support accepted")
