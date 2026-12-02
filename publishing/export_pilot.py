"""Private bounded BI export from the verified warehouse pilot."""
import argparse, hashlib, json, math, os, shutil
from datetime import date,timedelta
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"build/phase0c"
CONTRACT=ROOT/"contracts/static_query_phase0c.json"
REGIONS=("ALL","NA","EU","APAC","LATAM")
PLATFORMS=("ALL","iOS","Android","PC")

def read(path):return json.loads(path.read_text())
def write(path,data):
    path.write_text(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def ratio(n,d):return n/d if d else None
def days(start,end):
    return [start+timedelta(days=i) for i in range((end-start).days+1)]
def execute(con,sql,args=()):
    cur=con.execute(sql,args); names=[c[0] for c in cur.description]
    return [dict(zip(names,row)) for row in cur.fetchall()]
def date_strings(rows):
    return [{k:v.isoformat() if isinstance(v,date) else v for k,v in r.items()} for r in rows]

def export(db,dest):
    c=read(CONTRACT)
    start=date.fromisoformat(c["start"]); end=date.fromisoformat(c["as_of"]); u=c["universe"]
    if dest.exists():shutil.rmtree(dest)
    dest.mkdir(parents=True)
    assets={}
    with duckdb.connect(str(db),read_only=True) as con:
        con.execute("set TimeZone='UTC'")
        assert con.execute("select distinct universe_id from mart_player_daily").fetchall()==[(u,)]
        assets["executive_daily"]=execute(con,"""select date_key as date,dau,gross_bookings_minor as gross_bookings,
          refunds_minor as refunds,net_receipts_minor as net_receipts,arpdau_minor as arpdau
          from mart_executive_kpi where universe_id=? order by date_key""",[u])
        assets["activity_daily"]=[];assets["activity_period"]=[]
        periods=next(q["filters"]["period"] for q in c["queries"] if q["id"]=="activity_period")
        for region in REGIONS:
            rows=execute(con,"""select date_key as date,count(*) filter(where active) dau,
              sum(session_starts) sessions,sum(foreground_seconds)/60.0 playtime_minutes
              from mart_player_daily where universe_id=? and (?='ALL' or registration_region_id=?)
              group by date_key order by date_key""",[u,region,region])
            indexed={r["date"]:r for r in rows}
            for d in days(start,end):
                r=indexed.get(d,{"date":d,"dau":0,"sessions":0,"playtime_minutes":0.0})
                assets["activity_daily"].append(dict(r,registration_region=region))
            for period in periods:
                a,b=map(date.fromisoformat,period.split("/"))
                r=execute(con,"""select coalesce(sum(session_starts),0) sessions,
                  coalesce(sum(foreground_seconds),0)/60.0 playtime_minutes,
                  count(distinct player_id) filter(where active) distinct_active_players,
                  count(distinct player_id) eligible_players,count(*) filter(where active) active_player_days
                  from mart_player_daily where universe_id=? and date_key between ? and ? and (?='ALL' or registration_region_id=?)""",[u,a,b,region,region])[0]
                r["minutes_per_active"]=ratio(r["playtime_minutes"],r["distinct_active_players"])
                r["active_days_per_player"]=ratio(r["active_player_days"],r["eligible_players"])
                assets["activity_period"].append(dict(r,start=a,end=b,registration_region=region))
        assets["revenue_daily"]=[]
        for market in REGIONS:
            for platform in PLATFORMS:
                rows=execute(con,"""select date_key as date,sum(gross_bookings_minor) gross_bookings,
                  sum(refunds_minor) refunds,sum(tax_net_minor) tax_net,sum(platform_fees_net_minor) platform_fees_net,
                  sum(net_receipts_minor) net_receipts from mart_revenue_daily where universe_id=?
                  and (?='ALL' or region_id=?) and (?='ALL' or platform_id=?) group by date_key""",[u,market,market,platform,platform])
                indexed={r["date"]:r for r in rows}
                for d in days(start,end):
                    r=indexed.get(d,dict(date=d,gross_bookings=0,refunds=0,tax_net=0,platform_fees_net=0,net_receipts=0))
                    assets["revenue_daily"].append(dict(r,market=market,platform=platform))
        assets["retention_cohort"]=[]
        for region in REGIONS:
            rows=execute(con,"""select registration_date,age_day,mature,sum(mature_players) denominator,
              sum(exact_active_players) numerator from mart_retention_cohort where universe_id=?
              and (?='ALL' or registration_region_id=?) group by 1,2,3 order by 1,2""",[u,region,region])
            for r in rows:
                n,d=r["numerator"],r["denominator"];age=r["age_day"]
                assets["retention_cohort"].append(dict(r,registration_region=region,metric_id=f"d{age}_retention",value=ratio(n,d) if r["mature"] else None))
    entries=[]
    for q in c["queries"]:
        name=q["id"]; rows=date_strings(assets[name]); path=dest/(name+".json")
        write(path,{"query_id":name,"rows":rows})
        entries.append({"query_id":name,"file":path.name,"rows":len(rows),"bytes":path.stat().st_size,"sha256":sha(path)})
    manifest={"contract_version":c["contract_version"],"universe":u,"as_of":c["as_of"],"timezone":"UTC","synthetic":True,"publication":c["publication"],"source_commit":os.getenv("GITHUB_SHA","local-unversioned"),"contract_sha256":sha(CONTRACT),"event_stream_sha256":sha(OUT/"events.jsonl"),"warehouse_evidence_sha256":sha(OUT/"warehouse_pilot_evidence.json"),"metric_units":c["metric_units"],"assets":entries}
    write(dest/"manifest.json",manifest)
    return manifest

def lookup(rows,**key):
    found=[r for r in rows if all(r.get(k)==v for k,v in key.items())]
    if len(found)!=1:raise KeyError("unsupported or ambiguous slice")
    return found[0]

def validate(dest):
    c=read(CONTRACT); manifest=read(dest/"manifest.json")
    assert manifest["synthetic"] is True and manifest["contract_sha256"]==sha(CONTRACT)
    assert manifest["event_stream_sha256"]==sha(OUT/"events.jsonl") and manifest["warehouse_evidence_sha256"]==sha(OUT/"warehouse_pilot_evidence.json")
    assert {x["query_id"] for x in manifest["assets"]}=={q["id"] for q in c["queries"]}
    assert {p.name for p in dest.iterdir()}=={"manifest.json",*(x["file"] for x in manifest["assets"])}
    data={}
    for entry in manifest["assets"]:
        q=next(q for q in c["queries"] if q["id"]==entry["query_id"])
        assert entry["file"]==q["id"]+".json"
        path=dest/entry["file"];assert entry["sha256"]==sha(path) and entry["bytes"]==path.stat().st_size
        payload=read(path);assert set(payload)=={"query_id","rows"} and payload["query_id"]==q["id"]
        rows=payload["rows"];assert len(rows)==entry["rows"]
        allowed=set(q["grain"])|set(q["metrics"])|set(q.get("support",[]))
        if q["id"]=="retention_cohort":allowed=set(q["grain"])|{"metric_id","mature","numerator","denominator","value"}
        assert all(set(r)==allowed for r in rows),(q["id"],allowed)
        assert len({tuple(r[k] for k in q["grain"]) for r in rows})==len(rows)
        for r in rows:
            for k,values in q["filters"].items():
                if k=="period":assert r["start"]+"/"+r["end"] in values
                else:assert r[k] in values
            assert not any(k in r for k in ("player_id","session_id","event_id","order_id","unit_id","guild_id","properties"))
        data[q["id"]]=rows
    assert len(data["executive_daily"])==21 and len(data["activity_daily"])==105 and len(data["activity_period"])==20 and len(data["revenue_daily"])==420
    for r in data["executive_daily"]:
        d=r["date"];a=lookup(data["activity_daily"],date=d,registration_region="ALL")
        b=lookup(data["revenue_daily"],date=d,market="ALL",platform="ALL")
        assert r["dau"]==a["dau"]
        assert all(r[k]==b[k] for k in ("gross_bookings","refunds","net_receipts"))
        assert r["arpdau"]==ratio(r["net_receipts"],r["dau"])
    for r in data["revenue_daily"]:
        assert r["net_receipts"]==r["gross_bookings"]-r["refunds"]-r["tax_net"]-r["platform_fees_net"]
    for r in data["retention_cohort"]:
        assert r["metric_id"]==f"d{r['age_day']}_retention"
        assert (r["denominator"]==0 and r["numerator"] is None and r["value"] is None) if not r["mature"] else (0<=r["numerator"]<=r["denominator"] and r["value"]==ratio(r["numerator"],r["denominator"]))
    for r in data["activity_period"]:
        assert r["distinct_active_players"]<=r["eligible_players"]
        assert r["distinct_active_players"]<=r["active_player_days"]
        assert r["minutes_per_active"]==ratio(r["playtime_minutes"],r["distinct_active_players"])
        assert r["active_days_per_player"]==ratio(r["active_player_days"],r["eligible_players"])
    period=lookup(data["activity_period"],start="2024-02-01",end="2024-02-21",registration_region="ALL")
    assert period["distinct_active_players"]<period["active_player_days"]
    try:lookup(data["activity_period"],start="2024-02-02",end="2024-02-21",registration_region="ALL")
    except KeyError:pass
    else:raise AssertionError("unapproved range")
    try:lookup(data["activity_daily"],date="2024-02-01",registration_region="ALL",platform="PC")
    except KeyError:pass
    else:raise AssertionError("unapproved cross-filter")
    evidence=read(OUT/"warehouse_pilot_evidence.json")
    assert sum(r["net_receipts"] for r in data["executive_daily"])==evidence["net_receipts_minor"]
    return {"status":"PASS","assets":len(manifest["assets"]),"rows":sum(x["rows"] for x in manifest["assets"]),"bytes":sum(x["bytes"] for x in manifest["assets"]),"manifest_sha256":sha(dest/"manifest.json"),"period_distinct_active_players":period["distinct_active_players"],"period_active_player_days":period["active_player_days"],"limitations":"Private pilot only; exact precomputed slices; no frontend, arbitrary filtering, suppression guarantees for real data or production approval."}

def main():
    dest=OUT/"bi_export_pilot";db=OUT/"vertical_full.duckdb"
    first=export(db,dest);result=validate(dest)
    second=export(db,dest);assert first==second
    assert result==validate(dest)
    from presentation_preview import validate as validate_presentation
    result["presentation_preview"]=validate_presentation(dest)
    write(OUT/"bi_export_evidence.json",result)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
