"""Static compact BI scope validation; never claim native execution."""
def validate_scope(scope,source,acceptance,metrics):
    assert scope["decision"]==acceptance["scope_revision"]["id"]=="ADR-0005"
    assert scope["report_count"]==1 and scope["power_bi_service_required"] is False
    assert scope["web_domain_count"]==12 and scope["publication"]=="private_only"
    assert scope["status"]=="owner_approved_scope_runtime_unverified"
    assert [p["id"] for p in scope["pages"]]==["executive","monetization","retention","product"]
    queries={q["id"]:set(q["metrics"]) for q in source["queries"]}
    known={r["id"] for r in metrics}
    for p in scope["pages"]:
        assert p["queries"] and set(p["queries"])<=set(queries)
        assert p["metrics"] and set(p["metrics"])<=known
        assert set(p["metrics"])<=set().union(*(queries[q] for q in p["queries"]))
    assert {q for p in scope["pages"] for q in p["queries"]}==set(queries)
    assert next(g for g in acceptance["gates"] if g["id"]=="F07")["status"]=="open"
    assert acceptance["scope_revision"]["formal_acceptance_unchanged"] is True
    assert len(scope["runtime_acceptance"])==5

    from pathlib import Path
    import json,sys
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/"publishing"))
    from presentation_preview import validate_showcase
    validate_showcase(json.loads((root/"contracts/web_presentation.json").read_text()),scope)
