"""Registered-assumption primary-outcome power; no realized or guardrail power."""
from math import sqrt,erfc,isfinite,isclose,ceil
from statistics import NormalDist
from canonical_config import read
from hashlib import sha256
import json

NORM=NormalDist()
IDS={f"E{i:02}" for i in range(1,13)}
CONTEXT="experiment_planning_assumptions"

def need(ok,msg):
    if not ok:raise ValueError(msg)

def parameters(p):
    need(p["status"]=="preregistered_draft" and p["planning_inputs_are_assumptions"] is True,"unreviewed planning scope")
    need(p["allocation"]==[.5,.5],"only balanced allocation supported")
    a,b,mde,target=p["alpha"],p["baseline_or_sd"],p["mde"],p["power"]
    need(all(type(x) in (int,float) and isfinite(x) for x in (a,b,mde,target)) and 0<a<1 and 0<target<1 and mde>0,"invalid planning assumptions")
    n=p["iid_n_per_arm"]
    need(type(n) is int and n>0,"invalid IID size")
    if p["outcome_type"]=="binary":
        need(0<b<1 and b+mde<=1,"invalid binary baseline/MDE")
        variance=b*(1-b)
    else:
        need(p["outcome_type"] in ("mean","cluster_mean") and b>0,"invalid mean SD")
        variance=b*b
    if p["unit"]=="server":
        need(p["outcome_type"]=="cluster_mean","cluster outcome mismatch")
        q=p["cluster_plan"];size,icc,k=q["mean_eligible_per_server"],q["icc_assumption"],q["minimum_servers_per_arm"]
        need(type(size) is int and size>0 and type(k) is int and k>0 and type(icc) in (int,float) and 0<=icc<1,"invalid cluster assumptions")
        de=1+(size-1)*icc
        need(isclose(de,q["design_effect"],abs_tol=1e-12) and k==ceil(n*de/size),"cluster plan mismatch")
        units=k;players=k*size;effective=players/de
    else:
        need(p["unit"]=="player" and p["outcome_type"]!="cluster_mean" and "cluster_plan" not in p,"randomization unit mismatch")
        size=1;icc=0.;de=1.;units=players=n;effective=n
    return variance,units,players,effective,size,icc,de

def power(alpha,mde,variance,effective):
    need(all(isfinite(v) for v in (alpha,mde,variance,effective)) and 0<alpha<1 and mde>=0 and variance>0 and effective>0,"invalid power inputs")
    z=mde/sqrt(2*variance/effective)
    c=NORM.inv_cdf(1-alpha/2)
    return NORM.cdf(z-c)+NORM.cdf(-z-c)

def reference(alpha,mde,variance,effective):
    # Independent normal-tail implementation: invert two-sided alpha by bisection.
    lo,hi=0.,40.
    for _ in range(100):
        x=(lo+hi)/2
        if erfc(x/sqrt(2))>alpha:lo=x
        else:hi=x
    critical=(lo+hi)/2
    shift=mde*sqrt(effective/(2*variance))
    return .5*(erfc((critical-shift)/sqrt(2))+erfc((critical+shift)/sqrt(2)))

def build(protocols):
    need(len(protocols)==12 and {p["id"] for p in protocols}==IDS,"protocol inventory mismatch")
    rows=[]
    for p in sorted(protocols,key=lambda r:r["id"]):
        var,units,players,eff,size,icc,de=parameters(p)
        v=power(p["alpha"],p["mde"],var,eff)
        ref=reference(p["alpha"],p["mde"],var,eff)
        need(isclose(v,ref,rel_tol=1e-12,abs_tol=1e-12),"power reference mismatch")
        sensitivity=[]
        for multiplier in (.5,1.,2.):
            # Hold all registered variance/ICC assumptions fixed, vary MDE.
            value=power(p["alpha"],p["mde"]*multiplier,var,eff)
            need(isclose(value,reference(p["alpha"],p["mde"]*multiplier,var,eff),abs_tol=1e-12),"sensitivity reference mismatch")
            sensitivity.append({"mde_multiplier":multiplier,"power":value})
        rows.append({"experiment":p["id"],"randomized_unit":p["unit"],"outcome_type":p["outcome_type"],"alpha":p["alpha"],"mde":p["mde"],"baseline_or_sd":p["baseline_or_sd"],"target_power":p["power"],"planned_units_per_arm":units,"assumed_players_per_arm":players,"effective_iid_per_arm":eff,"assumed_cluster_size":size,"assumed_icc":icc,"design_effect":de,"experiment_power":v,"target_met_under_assumptions":v>=p["power"],"mde_sensitivity":sensitivity,"protocol_approved":False})
    return {"status":"PASS","context":CONTEXT,"protocol_sha256":sha256(json.dumps(protocols,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"registered_experiments":12,"independent_comparisons":48,"rows":rows,"publication_allowed":False,"actual_power_verified":False,"guardrail_power_verified":False,"method":"two_sided_normal_fixed_baseline_variance_balanced_allocation_equal_cluster_sizes"}

def validate_report(report,protocols):
    need(report==build(protocols),"planning evidence mismatch")
    return [r["experiment_power"] for r in report["rows"]]

def focused():
    assert isclose(power(.05,0,1,100),.05,abs_tol=1e-12)
    assert power(.05,.2,1,200)>power(.05,.2,1,100)
    assert power(.05,.2,1,100)>power(.05,.1,1,100)
    assert isclose(power(.05,.2,1,100),reference(.05,.2,1,100),abs_tol=1e-12)
    protocols=read("contracts/experiments.json")
    r=build(protocols);assert len(validate_report(r,protocols))==12
    for bad in (dict(r,actual_power_verified=True),dict(r,publication_allowed=True),dict(r,rows=r["rows"][:-1])):
        try:validate_report(bad,protocols)
        except ValueError:pass
        else:raise AssertionError("invalid planning report accepted")
    bad=[dict(p) for p in protocols];bad[0]["allocation"]=[.4,.6]
    try:build(bad)
    except ValueError:pass
    else:raise AssertionError("unsupported allocation accepted")
    print("PASS: 12 registered planning assumptions; normal tail reference, MDE sensitivity and closed approval")
if __name__=="__main__":focused()
