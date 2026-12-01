"""E06 paid pass settlement and reward ladder boundary fixture; observed ITT."""
import sys,json,hashlib
from collections import defaultdict,Counter
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from gameplay import generate
from pass_experiment import PassTrial,UNIVERSE
from commerce import Commerce
from liveops import LiveOps,season_at
from canonical_config import GameConfig,read
def utc(d,h=0):return datetime(d.year,d.month,d.day,h,tzinfo=timezone.utc)
def focused(g):
    day=date(2024,11,1);found={}
    for i in range(100):
        pid=f"pass-unit-{i}";trial=PassTrial(UNIVERSE,pid,"NA")
        rows=[]
        def emit(name,t,props,sid=None):rows.append((name,t,props))
        s=SimpleNamespace(player_id=pid,day_active=True,gems=0,level=10,recent_days=[day-timedelta(days=1)])
        trial.begin_day(day,utc(day),emit,s,True);arm=trial.row.variant
        if arm in found:continue
        def draw(s,name,d,i):return .999 if name in ("sku_choice","payment_failure","cosmetic_refund") else 0
        e=SimpleNamespace(game=g,feature=lambda s,name:True,draw=draw,purchase_probability=lambda s,price:.5)
        shop=Commerce(e,s,day+timedelta(days=31),season_enabled=True,pass_trial=trial)
        ops=LiveOps(e,s,shop,pass_trial=trial);season=season_at(g,day)["season_id"]
        sid=pid+":session";shop.visit(day,0,sid,utc(day,12),emit,lambda *args:None)
        m=next(v for n,t,v in rows if n=="purchase_completed")
        assert m["sku_id"]=="battle_pass" and m["gross_minor"]==999 and season in shop.paid_seasons
        assert trial.purchase_probability(day,"cosmetic_basic",.5,False)==.5
        assert trial.purchase_probability(day,"battle_pass",.5,True)==.5
        prob=trial.purchase_probability(day,"battle_pass",.5,False)
        assert (prob>.5)==(arm=="treatment")
        ops.xp[season]=1500
        ops.visit(day,0,sid,utc(day,13),emit,lambda *args:None,0,lambda n:True)
        early=sum(n=="reward_claimed" for n,t,v in rows)
        assert early==int(arm=="treatment")
        ops.xp[season]=3000
        ops.visit(day,0,sid,utc(day,14),emit,lambda *args:None,0,lambda n:True)
        ops.visit(day,0,sid,utc(day,15),emit,lambda *args:None,0,lambda n:True)
        assert sum(n=="reward_claimed" for n,t,v in rows)==1
        assert shop.inventory["cosmetic_pass"]==1 and trial.reward_tier(day+timedelta(days=30))==30
        found[arm]={"paid_price_minor":999,"claim_at_tier15":early,"purchase_probability_at_base_half":prob}
        if len(found)==2:break
    assert len(found)==2
    for recent,eligible in (([],True),([day],True),([day-timedelta(days=1)],False)):
        trial=PassTrial(UNIVERSE,"ineligible","NA")
        trial.begin_day(day,utc(day),lambda *args:None,SimpleNamespace(recent_days=recent),eligible);assert trial.row is None
    return found
def main():
    g=GameConfig();mechanism=focused(g);events,states=generate(600,pass_experiment=True)
    assert generate(20,pass_experiment=True)==generate(20,reverse=True,pass_experiment=True)
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    registered={};levels=defaultdict(lambda:1);active=defaultdict(set);assigned={};exposed={};orders={};postings=defaultdict(list);paid=defaultdict(set);xp=defaultdict(Counter);claims=set();entitlements={};seen=set()
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in seen;seen.add(e["event_id"])
        p=e["player_id"];n=e["event_name"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);d=t.date()
        if n=="account_created":registered[p]=d
        elif n=="player_level_up":levels[p]=v["new_level"]
        elif n=="level_started":active[p].add(d)
        elif n=="experiment_assigned":
            assert v["experiment_id"]=="E06" and p not in assigned and date(2024,11,1)<=d<=date(2024,11,30)
            assert levels[p]>=10 and any(1<=(d-x).days<=7 for x in active[p]);assigned[p]=(t,v["variant"])
        elif n=="experiment_exposed":
            a,arm=assigned[p];assert p not in exposed and a<=t<a+timedelta(days=30) and v["variant"]==arm;exposed[p]=t
        elif n=="purchase_completed":
            m=g.settlement(v["gross_minor"]);oid=v["order_id"];assert oid not in orders;orders[oid]=(p,m)
            postings[p].append((t,m["net_receipts_minor"]))
            if v["sku_id"]=="battle_pass":
                season=season_at(g,d)["season_id"];assert v["gross_minor"]==999 and season not in paid[p];paid[p].add(season)
        elif n=="purchase_refunded":
            owner,m=orders[v["order_id"]];assert owner==p and v["refund_minor"]==m["gross_minor"];postings[p].append((t,-m["net_receipts_minor"]))
        elif n=="pass_progressed":
            xp[p][v["season_id"]]+=v["xp_delta"];assert v["tier_after"]==xp[p][v["season_id"]]//100<=30
        elif n=="reward_entitled":
            eid=v["entitlement_id"];assert eid not in entitlements;entitlements[eid]=(p,v)
            if v["reference_type"]=="season" and v["reward_id"]=="paid_final":
                treated=p in exposed and assigned[p][1]=="treatment" and exposed[p]<=t<assigned[p][0]+timedelta(days=30)
                season=v["reference_id"];assert season in paid[p] and xp[p][season]>=(1500 if treated else 3000)
        elif n=="reward_claimed":
            eid=v["entitlement_id"];assert eid not in claims and entitlements[eid][0]==p;claims.add(eid)
    assert claims==set(entitlements)
    arms={}
    for arm in ("control","treatment"):
        ids=[p for p,(a,v) in assigned.items() if v==arm]
        mature=[p for p in ids if assigned[p][0]+timedelta(days=30)<=utc(min(g.stop,registered[p]+timedelta(days=45)))]
        y=[sum(m for t,m in postings[p] if assigned[p][0]<=t<assigned[p][0]+timedelta(days=30)) for p in mature]
        arms[arm]={"assigned":len(ids),"exposed":sum(p in exposed for p in ids),"mature":len(mature),"censored":len(ids)-len(mature),"net_receipts_minor":sum(y),"mean_net_receipts_usd":sum(y)/100/len(y) if y else None}
    assert all(s["net_receipts_minor"]==sum(m for t,m in postings[s["player_id"]]) for s in states)
    report={"status":"PASS","experiment":"E06","universe":UNIVERSE,"players":len(states),"events":len(events),"focused_mechanism":mechanism,"arms":arms,"population_paid_passes":sum(map(len,paid.values())),"decision":"inconclusive_fixture_not_powered","event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"Bounded isolated candidate; sparse eligible season population; no inference, reward display telemetry, joint interference test, or production entitlement approval."}
    out=R/"build/phase0c/pass_experiment_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
