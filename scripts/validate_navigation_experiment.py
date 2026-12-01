"""E05 focused discovery test plus mature assigned-population replay."""
import sys,json,hashlib
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from gameplay import generate
from navigation_experiment import NavigationTrial,UNIVERSE
from commerce import Commerce
from canonical_config import GameConfig,read
def utc(d,h=0):return datetime(d.year,d.month,d.day,h,tzinfo=timezone.utc)
def focused(g):
    day=date(2024,10,15);found={}
    for i in range(100):
        p=f"navigation-unit-{i}";nav=NavigationTrial(UNIVERSE,p,"NA")
        rows=[]
        def emit(name,t,props,sid=None):rows.append((name,t,props))
        state=SimpleNamespace(player_id=p,day_active=True,gems=0,recent_days=[day-timedelta(days=1)])
        nav.begin_day(day,utc(day),emit,state,False);arm=nav.row.variant
        if arm in found:continue
        def draw(s,name,d,i):return .75 if name=="navigation_discovery" else .99 if name=="payment_failure" or name=="cosmetic_refund" else 0
        eng=SimpleNamespace(game=g,feature=lambda s,name:True,draw=draw,purchase_probability=lambda s,p:1)
        shop=Commerce(eng,state,day+timedelta(days=15),navigation=nav)
        shop.visit(day,0,p+":session",utc(day,12),emit,lambda *args:None)
        names=[n for n,t,v in rows]
        assert names.index("experiment_exposed")<names.index("store_viewed")
        assert ("purchase_completed" in names)==(arm=="treatment")
        if arm=="treatment":assert next(v for n,t,v in rows if n=="purchase_completed")["gross_minor"]==299
        assert nav.surface(day+timedelta(days=14))=="main_store" and not nav.discovers(day+timedelta(days=14),.75)
        found[arm]={"checkout":int("checkout_started" in names),"surface":next(v["surface_id"] for n,t,v in rows if n=="store_viewed")}
        if len(found)==2:break
    assert len(found)==2
    for days,paid in (([],False),([day],False),([day-timedelta(days=1)],True)):
        n=NavigationTrial(UNIVERSE,"ineligible","NA")
        n.begin_day(day,utc(day),lambda *args:None,SimpleNamespace(recent_days=days),paid);assert n.row is None
    return found
def main():
    g=GameConfig();mechanism=focused(g);events,states=generate(600,navigation_experiment=True)
    assert generate(20,navigation_experiment=True)==generate(20,reverse=True,navigation_experiment=True)
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    assigned={};exposed={};registered={};active=defaultdict(set);purchases=defaultdict(list);seen=set();sessions={}
    skus={x["id"]:x for x in g.rules["skus"]}
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in seen;seen.add(e["event_id"])
        p=e["player_id"];n=e["event_name"];v=e["properties"];sid=e["session_id"];t=datetime.fromisoformat(e["event_timestamp"]);d=t.date()
        if n=="account_created":registered[p]=d
        elif n=="session_start":sessions[sid]=p
        elif n=="level_started":active[p].add(d)
        elif n=="experiment_assigned":
            assert v["experiment_id"]=="E05" and p not in assigned and t==utc(d) and not purchases[p]
            assert date(2024,10,15)<=d<=date(2024,11,15) and any(1<=(d-x).days<=7 for x in active[p])
            assigned[p]=(t,v["variant"])
        elif n=="experiment_exposed":
            a,arm=assigned[p];assert p not in exposed and a<=t<a+timedelta(days=14) and v["variant"]==arm and sessions[sid]==p
            exposed[p]=t
        elif n=="store_viewed":
            treated=p in exposed and assigned[p][1]=="treatment" and exposed[p]<=t<assigned[p][0]+timedelta(days=14)
            assert v["surface_id"]==("simplified_categories" if treated else "main_store")
        elif n=="purchase_completed":
            assert v["gross_minor"]==skus[v["sku_id"]]["price_minor"];purchases[p].append(t)
    assert assigned
    arms={}
    for arm in ("control","treatment"):
        ids=[p for p,(t,a) in assigned.items() if a==arm]
        mature=[p for p in ids if assigned[p][0]+timedelta(days=14)<=utc(min(g.stop,registered[p]+timedelta(days=45)))]
        y=[int(any(assigned[p][0]<=t<assigned[p][0]+timedelta(days=14) for t in purchases[p])) for p in mature]
        arms[arm]={"assigned":len(ids),"exposed":sum(p in exposed for p in ids),"mature":len(mature),"censored":len(ids)-len(mature),"first_payers":sum(y),"first_purchase_itt":sum(y)/len(y) if y else None}
    report={"status":"PASS","experiment":"E05","universe":UNIVERSE,"players":len(states),"events":len(events),"focused_mechanism":mechanism,"arms":arms,"decision":"inconclusive_fixture_not_powered","event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"Isolated candidate discovery-friction model, administrative censoring, no dedicated discovery event or cross-experiment interference; no guardrail inference or production release."}
    out=R/"build/phase0c/navigation_experiment_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
