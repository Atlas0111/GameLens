"""Evidence-driven candidate metric coverage; never a public release authorization."""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import json,sys,os,math
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from canonical_config import read
FORECAST={"forecast_mae","forecast_rmse","forecast_wape","forecast_bias","forecast_interval_coverage"}
BASE_EXPERIMENT={"experiment_itt_effect","experiment_ci_lower","experiment_ci_upper","experiment_srm_p","experiment_exposure_rate"}
E07_DESCRIPTIVE={"experiment_net_receipts_per_eligible","experiment_active_days"}
E07_INCREMENTAL={"event_incremental_receipts"}
EXPERIMENT=BASE_EXPERIMENT|E07_DESCRIPTIVE|E07_INCREMENTAL
EXPERIENCE={"network_error_rate","support_ticket_rate","survey_rating_mean","survey_response_rate"}
PLANNING={"experiment_power"}
OPTOUT={"experiment_optout_rate"}

def require(condition,message):
    if not condition:raise ValueError(message)

def check_descriptives(eid,report):
    """Reconcile unit adapter against independently counted observed fixture arms."""
    u=report["unit_measurement"];outer=report["arms"];arms=u["arms"]
    require(set(arms)==set(outer)=={"control","treatment"},"experiment arm scope mismatch")
    def equal(a,b):
        return a is None and b is None or type(a) in (int,float) and type(b) in (int,float) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
    def ratio(n,d):return n/d if d else None
    total=exposed=players=net=days=0
    for arm,r in outer.items():
        a=arms[arm]
        n=r["assigned"] if eid=="E01" else r["servers"]
        x=r["exposed"] if eid=="E01" else r["exposed_servers"]
        p=n if eid=="E01" else r["frozen_players"]
        require(all(type(v) is int and v>=0 for v in (n,x,p)) and x<=n and a["assigned_units"]==a["mature_units"]==n and a["exposed_mature_units"]==x and a["mature_players"]==p,"observed assignment/exposure counts mismatch")
        total+=n;exposed+=x;players+=p
        if eid=="E07":
            require(type(r["net_receipts_minor"]) is int and type(r["qualified_active_days"]) is int and 0<=r["qualified_active_days"]<=28*p,"invalid observed outcome support")
            require(equal(a["mean"],ratio(r["net_receipts_minor"]/100,p)),"net receipts mismatch")
            require(u["supplemental_metrics"]["arms"][arm]["qualified_active_days"]==r["qualified_active_days"],"active days mismatch")
            net+=r["net_receipts_minor"];days+=r["qualified_active_days"]
    require(equal(u["experiment_exposure_rate"],ratio(exposed,total)),"unit exposure mismatch")
    if eid=="E07":
        s=u["supplemental_metrics"]
        require(s["net_receipts_unit"]=="USD_per_eligible_player" and s["activity_unit"]=="days_per_eligible_player","supplemental units mismatch")
        require(equal(s["experiment_net_receipts_per_eligible"],ratio(net/100,players)) and equal(s["experiment_active_days"],ratio(days,players)),"supplemental value mismatch")
        from e07_incremental_receipts import reconcile
        return {**{k:s[k] for k in E07_DESCRIPTIVE},"event_incremental_receipts":reconcile(u,outer)}
    require("supplemental_metrics" not in u and "incremental_receipts" not in u,"unexpected supplemental context")
    return {}

