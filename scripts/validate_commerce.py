"""Independent commerce ledger and payment reconciliation."""
import sys,json,hashlib
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from gameplay import generate
from commerce import UNIVERSE,refund_delta
from canonical_config import GameConfig,read

def main():
    # Partial refund accounting is checked separately; generation uses full cosmetics refunds only.
    parts=[refund_delta(499,23,71,0,100),refund_delta(499,23,71,100,200),refund_delta(499,23,71,300,199)]
    assert [sum(x[k] for x in parts) for k in ("refund_minor","tax_reversal_minor","fee_reversal_minor")]==[499,23,71]
    try:refund_delta(499,23,71,400,100)
    except ValueError:pass
    else:raise AssertionError("over-refund accepted")
    events,states=generate(600,commerce=True);small=generate(30,commerce=True)
    assert small==generate(30,reverse=True,commerce=True)
    g=GameConfig();skus={x["id"]:x for x in g.rules["skus"]}
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    ids=set();accounts=set();sessions={};active=set();unlocked=set();stores=set();exposures={};attempts={};terminal=set();orders={};refunds=set();payment_ids=set();inventory=defaultdict(Counter);balances=defaultdict(Counter);transactions=set();net=Counter();settled=Counter();counts=Counter();daily=Counter();gross=0;refund_total=0
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids;ids.add(e["event_id"])
        name=e["event_name"];p=e["player_id"];sid=e["session_id"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);counts[name]+=1
        if name=="account_created":accounts.add(p)
        elif p is not None:assert p in accounts
        if name=="session_start":sessions[sid]=[p,t,None]
        elif sid is not None:assert sid in sessions and sessions[sid][0]==p and sessions[sid][2] is None
        if name=="session_end":
            sessions[sid][2]=t;assert (t-sessions[sid][1]).total_seconds()<=3600
        if name=="level_started":active.add((p,t.date()))
        if name=="feature_unlocked" and v["feature_id"]=="store":unlocked.add(p)
        if name=="store_viewed":assert p in unlocked and (p,t.date()) in active;stores.add(sid)
        if name=="offer_viewed":
            assert sid in stores and settled[p]==0 and "2024-06-01"<=t.date().isoformat()<"2024-09-01"
            exposures[v["exposure_id"]]=(p,sid,v["sku_id"])
        if "payment_event_id" in v:
            k=v["payment_event_id"];assert k not in payment_ids;payment_ids.add(k)
        if name=="checkout_started":
            a=v["payment_attempt_id"];assert a not in attempts and sid in stores
            if v["offer_exposure_id"]:assert exposures[v["offer_exposure_id"]]==(p,sid,v["sku_id"])
            if v["sku_id"]=="starter_bundle":assert v["offer_exposure_id"] is not None
            attempts[a]=(p,sid,v["order_id"],v["sku_id"],v["offer_exposure_id"])
        elif name in ("payment_failed","purchase_completed"):
            a=v["payment_attempt_id"];assert a not in terminal and attempts[a][:3]==(p,sid,v["order_id"]);terminal.add(a)
            if name=="purchase_completed":
                assert attempts[a][3:]==(v["sku_id"],v["offer_exposure_id"])
                oid=v["order_id"];assert oid not in orders
                sku=skus[v["sku_id"]];expected=g.settlement(sku["price_minor"])
                assert all(v[k]==expected[k] for k in ("gross_minor","tax_minor","fee_minor"))
                orders[oid]=(p,t,sku,expected)
                settled[p]+=1;net[p]+=expected["net_receipts_minor"];daily[t.date()]+=expected["net_receipts_minor"];gross+=v["gross_minor"]
        elif name=="purchase_refunded":
            oid=v["order_id"];owner,when,sku,m=orders[oid]
            assert owner==p and t>when and oid not in refunds and sku["type"] in ("bundle","cosmetic")
            assert v["refund_minor"]==m["gross_minor"] and v["tax_reversal_minor"]==m["tax_minor"] and v["fee_reversal_minor"]==m["fee_minor"]
            refunds.add(oid);net[p]-=m["net_receipts_minor"];daily[t.date()]-=m["net_receipts_minor"];refund_total+=v["refund_minor"]
        if name in ("currency_earned","currency_spent"):
            k=v["currency_txn_id"];assert k not in transactions;transactions.add(k)
            delta=v["amount"]*(1 if name=="currency_earned" else -1);balances[p][v["currency_id"]]+=delta;assert balances[p][v["currency_id"]]>=0
            if v["reason"]=="purchase_grant":
                owner,_,sku,_=orders[v["reference_id"]];assert owner==p and sku["type"]=="gem_pack" and v["currency_id"]=="gems" and delta==sku["gem_quantity"]
        if name in ("item_acquired","item_consumed"):
            k=v["inventory_txn_id"];assert k not in transactions;transactions.add(k)
            delta=v["quantity"]*(1 if name=="item_acquired" else -1);inventory[p][v["item_id"]]+=delta;assert 0<=inventory[p][v["item_id"]]<=1
            if v["reason"] in ("purchase_grant","refund_revoke"):
                oid=v["reference_id"];assert orders[oid][0]==p and orders[oid][2]["item_id"]==v["item_id"]
                if v["reason"]=="refund_revoke":assert oid in refunds and delta==-1
    assert set(attempts)==terminal and all(v[2] for v in sessions.values())
    assert counts["purchase_completed"]>0 and counts["store_viewed"]>0
    for s in states:
        p=s["player_id"]
        assert (s["gold"],s["gems"],s["settled_orders"],s["net_receipts_minor"],s["inventory"])==(balances[p]["gold"],balances[p]["gems"],settled[p],net[p],dict(inventory[p]))
    assert sum(daily.values())==sum(net.values())
    report={"status":"PASS","universe":UNIVERSE,"players":len(states),"events":len(events),"event_types":len(counts),"event_counts":dict(sorted(counts.items())),"gross_bookings_minor":gross,"refund_minor":refund_total,"net_receipts_minor":sum(net.values()),"distinct_payers":sum(v>0 for v in settled.values()),"settled_orders":len(orders),"refunded_orders":len(refunds),"event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"600-account, age-limited integrated fixture; candidate probabilities; no pass sales, full timeline, fee corrections, generated partial refunds, calibrated scenarios or production release."}
    out=R/"build/phase0c/commerce_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
