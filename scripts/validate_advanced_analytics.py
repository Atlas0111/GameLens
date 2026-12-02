"""V2 candidate evidence review; does not amend formal acceptance gates."""
from math import isfinite,isclose

def require(ok,msg):
    if not ok:raise ValueError(msg)

def review(m,acceptance):
    require(m["status"]=="PASS","mart validation failed")
    require(all(acceptance[k] is False for k in ("formal_freeze","phase1_formal_entry","production_release")),"formal acceptance changed; review policy")
    cases=m["case_evidence_inventory"]
    delivery=m["case_delivery_generation"]
    require(cases["candidate_case_evidence"]==8 and cases["full_delivery_accepted"]==0,"case scope drift")
    require(delivery["status"]=="PASS" and delivery["generated_files"]==40 and delivery["public_release_eligible"]==0,"delivery scope drift")
    f=m["forecast_candidate"]
    require(f["status"]=="PASS" and f["leakage_perturbation_checked"] is True and f["comparison_groups"]==4,"forecast validation missing")
    baseline=m["forecast_baseline"]["summaries"]
    require(set(f["summaries"])==set(baseline)=={f"{t}_{h}d" for t in ("dau","net_receipts_minor") for h in (7,28)},"forecast groups drift")
    deltas=[]
    for k,r in sorted(f["summaries"].items()):
        b=baseline[k];c=r["candidate"]
        require(c["observations"]==b["observations"]==168 and r["holdout_start"]==b["holdout_start"] and r["holdout_end"]==b["holdout_end"],"unmatched holdout")
        delta=r["mae_delta_candidate_minus_baseline"]
        require(isfinite(delta) and isclose(delta,c["forecast_mae"]-b["forecast_mae"],abs_tol=1e-9),"forecast delta mismatch")
        deltas.append({"group":k,"candidate_mae_lower":delta<0})
    p=m["player_prediction"]
    require(p["leakage_perturbation_checked"] is True,"prediction leakage check missing")
    tasks={}
    for key,case,field in (("inactivity","case_c02","temporal_inactivity_prediction"),("ltv","case_c06","temporal_ltv_prediction")):
        r=p[key];linked=m[case][field]
        require(all(linked[k]==v for k,v in r.items()),"prediction case mismatch")
        require(r["train_players"]+r["test_players"]+p["purged_players"]==p["population"],"prediction population mismatch")
        sufficient=r["train_players"]>0 and r["test_players"]>0
        require(r["status"]==("candidate_evaluated" if sufficient else "insufficient_temporal_population"),"prediction status mismatch")
        tasks[key]={"status":r["status"],"train_players":r["train_players"],"test_players":r["test_players"],"promotion_eligible":False}
    rfm=m["case_c01"]["rfm_segmentation"]
    require(sum(r["players"] for r in rfm["segments"])==rfm["population"],"RFM population mismatch")
    stress=m["case_c05"]["currency_flow_sensitivity"]
    require(stress["status"]=="candidate_private_fixture_only","economy scope mismatch")
    matrix=m["experiment_decision_matrix"]
    require(matrix["registered_experiments"]==len(matrix["rows"])==12 and matrix["observed_inference_reports"]==2 and matrix["ship_eligible"]==0,"experiment coverage mismatch")
    require(all(r["ship_eligible"] is False for r in matrix["rows"]),"unsafe experiment decision")
    budget=m["case_c06"]["budget_scenarios"]
    require(budget["decision"]=="hold_budget_reallocation","unsafe acquisition decision")
    return {"status":"candidate_evidence_reviewed","formal_acceptance":False,"public_release_eligible":False,
            "forecast_comparison":deltas,"player_prediction":tasks,
            "rfm_population":rfm["population"],"economy_scenario_rows":len(stress["scenarios"]),
            "experiments_with_observed_inference":2,"registered_experiments":12,
            "budget_status":budget["status"],"generated_case_files":40,
            "remaining_blockers":["external_or_additional_temporal_validation","formal_guardrail_bounds_and_power","behavioral_economy_counterfactual","public_data_release_review","F01_F08_formal_acceptance"]}

def validate(m,acceptance):
    result=review(m,acceptance)
    for bad in (dict(acceptance,formal_freeze=True),dict(acceptance,production_release=True)):
        try:review(m,bad)
        except ValueError:pass
        else:raise AssertionError("unapproved formal scope accepted")
    return result