def coverage(marts,experiments,registry,calculations,legacy,acceptance):
    definitions={r["id"]:r for r in registry}
    cal={r["metric_id"]:r for r in calculations}
    old={r["metric_id"]:r for r in legacy}
    known=set(definitions)
    require(len(known)==len(registry)==119 and len(cal)==len(calculations)==len(old)==len(legacy)==119 and known==set(cal)==set(old),"registry mismatch")
    require(all(definitions[k]["mart"]==cal[k]["mart"]==old[k]["mart"] for k in known),"mart mapping drift")
    require(marts["status"]=="PASS","mart evidence not passed")
    sql=set(marts["metric_ids"]);independent=set(marts["independent_metric_ids"])
    require(sql==set(marts["full_window_metrics"]) and len(sql)==len(marts["metric_ids"])==marts["candidate_metrics"] and independent<=sql and len(independent)==len(marts["independent_metric_ids"])==marts["independent_metric_comparisons"] and sql<=known,"metric evidence inconsistent")
    require(set(marts["pending_metric_ids"])==known-sql,"pending metric evidence mismatch")
    require(not sql&(FORECAST|EXPERIMENT|EXPERIENCE|PLANNING|OPTOUT),"metric context overlap")
    sources=defaultdict(list);nonnull=defaultdict(bool);verified=defaultdict(bool)
    for k in sql:
        sources[k].append("integrated_private_sql");nonnull[k]=marts["full_window_metrics"][k] is not None;verified[k]=k in independent
    f=marts["forecast_baseline"];require(f["status"]=="PASS" and f["candidate_forecast_metrics"]==len(FORECAST),"forecast report incomplete")
    groups=f["summaries"];require(set(groups)=={f"{target}_{h}d" for target in ("dau","net_receipts_minor") for h in (7,28)},"forecast group mismatch")
    require(f["independent_comparisons"]==len(groups)*len(FORECAST),"forecast comparisons mismatch")
    for k in FORECAST:
        require(all(k in r for r in groups.values()),"forecast metric missing")
        sources[k].append("forecast_holdout_fixture");nonnull[k]=any(r[k] is not None for r in groups.values());verified[k]=True
    require(set(experiments)=={"E01","E07"},"expected observed fixture reports")
    for eid,report in experiments.items():
        require(report["status"]=="PASS" and report["experiment"]==eid,"experiment fixture failed")
        u=report["unit_measurement"]
        require(u["experiment"]==eid and u["status"]=="candidate_fixture_only" and u["decision"]=="inconclusive_candidate_not_approved","experiment scope mismatch")
        require(u["observed_event_sha256"]==report.get("observed_sha256",report.get("event_sha256")),"experiment provenance mismatch")
        extra=check_descriptives(eid,report)
        for k in BASE_EXPERIMENT|set(extra):
            value=extra[k] if k in extra else u["srm"][k] if k=="experiment_srm_p" else u[k]
            sources[k].append(eid+"_observed_fixture")
            nonnull[k]|=value is not None
        # Existing E01 independent ITT comparison and E07 arm mean comparisons
        # do not establish independent CI/SRM/exposure procedure validation.
        if eid=="E01":verified["experiment_itt_effect"]=True
        verified["experiment_exposure_rate"]=True
        for k in extra:verified[k]=True
    from experience_scenario import validate_report
    experience=marts["experience_observation_fixture"]
    require(experience["source_universe"]==marts["universe"],"experience source universe mismatch")
    for k,value in validate_report(experience).items():
        sources[k].append("experience_observation_fixture");nonnull[k]=value is not None;verified[k]=True
    from planned_experiment_power import validate_report as validate_power,CONTEXT
    power_values=validate_power(marts["experiment_power_plan"],read("contracts/experiments.json"))
    sources["experiment_power"].append(CONTEXT);nonnull["experiment_power"]=bool(power_values);verified["experiment_power"]=True
    from e09_optout_observation import validate_report as validate_optout,CONTEXT as OPTOUT_CONTEXT
    optout=validate_optout(marts["experiment_optout_fixture"])
    sources["experiment_optout_rate"].append(OPTOUT_CONTEXT);nonnull["experiment_optout_rate"]=optout is not None;verified["experiment_optout_rate"]=True
    executed=frozenset(k for k,contexts in sources.items() if contexts)
    require(executed<=known,"unregistered executed metric")
    require(executed==sql|FORECAST|EXPERIMENT|EXPERIENCE|PLANNING|OPTOUT,"coverage context mismatch")
    rows=[]
    for k in sorted(known):
        evidence=list(sources.get(k, ()))
        rows.append({"metric_id":k,"domain":definitions[k]["domain"],"mart":definitions[k]["mart"],"definition_version":definitions[k]["version"],"legacy_fixture_status":old[k]["status"],"candidate_execution_contexts":evidence,"non_null_in_any_evidence_context":nonnull[k] if evidence else None,"independent_comparison_in_current_evidence":verified[k] if evidence else False,"release_eligible":False,"status":"candidate_executed" if evidence else "not_executed_in_current_evidence"})
    require({r["metric_id"] for r in rows if r["candidate_execution_contexts"]}==executed,"coverage row mismatch")
    by_domain=defaultdict(Counter)
    for r in rows:
        d=by_domain[r["domain"]];d["defined"]+=1;d["candidate_executed"]+=bool(r["candidate_execution_contexts"]);d["independently_compared"]+=r["independent_comparison_in_current_evidence"]
    return {"status":"PASS","defined_metrics":len(rows),"candidate_executed_distinct":len(executed),"integrated_sql_metrics":len(sql),"forecast_fixture_metrics":len(FORECAST),"experiment_fixture_metrics":len(EXPERIMENT),"experience_fixture_metrics":len(EXPERIENCE),"planning_assumption_metrics":len(PLANNING),"optout_fixture_metrics":len(OPTOUT),"independently_compared_distinct":sum(r["independent_comparison_in_current_evidence"] for r in rows),"candidate_non_null_distinct":sum(r["non_null_in_any_evidence_context"] is True for r in rows),"public_release_eligible":0,"acceptance_flags":{k:acceptance[k] for k in ("formal_freeze","phase1_formal_entry","production_release")},"by_domain":dict(sorted(by_domain.items())),"metrics":rows,"limitations":"Execution coverage is not production validation. Nulls may reflect missing denominator or insufficient sample. Contexts are not interchangeable. Legacy 13 fixture statuses remain unchanged. No public query, suppression validation, actual/guardrail power or phase freeze."}

