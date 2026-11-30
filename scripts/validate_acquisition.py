"""Validate acquisition schema, identity and matched cost cohorts."""
import sys,json,hashlib,copy
from collections import Counter,defaultdict
from pathlib import Path
from datetime import datetime,timezone
from jsonschema import Draft202012Validator,FormatChecker
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from acquisition import Acquisition,project,UNIVERSE
from canonical_config import read
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("expected rejection")
def main():
    a=Acquisition();events=a.generate(5000);cut=datetime(2026,1,1,tzinfo=timezone.utc)
    small=a.generate(300)
    assert small==a.generate(300,reversed(range(300))) and small!=Acquisition(202602).generate(300)
    schema=Draft202012Validator(read("contracts/event.schema.json"),format_checker=FormatChecker())
    for e in events:schema.validate(e)
    tables=project(events,cut);assert tables==project(events+events[:50],cut)
    tables.update(a.dimensions());tables["fact_marketing_spend"]=a.spend(5000)
    contracts={x["name"]:x for x in read("contracts/physical_core_candidate.json")}
    for name,rows in tables.items():
        c=contracts[name];fields={x["name"]:x for x in c["columns"]}
        assert len(rows)==len({tuple(r[k] for k in c["primary_key"]) for r in rows})
        for row in rows:
            assert set(row)==set(fields)
            assert all(v is not None or fields[k]["nullable"] for k,v in row.items())
        for fk in c["foreign_keys"]:
            if fk["references"] not in tables:continue
            valid={tuple(r[k] for k in fk["reference_columns"]) for r in tables[fk["references"]]}
            assert all(None in key or key in valid for key in (tuple(r[k] for k in fk["columns"]) for r in rows))
    players=tables["dim_player"];installs=tables["fact_install"];assert len(players)==5000
    initial=[r for r in installs if r["is_initial_attribution"]];assert len(initial)==5000 and len({r["player_id"] for r in initial})==5000
    assert any(r["player_id"] is None for r in installs)
    assert any(r["attribution_type"]=="reinstall" for r in installs)
    assert any(r["attribution_type"]=="cross_platform" for r in installs)
    groups=defaultdict(list)
    for r in tables["dim_identity"]:groups[r["identity_id"]].append(r)
    for rows in groups.values():
        rows.sort(key=lambda r:r["valid_from"])
        assert rows[0]["player_id"] is None and rows[-1]["valid_to"] is None
        if len(rows)==2:assert rows[0]["valid_to"]==rows[1]["valid_from"] and rows[1]["player_id"] is not None
        else:assert len(rows)==1
    first_link=next(e for e in small if e["event_name"]=="account_linked")
    cutoff=datetime.fromisoformat(first_link["event_timestamp"])
    past=project(small,cutoff)
    assert all(r["identity_id"]!=first_link["properties"]["identity_id"] or r["player_id"] is None for r in past["dim_identity"])
    bad=copy.deepcopy(events[0]);bad["region"]="invalid"
    reject(lambda:project(events+[bad],cut))
    orphan=copy.deepcopy(first_link);orphan["event_id"]="bad";orphan["properties"]["install_id"]="missing"
    reject(lambda:project(small+[orphan],cut))
    by_channel={k:{"installs":0,"paid_installs":0,"attributed_registrations":0,"spend_minor":0} for k in a.channels}
    for r in installs:
        x=by_channel[r["channel_id"]];x["installs"]+=1
        x["paid_installs"]+=int(a.channels[r["channel_id"]]["paid"])
        x["attributed_registrations"]+=int(r["is_initial_attribution"])
    for r in tables["fact_marketing_spend"]:
        assert r["spend_minor"]>=0
        by_channel[r["channel_id"]]["spend_minor"]+=r["spend_minor"]
    assert sum(x["attributed_registrations"] for x in by_channel.values())==5000
    for k,x in by_channel.items():
        spend=x["spend_minor"]
        x["cpi_minor"]=spend/x["paid_installs"] if x["paid_installs"] else None
        x["cac_minor"]=spend/x["attributed_registrations"] if a.channels[k]["paid"] and x["attributed_registrations"] else None
    report={"status":"PASS","universe":UNIVERSE,"profile":"DEV registration target","players":len(players),"events":len(events),"installs":len(installs),"unlinked_installs":sum(r["player_id"] is None for r in installs),"install_types":dict(Counter(r["attribution_type"] for r in installs)),"table_rows":{k:len(v) for k,v in tables.items()},"channels":by_channel,"event_sha256":hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"limitations":"Fixed registration target; same-day initial registration, static campaign mix, exogenous modeled budgets. No budget-response model, marketing intervention, gameplay integration or mature LTV/ROAS. Isolated fixture, not canonical release."}
    out=R/"build/phase0c/acquisition_evidence.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
