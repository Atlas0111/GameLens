"""Check configuration compilation against core contracts and boundary fixtures."""
import json,sys,hashlib
from datetime import date,datetime,timedelta
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/"simulator"))
from canonical_config import GameConfig,read
def main():
    g=GameConfig();dims=g.dimensions()
    assert dims==GameConfig().dimensions()
    assert len(dims)==12
    core={x["name"]:x for x in read("contracts/physical_core_candidate.json")}
    for name,rows in dims.items():
        contract=core[name];fields={c["name"]:c for c in contract["columns"]};pk=contract["primary_key"]
        assert rows and len({tuple(row[x] for x in pk) for row in rows})==len(rows)
        for row in rows:
            assert set(row)==set(fields),(name,set(row)^set(fields))
            for k,v in row.items():
                f=fields[k]
                if v is None:assert f["nullable"]
                elif f["type"]=="VARCHAR":assert isinstance(v,str) and v
                elif f["type"] in ("INTEGER","BIGINT"):assert type(v) is int
                elif f["type"]=="DOUBLE":assert isinstance(v,(int,float))
                elif f["type"]=="DATE":date.fromisoformat(v)
                elif f["type"]=="TIMESTAMPTZ":assert datetime.fromisoformat(v).utcoffset()==timedelta(0)
                else:raise AssertionError(f)
        for fk in contract["foreign_keys"]:
            target=fk["references"];assert target in dims
            valid={tuple(row[x] for x in fk["reference_columns"]) for row in dims[target]}
            for row in rows:
                key=tuple(row[x] for x in fk["columns"])
                assert None in key or key in valid,(name,key)
    assert len(dims["dim_date"])==731
    assert len(dims["dim_season"])==13
    seasons=dims["dim_season"]
    assert all(datetime.fromisoformat(s["ends_at"])-datetime.fromisoformat(s["starts_at"])==timedelta(days=60) for s in seasons)
    assert all(a["ends_at"]==b["starts_at"] for a,b in zip(seasons,seasons[1:]))
    assert g.xp_threshold(1)==0 and g.xp_threshold(2)==100 and g.xp_threshold(5)==800
    assert all(g.xp_threshold(l)<g.xp_threshold(l+1) for l in range(1,50))
    assert g.upgrade_cost(1)==75 and g.upgrade_cost(3)==275
    assert g.win_reward(3)=={"gold":35,"xp":24}
    assert g.level_for_xp(g.xp_threshold(50),date(2025,4,30))==40
    assert g.level_for_xp(g.xp_threshold(50),date(2025,5,1))==50
    assert not g.feature_unlocked("guild",7) and g.feature_unlocked("guild",8)
    assert not g.feature_unlocked("coop",9) and g.feature_unlocked("coop",10)
    assert not g.feature_unlocked("store",1) and g.feature_unlocked("store",1,tutorial_completed=True)
    assert g.feature_unlocked("store",1,tutorial_skipped=True)
    assert g.settlement(499)=={"gross_minor":499,"tax_minor":23,"fee_minor":71,"net_receipts_minor":405}
    groups={}
    for row in dims["dim_sku"]:
        key=tuple(row[x] for x in ("sku_id","region_id","platform_id"))
        groups.setdefault(key,[]).append((row["valid_from"],row["valid_to"]))
    for intervals in groups.values():
        ordered=sorted(intervals)
        assert all(a<b for a,b in ordered)
        assert all(a[1]<=b[0] for a,b in zip(ordered,ordered[1:]))
    scenarios=read("config/scenarios.json")
    assert len(scenarios)==16 and all(g.start<=date.fromisoformat(s["start"])<=date.fromisoformat(s["end"])<g.stop for s in scenarios)
    out=R/"build/phase0c/configuration";out.mkdir(parents=True,exist_ok=True)
    text=json.dumps(dims,sort_keys=True,separators=(",",":"))+"\n"
    (out/"candidate_dimensions.json").write_text(text)
    evidence={"status":"PASS","config_version":g.rules["version"],"dimension_rows":{k:len(v) for k,v in dims.items()},"dimension_sha256":hashlib.sha256(text.encode()).hexdigest(),"limitations":"Candidate configuration and dimensions only; no events, no actual treatment effects, not approved canonical data release."}
    (out/"evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print(json.dumps(evidence,indent=2))
if __name__=="__main__":main()
