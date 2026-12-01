"""Candidate randomization diagnostic and conservative guardrail gate."""
from collections import defaultdict
from math import erfc,sqrt,isfinite
from random import Random
from canonical_config import read

ARMS=("control","treatment")

def holm(pvalues):
    if any(not isfinite(p) or not 0<=p<=1 for p in pvalues.values()):
        raise ValueError("invalid p value")
    out={};previous=0.
    for i,(key,p) in enumerate(sorted(pvalues.items(),key=lambda x:(x[1],x[0]))):
        previous=max(previous,min(1.,(len(pvalues)-i)*p))
        out[key]=previous
    return out

def difference(rows):
    totals={a:[0.,0.] for a in ARMS}
    for _,arm,num,den in rows:
        totals[arm][0]+=num;totals[arm][1]+=den
    if not all(totals[a][1]>0 for a in ARMS):return None
    return totals["treatment"][0]/totals["treatment"][1]-totals["control"][0]/totals["control"][1]

def permutation(units,seed=202601,reps=499):
    # Conditional on realized arm counts by stratum; sharp-null diagnostic only.
    groups=defaultdict(list)
    for u in sorted(units,key=lambda x:x.unit_id):
        if u.mature:groups[u.stratum].append((u.variant,u.numerator,u.denominator))
    strata=sorted(groups)
    rows=[(k,*r) for k in strata for r in groups[k]]
    effect=difference(rows)
    if effect is None or not any({r[0] for r in groups[k]}==set(ARMS) for k in strata):
        return {"p_two_sided":None,"permutations":0}
    rng=Random(seed);extreme=0
    for _ in range(reps):
        sample=[]
        for k in strata:
            values=groups[k];arms=[r[0] for r in values];rng.shuffle(arms)
            sample.extend((k,a,r[1],r[2]) for a,r in zip(arms,values))
        delta=difference(sample)
        assert delta is not None
        extreme+=abs(delta)>=abs(effect)-1e-12
    return {"p_two_sided":(extreme+1)/(reps+1),"permutations":reps}

def ratio_guardrail(rows,margin):
    # Independent randomized-unit sandwich approximation for ratio of totals.
    # Not a stratified estimator, and not valid formal inference for tiny arms.
    arms={a:[] for a in ARMS}
    for arm,num,den in rows:
        if arm not in arms or den<=0 or not all(isfinite(v) for v in (num,den)):
            raise ValueError("invalid guardrail unit")
        arms[arm].append((num,den))
    means={};var={}
    for a,rs in arms.items():
        n=len(rs)
        if n<2:return {"effect":None,"se":None,"p_noninferiority":None}
        den=sum(d for _,d in rs);mu=sum(x for x,_ in rs)/den
        means[a]=mu
        var[a]=n/(n-1)*sum((x-mu*d)**2 for x,d in rs)/(den*den)
    effect=means["treatment"]-means["control"];se=sqrt(sum(var.values()))
    # Zero observed variation is not evidence of known zero sampling variance.
    p=.5*erfc((effect-margin)/(sqrt(2)*se)) if se>0 else None
    return {"effect":effect,"se":se,"p_noninferiority":p}

def assess(report,units,guardrail_rows=None):
    protocol=next(p for p in read("contracts/experiments.json") if p["id"]==report["experiment"])
    guards={g["metric_id"]:g["max_adverse_change"] for g in protocol["guardrails"]}
    inputs=guardrail_rows or {}
    if set(inputs)-set(guards):raise ValueError("unregistered guardrail")
    results={}
    for key,margin in guards.items():
        row=ratio_guardrail(inputs[key],margin) if key in inputs else {"effect":None,"se":None,"p_noninferiority":None}
        results[key]=dict(row,margin=margin,method="unstratified_unit_ratio_normal_diagnostic" if key in inputs else "unavailable")
    adjusted=holm({k:r["p_noninferiority"] if r["p_noninferiority"] is not None else 1. for k,r in results.items()})
    for k,r in results.items():
        r["holm_p"]=adjusted[k] if r["p_noninferiority"] is not None else None
        r["candidate_noninferiority_pass"]=r["holm_p"] is not None and r["holm_p"]<=protocol["alpha"]
    srm=report["srm"];lower=report["experiment_ci_lower"];effect=report["experiment_itt_effect"]
    checks={"srm_nonsparse_pass":not srm["sparse_expected_counts"] and srm["experiment_srm_p"] is not None and srm["experiment_srm_p"]>=protocol["srm_threshold"],
            "all_assigned_units_mature":report["censored_units"]==0,
            "planning_count_met":report["planning_count_met"],
            "primary_ci_positive":lower is not None and lower>0,
            "primary_meets_mde":effect is not None and effect>=protocol["mde"],
            "all_candidate_guardrails_pass":all(r["candidate_noninferiority_pass"] for r in results.values()),
            "formal_guardrail_bounds_verified":False,"protocol_approved":False}
    return {"status":"candidate_fixture_only","experiment":report["experiment"],
            "primary_randomization_diagnostic":permutation(units),"guardrails":results,
            "checks":checks,"failed_or_unverified_checks":[k for k,v in checks.items() if not v],
            "decision":"hold_not_approved","ship_eligible":False,
            "limitations":"Conditional sharp-null permutation diagnostic assumes exchangeable units within strata. Guardrail ratio normal approximation and Holm p-values are diagnostic only, not protocol simultaneous bounds. Missing outcomes remain unavailable; sparse strata, cluster power and formal protocol approval are unresolved."}

def focused():
    assert holm({"a":.01,"b":.03,"c":.2})=={"a":.03,"b":.06,"c":.2}
    assert holm({"missing":1.,"a":.01})["a"]==.02
    assert ratio_guardrail([("control",1,1),("treatment",1,1)],-.1)["p_noninferiority"] is None
    assert ratio_guardrail([("control",1,1),("control",1,1),("treatment",1,1),("treatment",1,1)],-.1)["p_noninferiority"] is None
    sample=[("control",0,1),("control",1,1),("treatment",1,1),("treatment",1,1)]
    assert ratio_guardrail(sample,-.1)["effect"]==.5
