"""Validate generated event stream against schema and independent ledger invariants."""
import json
import sys
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from hashlib import sha256
from jsonschema import Draft202012Validator,FormatChecker
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"simulator"))
from event_pilot import generate,write,UNIVERSE
def main():
    events=generate()
    assert events==generate()
    assert events!=generate(202602)
    schema=json.loads((ROOT/"contracts/event.schema.json").read_text())
    validator=Draft202012Validator(schema,format_checker=FormatChecker())
    counts=Counter(); players={}; sessions={}; attempts={}; balances=defaultdict(int)
    transactions=set(); payment_events=set(); checkouts={}; terminals=set(); orders={}; refunds=set(); ids=set()
    day_seconds=defaultdict(int); revenue=defaultdict(int)
    for e in events:
        validator.validate(e)
        assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids
        ids.add(e["event_id"]); name=e["event_name"]; counts[name]+=1
        p=e["player_id"]; s=e["session_id"]; v=e["properties"]
        t=datetime.fromisoformat(e["event_timestamp"])
        assert t<=datetime.fromisoformat(e["ingested_at"])
        if name=="account_created":
            assert p not in players;players[p]=t
        else:assert p in players and players[p]<=t
        if name=="session_start":
            assert s==v["session_id"] and s not in sessions
            sessions[s]=[p,t,None]
        elif s is not None:
            assert s in sessions and sessions[s][0]==p and sessions[s][2] is None
        if name=="session_end":
            assert s==v["session_id"];sessions[s][2]=t
        elif name=="heartbeat":
            start=datetime.fromisoformat(v["interval_start"])
            assert s==v["session_id"] and start==sessions[s][1]
            assert int((t-start).total_seconds())==v["active_seconds"]
            midnight=datetime.combine(start.date()+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc)
            first=int((min(t,midnight)-start).total_seconds())
            day_seconds[(p,start.date())]+=first
            if t>midnight:day_seconds[(p,midnight.date())]+=int((t-midnight).total_seconds())
        elif name=="level_started":
            assert v["attempt_id"] not in attempts;attempts[v["attempt_id"]]=[p,s,t,v["level_id"],False]
        elif name in ("level_completed","level_failed"):
            a=attempts[v["attempt_id"]]
            assert a[:2]==[p,s] and not a[4] and a[3]==v["level_id"]
            assert int((t-a[2]).total_seconds())==v["duration_seconds"];a[4]=True
        elif name in ("currency_earned","currency_spent"):
            k=v["currency_txn_id"];assert k not in transactions;transactions.add(k)
            balances[(p,v["currency_id"])]+=v["amount"]*(1 if name=="currency_earned" else -1)
            assert balances[(p,v["currency_id"])]>=0
        if "payment_event_id" in v:
            assert v["payment_event_id"] not in payment_events;payment_events.add(v["payment_event_id"])
        if name=="checkout_started":
            a=v["payment_attempt_id"];assert a not in checkouts;checkouts[a]=(p,v["order_id"])
        elif name in ("purchase_completed","payment_failed"):
            a=v["payment_attempt_id"];assert a not in terminals and checkouts[a]==(p,v["order_id"]);terminals.add(a)
            if name=="purchase_completed":
                o=v["order_id"];assert o not in orders
                orders[o]=(p,v["gross_minor"],v["tax_minor"],v["fee_minor"])
                revenue[t.date()]+=v["gross_minor"]-v["tax_minor"]-v["fee_minor"]
        elif name=="purchase_refunded":
            o=v["order_id"];assert o not in refunds and orders[o]==(p,v["refund_minor"],v["tax_reversal_minor"],v["fee_reversal_minor"])
            refunds.add(o);revenue[t.date()]-=v["refund_minor"]-v["tax_reversal_minor"]-v["fee_reversal_minor"]
    assert len(players)==300 and all(a[4] for a in attempts.values()) and all(s[2] for s in sessions.values())
    assert set(checkouts)==terminals
    assert sum(day_seconds.values())==counts["heartbeat"]*180
    assert counts["purchase_completed"]>0 and counts["payment_failed"]>0 and counts["purchase_refunded"]>0
    assert sum(revenue.values())==sum(g-t-f for o,(p,g,t,f) in orders.items() if o not in refunds)
    path=ROOT/"build/phase0c/events.jsonl";write(events,path)
    report={"players":len(players),"events":len(events),"event_counts":dict(sorted(counts.items())),"net_receipts_minor":sum(revenue.values()),"active_seconds":sum(day_seconds.values()),"sha256":sha256(path.read_bytes()).hexdigest(),"status":"PASS","limitations":"21-day isolated synthetic fixture; no calibrated scenario effects, experiment treatments, partial refunds, retries or production ingestion."}
    (path.parent/"event_pilot_evidence.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
