"""C06 mature channel economics and explicit noncausal sensitivity."""
from pathlib import Path
from math import isclose

SQL=Path(__file__).with_name("analysis.sql").read_text()

def ratio(a,b):
    return a/b if b else None

def close(a,b):
    assert (a is b) if a is None or b is None else isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)

def channel(row):
    universe,ch,paid,age,cohorts,installs,paid_installs,regs,spend,net,paid_net=row
    assert age in (0,30,90) and cohorts>0 and 0<=paid_installs<=installs and 0<=regs<=installs and spend>=0
    assert net is not None and paid_net is not None
    roas=ratio(paid_net,spend) if paid else None
    return {"universe":universe,"channel":ch,"paid":paid,"age_day":age,"cohorts":cohorts,
            "installs":installs,"paid_installs":paid_installs,"registrations":regs,"spend_minor":spend,
            "install_attributed_net_minor":net,"paid_install_net_minor":paid_net if paid else None,
            "cpi_minor":ratio(spend,paid_installs) if paid else None,
            "cac_minor":ratio(spend,regs) if paid else None,"roas":roas,
            "roas_sensitivity":None if roas is None else {
               "receipt_80pct_cost_120pct":roas*.8/1.2,
               "receipt_120pct_cost_80pct":roas*1.2/.8}}

def validate(c,metrics,stop):
    assert channel(("u","organic",False,90,1,1,0,1,0,500,0))["roas"] is None
    assert channel(("u","paid",True,90,1,0,0,0,100,0,0))["roas"]==0
    assert channel(("u","paid",True,90,1,1,1,1,0,100,100))["roas"] is None
    rows=[channel(r) for r in c.execute(SQL,[stop]).fetchall()]
    base=[r for r in rows if r["age_day"]==0]
    spend=sum(r["spend_minor"] for r in base)
    assert spend==metrics["marketing_spend"]
    close(ratio(spend,sum(r["paid_installs"] for r in base)),metrics["cpi"])
    close(ratio(spend,sum(r["registrations"] for r in base if r["paid"])),metrics["cac"])
    for age in (30,90):
        paid=[r for r in rows if r["age_day"]==age and r["paid"]]
        close(ratio(sum(r["paid_install_net_minor"] for r in paid),sum(r["spend_minor"] for r in paid)),metrics[f"roas_d{age}"])
    return {"case_id":"C06","status":"candidate_private_fixture_only",
            "channel_age_economics":rows,"account_registration_ltv_d30":metrics["ltv_d30"],
            "account_registration_ltv_d90":metrics["ltv_d90"],"payback_day":metrics["payback_day"],
            "decision":"hold_budget_reallocation_pending_temporal_validation",
            "limitations":"Install-attributed net and account-registration LTV are distinct anchors. Mature cohorts only; cost-only cohorts retained. Organic and zero-cost ROAS undefined. Sensitivity assumes proportional receipts and cost, not marginal ROI, diminishing returns or causal attribution."}
