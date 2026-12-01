"""Private experiment decision matrix and conditional acquisition budget scenarios."""
from fractions import Fraction
from math import isfinite
from collections import defaultdict

def require(ok,msg):
    if not ok:raise ValueError(msg)

def experiment_matrix(protocols,observed):
    ids=[p["id"] for p in protocols]
    require(len(ids)==len(set(ids))==12 and set(ids)=={f"E{i:02d}" for i in range(1,13)},"protocol registry drift")
    require(set(observed)=={"E01","E07"},"unexpected observed decision coverage")
    rows=[]
    for p in sorted(protocols,key=lambda x:x["id"]):
        eid=p["id"];d=observed.get(eid)
        u=d["unit_measurement"] if d is not None else None
        row={"experiment":eid,"cases":p["cases"],"randomized_unit":p["unit"],
             "primary_metric":p["primary_metric"],"protocol_status":p["status"],
             "observed_fixture_available":u is not None,"ship_eligible":False}
        if u is None:
            row.update(decision="hold_missing_observed_inference",effect=None,ci=None,
                       blockers=["observed_unit_inference_not_available","protocol_not_approved"])
        else:
            diag=u["decision_diagnostics"]
            require(d["status"]=="PASS" and u["experiment"]==diag["experiment"]==eid,"experiment identity mismatch")
            require(u["randomized_unit"]==p["unit"] and u["outcome_id"]==p["primary_metric"],"estimand mismatch")
            require(diag["ship_eligible"] is False and diag["decision"]=="hold_not_approved","unsafe experiment decision")
            failed=[k for k,v in diag["checks"].items() if not v]
            require(failed==diag["failed_or_unverified_checks"] and bool(failed),"decision blocker drift")
            row.update(decision=diag["decision"],effect=u["experiment_itt_effect"],
                       ci=[u["experiment_ci_lower"],u["experiment_ci_upper"]],blockers=failed)
        rows.append(row)
    return {"status":"candidate_private_fixture_only","registered_experiments":len(rows),
            "observed_inference_reports":sum(r["observed_fixture_available"] for r in rows),
            "ship_eligible":0,"rows":rows}

def apportion(total,weights):
    require(type(total) is int and total>=0 and bool(weights),"invalid allocation")
    require(all(w>=0 for w in weights.values()) and sum(weights.values())>0,"invalid weights")
    exact={k:Fraction(total)*w/sum(weights.values()) for k,w in weights.items()}
    result={k:int(v) for k,v in exact.items()}
    for k in sorted(exact,key=lambda k:(-(exact[k]-result[k]),k))[:total-sum(result.values())]:
        result[k]+=1
    require(sum(result.values())==total and all(v>=0 for v in result.values()),"budget conservation")
    return result

def budget_scenarios(rows):
    data={};excluded=[]
    for r in rows:
        if r["age_day"]!=90:continue
        key=(r["universe"],r["channel"])
        require(key not in data and key not in excluded,"duplicate channel age")
        spend=r["spend_minor"]
        if not r["paid"] or not spend:
            excluded.append(key);continue
        net=r["paid_install_net_minor"]
        require(type(spend) is int and spend>0 and type(net) is int,"invalid mature cost or receipt")
        data[key]=(spend,net)
    by=defaultdict(dict)
    for (u,ch),value in data.items():by[u][ch]=value
    results=[]
    for u,channels in sorted(by.items()):
        cost={k:v[0] for k,v in channels.items()};total=sum(cost.values())
        ratio={k:Fraction(v[1],v[0]) for k,v in channels.items()}
        allocations={"observed_mix":cost,
                     "budget_minus20pct":apportion(total*80//100,cost),
                     "budget_plus20pct":apportion(total*120//100,cost)}
        if len(cost)>=2:
            low=min(cost,key=lambda k:(ratio[k],k));high=max(cost,key=lambda k:(ratio[k],k))
            # No more than 10% of either historical channel budget is moved.
            if ratio[high]>ratio[low]:
                moved=min(cost[low],cost[high])//10
                if moved:
                    tilt=dict(cost);tilt[low]-=moved;tilt[high]+=moved
                    allocations["illustrative_10pct_channel_tilt"]=tilt
        scenarios=[]
        for name,allocation in allocations.items():
            estimate=sum(ratio[k]*v for k,v in allocation.items())
            # Signed receipts: stress absolute magnitude, not a sign-dependent multiplier.
            uncertainty=sum(abs(ratio[k]*v)/5 for k,v in allocation.items())
            budget=sum(allocation.values())
            scenarios.append({"scenario":name,"budget_minor":budget,"allocation_minor":allocation,
                 "illustrative_net_receipts_minor":float(estimate),
                 "receipt_stress_low_minor":float(estimate-uncertainty),
                 "receipt_stress_high_minor":float(estimate+uncertainty),
                 "illustrative_net_roas":float(estimate/budget) if budget else None})
            require(all(isfinite(x) for x in (float(estimate),float(uncertainty))),"nonfinite scenario")
            if name in ("observed_mix","illustrative_10pct_channel_tilt"):
                require(budget==total,"fixed budget drift")
            if name=="observed_mix":
                require(estimate==sum(v[1] for v in channels.values()),"baseline receipts mismatch")
        results.append({"universe":u,"historical_mature_paid_cost_minor":total,"scenarios":scenarios})
    return {"status":"candidate_private_fixture_only" if results else "insufficient_mature_paid_cost",
            "universe_scenarios":results,"excluded_organic_or_zero_cost_channels":len(excluded),
            "decision":"hold_budget_reallocation",
            "limitations":"D90 mature paid install-attributed historical ratios, linear proportional accounting sensitivity with illustrative +/-20% signed receipt stress. Not causal marginal ROI, diminishing returns, uncertainty intervals or an allocation recommendation. Excludes organic and zero-cost channels."}

def focused():
    assert apportion(5,{"a":1,"b":1})=={"a":3,"b":2}
    def row(ch,spend,net,paid=True):
        return {"universe":"u","channel":ch,"age_day":90,"paid":paid,"spend_minor":spend,"paid_install_net_minor":net}
    a=budget_scenarios([row("a",100,-50),row("b",200,400),row("organic",0,None,False)])
    s={r["scenario"]:r for r in a["universe_scenarios"][0]["scenarios"]}
    assert s["observed_mix"]["illustrative_net_receipts_minor"]==350
    assert s["illustrative_10pct_channel_tilt"]["allocation_minor"]=={"a":90,"b":210}
    assert s["observed_mix"]["receipt_stress_low_minor"]==260
    assert budget_scenarios([])["status"]=="insufficient_mature_paid_cost"

def validate(protocols,observed,channel_rows):
    focused()
    matrix=experiment_matrix(protocols,observed)
    try:experiment_matrix(protocols,{})
    except ValueError:pass
    else:raise AssertionError("missing observed evidence accepted")
    return matrix,budget_scenarios(channel_rows)
