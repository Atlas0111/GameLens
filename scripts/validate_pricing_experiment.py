"""E04 focused payment path and observed mature ITT replay."""
import sys,json,hashlib
from collections import defaultdict,Counter
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from gameplay import generate
from pricing_experiment import PricingTrial,UNIVERSE
from commerce import Commerce
from canonical_config import read,GameConfig
def utc(d,h=0):return datetime(d.year,d.month,d.day,h,tzinfo=timezone.utc)

def focused(game,rules):
    day=date(2024,9,1);found={}
    for i in range(100):
        p=f"price-unit-{i}"
        trial=PricingTrial(UNIVERSE,p,"NA");trial.store_days.add(day-timedelta(days=1))
        rows=[]
        def emit(name,t,props,sid=None):rows.append((name,t,props))
        trial.begin_day(day,utc(day),emit)
        arm=trial.row.variant
        if arm in found:continue
        prices=[]
        def propensity(s,price):prices.append(price);return 1
        def draw(s,name,d,i):return .9 if name=="payment_failure" else 0
        eng=SimpleNamespace(game=game,feature=lambda s,name:True,draw=draw,purchase_probability=propensity)
        state=SimpleNamespace(player_id=p,day_active=True,gems=0)
        shop=Commerce(eng,state,day+timedelta(days=31),pricing=trial)
        shop.visit(day,0,p+":session",utc(day,12),emit,lambda *args:None)
        expected=rules["treatment_price_minor"] if arm=="treatment" else rules["control_price_minor"]
        purchase=next(v for n,t,v in rows if n=="purchase_completed")
        assert purchase["sku_id"]==rules["sku_id"] and purchase["gross_minor"]==expected and prices==[expected]
        assert [n for n,t,v in rows].index("experiment_exposed")<[n for n,t,v in rows].index("store_viewed")
        shop.due(day+timedelta(days=2),emit)
        refund=next(v for n,t,v in rows if n=="purchase_refunded")
        assert refund["refund_minor"]==expected and refund["tax_reversal_minor"]==purchase["tax_minor"] and refund["fee_reversal_minor"]==purchase["fee_minor"]
        assert shop.snapshot()["net_receipts_minor"]==0
        assert trial.price(shop.skus[rules["sku_id"]],day+timedelta(days=30))==rules["control_price_minor"]
        found[arm]=expected
        if len(found)==2:break
    assert set(found)=={"control","treatment"}
    no=PricingTrial(UNIVERSE,"no-eligible","NA")
    no.begin_day(day,utc(day),lambda *args:None);assert no.row is None
    # Complete-day lookback: same-day and eight-day-old visits are not eligible.
    for visit_day in (day,day-timedelta(days=8)):
        invalid=PricingTrial(UNIVERSE,"outside-lookback","NA")
        invalid.store_days.add(visit_day)
        invalid.begin_day(day,utc(day),lambda *args:None)
        assert invalid.row is None
    return found

def main():
    g=GameConfig();rules=read("config/pricing_experiment_rules.json");prices=focused(g,rules)
    events,states=generate(600,pricing_experiment=True)
    assert generate(20,pricing_experiment=True)==generate(20,reverse=True,pricing_experiment=True)
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    dates={};stores=defaultdict(set);assigned={};exposed={};postings=defaultdict(list);orders={};seen=set()
    skus={x["id"]:x for x in g.rules["skus"]}
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in seen;seen.add(e["event_id"])
        p=e["player_id"];name=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);d=t.date()
        if name=="account_created":dates[p]=d
        elif name=="experiment_assigned":
            assert v["experiment_id"]=="E04" and p not in assigned and t==utc(d)
            assert date(2024,9,1)<=d<=date(2024,9,30) and any(1<=(d-x).days<=7 for x in stores[p])
            assigned[p]=(t,v["variant"])
        elif name=="experiment_exposed":
            a,arm=assigned[p];assert p not in exposed and a<=t<a+timedelta(days=30) and v["variant"]==arm
            exposed[p]=t
        elif name=="store_viewed":stores[p].add(d)
        elif name=="purchase_completed":
            price=skus[v["sku_id"]]["price_minor"]
            if p in exposed and p in assigned and assigned[p][1]=="treatment" and exposed[p]<=t<assigned[p][0]+timedelta(days=30) and v["sku_id"]==rules["sku_id"]:price=rules["treatment_price_minor"]
            m=g.settlement(price);assert all(v[k]==m[k] for k in ("gross_minor","tax_minor","fee_minor"))
            oid=v["order_id"];assert oid not in orders;orders[oid]=(p,m)
            postings[p].append((t,m["net_receipts_minor"]))
        elif name=="purchase_refunded":
            owner,m=orders[v["order_id"]];assert owner==p and v["refund_minor"]==m["gross_minor"]
            assert v["tax_reversal_minor"]==m["tax_minor"] and v["fee_reversal_minor"]==m["fee_minor"]
            postings[p].append((t,-m["net_receipts_minor"]))
    arms={}
    for arm in ("control","treatment"):
        ids=[p for p,(t,a) in assigned.items() if a==arm]
        mature=[p for p in ids if assigned[p][0]+timedelta(days=30)<=utc(min(g.stop,dates[p]+timedelta(days=45)))]
        outcomes=[sum(m for t,m in postings[p] if assigned[p][0]<=t<assigned[p][0]+timedelta(days=30)) for p in mature]
        arms[arm]={"assigned":len(ids),"exposed":sum(p in exposed for p in ids),"mature":len(mature),"censored":len(ids)-len(mature),"net_receipts_minor":sum(outcomes),"mean_net_receipts_usd":sum(outcomes)/100/len(mature) if mature else None}
    assert assigned
    assert all(s["net_receipts_minor"]==sum(m for _,m in postings[s["player_id"]]) for s in states)
    report={"status":"PASS","universe":UNIVERSE,"experiment":"E04","players":len(states),"events":len(events),"focused_settlement_prices_minor":prices,"arms":arms,"decision":"inconclusive_fixture_not_powered","event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"Isolated pricing fixture; 45-day observation censoring; no E04 price-display event, population effect recovery, guardrail inference, protocol approval or production release."}
    out=R/"build/phase0c/pricing_experiment_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