def main():
    base=R/"build/phase0c";path=base/"analytical_marts_evidence.json"
    m=json.loads(path.read_text())
    e={eid:json.loads((base/name).read_text()) for eid,name in (("E01","experiment_treatment_evidence.json"),("E07","event_experiment_evidence.json"))}
    registry=read("contracts/metrics.json");calc=read("contracts/metric_calculations_phase0c.json");legacy=read("contracts/metric_implementation_status.json");accept=read("contracts/phase0_acceptance.json")
    from planned_experiment_power import build as build_power
    m["experiment_power_plan"]=build_power(read("contracts/experiments.json"))
    from e09_optout_observation import build as build_optout
    m["experiment_optout_fixture"]=build_optout()
    out=coverage(m,e,registry,calc,legacy,accept)
    # Focused negative path: reject a forged execution status or inconsistent ID.
    bad=dict(m,status="FAILED")
    try:coverage(bad,e,registry,calc,legacy,accept)
    except ValueError:pass
    else:raise AssertionError("failed evidence accepted")
    bad=dict(m,metric_ids=m["metric_ids"]+["unregistered_metric"])
    try:coverage(bad,e,registry,calc,legacy,accept)
    except ValueError:pass
    else:raise AssertionError("unregistered metric accepted")
    require(out["public_release_eligible"]==0 and len(out["metrics"])==119,"unsafe release coverage")
    require(out["candidate_executed_distinct"]==len(set(m["metric_ids"])|FORECAST|EXPERIMENT|EXPERIENCE|PLANNING|OPTOUT),"coverage union mismatch")
    out["registry_sha256"]=sha256((R/"contracts/metrics.json").read_bytes()).hexdigest()
    from validate_case_evidence import validate as validate_cases
    m["case_evidence_inventory"]=validate_cases(m,read("contracts/cases.json"),out)
    m["measurement_coverage"]=out
    diagnostics={eid:r["unit_measurement"]["decision_diagnostics"] for eid,r in e.items()}
    require(all(d["experiment"]==eid and d["ship_eligible"] is False and d["decision"]=="hold_not_approved" for eid,d in diagnostics.items()),"unsafe experiment decision")
    m["experiment_decision_diagnostics"]=diagnostics
    from validate_business_decisions import validate as validate_business_decisions
    matrix,scenarios=validate_business_decisions(read("contracts/experiments.json"),e,m["case_c06"]["channel_age_economics"])
    m["experiment_decision_matrix"]=matrix
    m["case_c06"]["budget_scenarios"]=scenarios
    for row in m["case_evidence_inventory"]["cases"]:
        cid=row["case_id"]
        m["case_"+cid.lower()]["linked_experiment_decisions"]=[r for r in matrix["rows"] if cid in r["cases"]]
    from generate_case_delivery import verify_candidate
    m["case_delivery_generation"]=verify_candidate(m,read("contracts/cases.json"),out)
    from validate_advanced_analytics import validate as validate_advanced_analytics
    m["advanced_analytics_review"]=validate_advanced_analytics(m,accept)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(m,indent=2,allow_nan=False)+"\n");tmp.replace(path)
    print(json.dumps({k:v for k,v in out.items() if k!="metrics"},indent=2))
