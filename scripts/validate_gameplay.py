"""Independent event replay of integrated gameplay fixture."""
import json,sys,hashlib
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from gameplay import generate,UNIVERSE
from canonical_config import GameConfig,read

def main():
    events,states=generate();small=generate(30);assert small==generate(30,reverse=True);assert small!=generate(30,202602)
    g=GameConfig();schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    ids=set();registered={};sessions={};attempts={};terminal=set();transactions=set();balance=defaultdict(int);xp=defaultdict(int);levels=defaultdict(lambda:1);wins=Counter();losses=Counter();active=defaultdict(set);tutorial=defaultdict(list);tutorial_attempts={};tutorial_terminal=set();skipped=set();features=defaultdict(set);upgrades=Counter();crashes=set();counts=Counter();seconds=0
    for e in events:
        schema.validate(e);assert e["universe_id"]==UNIVERSE and e["event_id"] not in ids;ids.add(e["event_id"])
        name=e["event_name"];p=e["player_id"];sid=e["session_id"];v=e["properties"];t=datetime.fromisoformat(e["event_timestamp"]);counts[name]+=1
        if name=="account_created":registered[p]=t
        elif p is not None:assert p in registered and registered[p]<=t
        if name=="session_start":
            assert sid not in sessions and sid==v["session_id"]
            sessions[sid]=[p,t,None,False]
        elif sid is not None:
            assert sid in sessions and sessions[sid][0]==p and sessions[sid][2] is None and sessions[sid][1]<=t
        if name=="session_end":
            assert v["session_id"]==sid and sessions[sid][3]
            assert (v["end_reason"]=="crash")== (sid in crashes)
            assert 0<(t-sessions[sid][1]).total_seconds()<=3600
            sessions[sid][2]=t
        elif name=="heartbeat":
            st=datetime.fromisoformat(v["interval_start"]);assert st==sessions[sid][1] and not sessions[sid][3]
            assert v["active_seconds"]==int((t-st).total_seconds())>0
            sessions[sid][3]=True;seconds+=v["active_seconds"]
        elif name=="game_crashed":assert sid not in crashes;crashes.add(sid)
        elif name=="tutorial_step_started":
            a=v["step_attempt_id"];assert a not in tutorial_attempts and p not in skipped
            assert v["step_id"]==g.rules["tutorial"]["steps"][len(tutorial[p])]
            tutorial_attempts[a]=(p,sid,v["step_id"])
        elif name in ("tutorial_step_completed","tutorial_skipped"):
            a=v["step_attempt_id"];assert tutorial_attempts[a]==(p,sid,v["step_id"]) and a not in tutorial_terminal
            tutorial_terminal.add(a)
            if name=="tutorial_skipped":skipped.add(p)
            else:tutorial[p].append(v["step_id"])
        elif name=="level_started":
            a=v["attempt_id"];assert a not in attempts and (p in skipped or len(tutorial[p])==5)
            attempts[a]=(p,sid,t,v["level_id"]);active[p].add(t.date())
        elif name in ("level_completed","level_failed"):
            a=v["attempt_id"];old=attempts[a];assert old[:2]==(p,sid) and old[3]==v["level_id"] and a not in terminal
            assert int((t-old[2]).total_seconds())==v["duration_seconds"];terminal.add(a)
            if name=="level_completed":wins[p]+=1
            else:losses[p]+=1
        elif name=="xp_earned":assert v["source_id"] in terminal;xp[p]+=v["xp_delta"]
        elif name=="player_level_up":
            assert v["old_level"]==levels[p] and v["new_level"]>levels[p]
            levels[p]=v["new_level"];assert levels[p]==g.level_for_xp(xp[p],t.date())
        elif name in ("currency_earned","currency_spent"):
            key=v["currency_txn_id"];assert key not in transactions;transactions.add(key)
            balance[p]+=v["amount"]*(1 if name=="currency_earned" else -1);assert balance[p]>=0
        elif name=="equipment_upgraded":
            upgrades[p]+=1;assert v["upgrade_level"]==upgrades[p]
        elif name=="feature_unlocked":
            f=v["feature_id"];assert f not in features[p] and g.feature_unlocked(f,levels[p],len(tutorial[p])==5,p in skipped);features[p].add(f)
    assert all(v[2] is not None for v in sessions.values()) and set(attempts)==terminal
    assert len(registered)==len(states)==300
    for s in states:
        p=s["player_id"];assert (s["gold"],s["xp"],s["level"],s["wins"],s["failures"],s["active_days"],s["upgrade_level"])==(balance[p],xp[p],levels[p],wins[p],losses[p],len(active[p]),upgrades[p])
        assert s["activated"]==(len(tutorial[p])==5 and wins[p]>0)
    for name in ("tutorial_step_completed","tutorial_skipped","game_crashed","level_completed","level_failed","equipment_upgraded"):assert counts[name]>0,name
    report={"status":"PASS","universe":UNIVERSE,"players":len(states),"max_days_per_account":45,"events":len(events),"event_types":len(counts),"event_counts":dict(sorted(counts.items())),"foreground_seconds":seconds,"qualified_player_days":sum(len(v) for v in active.values()),"activated_players":sum(s["activated"] for s in states),"event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"300-account integrated fixture, age-limited to 45 days. No full historical event scale, secondary-device gameplay, payments, treatment or calibrated scenario effects. Raw events not uploaded."}
    out=R/"build/phase0c/gameplay_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
