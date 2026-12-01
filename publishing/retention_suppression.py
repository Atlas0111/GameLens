"""Conservative isolated retention partition suppression candidate.

Never a release API. No multi-query or temporal differencing assurance.
Inputs must be private aggregate counts for disjoint registration regions.
"""
import json
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
POLICY=json.loads((ROOT/"contracts/retention_suppression_candidate.json").read_text())
REGIONS=tuple(POLICY["regions"])
AGES=tuple(POLICY["ages"])
K=POLICY["minimum_cell_size"]

def preview(registration_date,age_day,rows):
    """One complete partition; an exact ALL must reconcile to disjoint leaves."""
    if not isinstance(registration_date,str) or date.fromisoformat(registration_date).isoformat()!=registration_date:raise ValueError("invalid cohort date")
    if type(age_day) is not int or age_day not in AGES:raise ValueError("unapproved age")
    by_region={}
    for row in rows:
        if set(row)!={"registration_region","mature","numerator","denominator"}:raise ValueError("unexpected field")
        region=row["registration_region"]
        if region not in (*REGIONS,"ALL") or region in by_region:raise ValueError("unsupported or duplicate region")
        n,d=row["numerator"],row["denominator"]
        if type(row["mature"]) is not bool:raise ValueError("maturity must be boolean")
        if not row["mature"]:
            if n is not None or type(d) is not int or d!=0:raise ValueError("invalid immature cell")
        elif type(n) is not int or type(d) is not int or not 0<=n<=d:raise ValueError("invalid mature counts")
        by_region[region]=row
    if set(by_region)!=set((*REGIONS,"ALL")):raise ValueError("incomplete partition")
    if len({r["mature"] for r in by_region.values()})!=1:raise ValueError("mixed maturity in cohort")
    mature=by_region["ALL"]["mature"]
    safe=False
    if mature:
        for key in ("numerator","denominator"):
            if sum(by_region[r][key] for r in REGIONS)!=by_region["ALL"][key]:raise ValueError("partition does not reconcile")
        # Entire partition is suppressed if any leaf (or total) is unsafe.
        safe=all(min(r["numerator"],r["denominator"]-r["numerator"],r["denominator"])>=K for r in by_region.values())
    status="candidate_visible" if safe else "suppressed" if mature else "immature"
    output=[]
    for region in (*REGIONS,"ALL"):
        r=by_region[region]
        output.append({"registration_date":registration_date,"age_day":age_day,"registration_region":region,"value":r["numerator"]/r["denominator"] if safe else None,"status":status})
    assert all(set(r)==set(POLICY["public_fields"]) for r in output)
    return {"status":"isolated_private_preview_only","publication_allowed":False,"rows":output}