def self_test():
    """Exercise the real registry with small, explicitly constructed evidence.
    No observed results or release claims are produced by these fixtures.
    """
    registry=read("contracts/metrics.json")
    calc=read("contracts/metric_calculations_phase0c.json")
    legacy=read("contracts/metric_implementation_status.json")
    accept=read("contracts/phase0_acceptance.json")
    known={r["id"] for r in registry}
    sql_ids=sorted(known-FORECAST-EXPERIMENT-EXPERIENCE-PLANNING-OPTOUT)
    assert len(sql_ids)==100
    from planned_experiment_power import build as build_power,focused as power_focused,CONTEXT
    power_focused()
    plan=build_power(read("contracts/experiments.json"))
    from e09_optout_observation import build as build_optout,focused as optout_focused,CONTEXT as OPTOUT_CONTEXT
    optout_focused()
    optout=build_optout()
    # Cover sparse, current-size, expanded-size and full SQL populations.
    for size in (0,1,98,99,len(sql_ids)):
        sql=set(sql_ids[:size])
        values={k:(0 if i%2==0 else None) for i,k in enumerate(sorted(sql))}
        independent=sorted(sql)[:size//2]
        groups={f"{target}_{h}d":{k:None for k in FORECAST} for target in ("dau","net_receipts_minor") for h in (7,28)}
        m={"status":"PASS","metric_ids":sorted(sql),"candidate_metrics":size,"full_window_metrics":values,"independent_metric_ids":independent,"independent_metric_comparisons":len(independent),"pending_metric_ids":sorted(known-sql),"forecast_baseline":{"status":"PASS","candidate_forecast_metrics":len(FORECAST),"independent_comparisons":20,"summaries":groups}}
        from experience_scenario import COVERAGE,DEN
        m["universe"]="constructed-test"
        m["experiment_power_plan"]=plan
        m["experiment_optout_fixture"]=optout
        m["experience_observation_fixture"]={"status":"PASS","context":"experience_observation_fixture","synthetic":True,"canonical_telemetry":False,"publication_allowed":False,"source_universe":m["universe"],"coverage":COVERAGE,"metrics":{k:None for k in EXPERIENCE},"numerators":{k:0 for k in EXPERIENCE},"denominators":{k:0 for k in DEN.values()},"independent_metric_ids":sorted(EXPERIENCE)}
        e={}
        for eid in ("E01","E07"):
            u={k:None for k in BASE_EXPERIMENT if k!="experiment_srm_p"}
            u.update(experiment=eid,status="candidate_fixture_only",decision="inconclusive_candidate_not_approved",observed_event_sha256="fixture-"+eid,srm={"experiment_srm_p":None})
            u["arms"]={a:{"assigned_units":0,"mature_units":0,"exposed_mature_units":0,"mature_players":0,"mean":None} for a in ("control","treatment")}
            outer={a:{"assigned":0,"exposed":0} if eid=="E01" else {"servers":0,"exposed_servers":0,"frozen_players":0,"net_receipts_minor":0,"qualified_active_days":0} for a in u["arms"]}
            if eid=="E07":u["supplemental_metrics"]={**{k:None for k in E07_DESCRIPTIVE},"arms":{a:{"qualified_active_days":0} for a in u["arms"]},"net_receipts_unit":"USD_per_eligible_player","activity_unit":"days_per_eligible_player"}
            if eid=="E07":
                from e07_incremental_receipts import build
                u.update(universe="aether-e07-fixture-v1",randomized_unit="server",as_of_exclusive="2025-02-07",outcome_id="experiment_net_receipts_per_eligible",censored_units=0)
                u["incremental_receipts"]=build(u)
            e[eid]={"status":"PASS","experiment":eid,"event_sha256":"fixture-"+eid,"unit_measurement":u,"arms":outer}
        result=coverage(m,e,registry,calc,legacy,accept)
        assert result["defined_metrics"]==119
        assert result["candidate_executed_distinct"]==size+19
        assert result["candidate_non_null_distinct"]==sum(v is not None for v in values.values())+2
        assert result["public_release_eligible"]==0
        assert result["independently_compared_distinct"]==len(independent)+16
        rows={r["metric_id"]:r for r in result["metrics"]}
        assert {k for k,r in rows.items() if r["candidate_execution_contexts"]}==sql|FORECAST|EXPERIMENT|EXPERIENCE|PLANNING|OPTOUT
        for k in known-sql-FORECAST-EXPERIMENT-EXPERIENCE-PLANNING-OPTOUT:
            assert rows[k]["status"]=="not_executed_in_current_evidence"
            assert rows[k]["non_null_in_any_evidence_context"] is None
        assert all(rows[k]["non_null_in_any_evidence_context"] is False for k in FORECAST|EXPERIMENT|EXPERIENCE)
        assert sum(d["candidate_executed"] for d in result["by_domain"].values())==size+19
        assert all(rows[k]["candidate_execution_contexts"]==["E07_observed_fixture"] for k in E07_DESCRIPTIVE|E07_INCREMENTAL)
        assert all(rows[k]["candidate_execution_contexts"]==["experience_observation_fixture"] for k in EXPERIENCE)
        assert rows["experiment_power"]["candidate_execution_contexts"]==[CONTEXT] and rows["experiment_power"]["non_null_in_any_evidence_context"] is True
        assert rows["experiment_optout_rate"]["candidate_execution_contexts"]==[OPTOUT_CONTEXT] and rows["experiment_optout_rate"]["non_null_in_any_evidence_context"] is True
        if size:
            bad=dict(m,metric_ids=m["metric_ids"]+[m["metric_ids"][0]])
            try:coverage(bad,e,registry,calc,legacy,accept)
            except ValueError:pass
            else:raise AssertionError("duplicate executed ID accepted")
    from e07_incremental_receipts import focused as incremental_focused
    incremental_focused()
    # Nonempty exposure fixture: player randomization and server randomization
    # must not use the same exposure denominator.
    u={"arms":{"control":{"assigned_units":2,"mature_units":2,"exposed_mature_units":1,"mature_players":2,"mean":None},
               "treatment":{"assigned_units":3,"mature_units":3,"exposed_mature_units":2,"mature_players":3,"mean":None}},
       "experiment_exposure_rate":.6}
    report={"unit_measurement":u,"arms":{"control":{"assigned":2,"exposed":1},"treatment":{"assigned":3,"exposed":2}}}
    assert check_descriptives("E01",report)=={}
    u["experiment_exposure_rate"]=.5
    try:check_descriptives("E01",report)
    except ValueError:pass
    else:raise AssertionError("incorrect exposure denominator accepted")
    print("PASS: measurement coverage sparse/current/expanded/full populations, null versus missing, domain totals, duplicate IDs, observed exposure reconciliation and closed release gate")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:self_test()
    elif not sys.argv[1:]:main()
    else:raise SystemExit("usage: validate_measurement_coverage.py [--self-test]")
