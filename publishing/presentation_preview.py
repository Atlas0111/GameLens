"""Exact-grain presentation adapter for private verified pilot assets."""
import hashlib,json,math
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def require(ok,msg):
    if not ok:raise ValueError(msg)

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def validate_showcase(config,scope):
    b=config["power_bi_showcase"];f=b["fallback"]
    require(config["decision"]==scope["decision"]=="ADR-0005" and config["primary_surface"]=="web","scope mismatch")
    require(b["route"]=="/power-bi" and b["allowed_embed_origin"]=="https://app.powerbi.com" and b["allowed_embed_path"]=="/view","invalid showcase route/origin")
    # No embed URL, screenshot or PBIX is approved in the current release state.
    require(b["mode"]=="fallback_only" and b["embed_url"] is None and b["approved_release_id"] is None,"unapproved embed")
    require(f["report_pages"]==[p["title"] for p in scope["pages"]],"report page mismatch")
    require(f["status"]=="runtime_unverified" and f["screenshots"]==[] and f["report_download"] is None,"unapproved fallback asset")
    require(len(set(b["required_before_embed"]))==5,"embed prerequisites incomplete")

def presentation_rows(contract,query,payload):
    require(set(payload)=={"query_id","rows"} and payload["query_id"]==query["id"] and isinstance(payload["rows"],list),"query mismatch")
    grain=query["grain"];metrics=query["metrics"]
    allowed_fields=set(grain)|set(metrics)|set(query.get("support",[]))
    if query["id"]=="retention_cohort":
        allowed_fields=set(grain)|{"metric_id","mature","numerator","denominator","value"}
    start=date.fromisoformat(contract["start"]);end=date.fromisoformat(contract["as_of"])
    seen=set();out=[]
    for row in payload["rows"]:
        require(isinstance(row,dict) and set(row)==allowed_fields,"unexpected source fields")
        for k in set(grain)&{"date","registration_date","start","end"}:
            require(type(row[k]) is str,"invalid date type")
            day=date.fromisoformat(row[k])
            require(start<=day<=end and day.isoformat()==row[k],"observation date outside vintage")
        if query["id"]=="retention_cohort":
            require(type(row["age_day"]) is int and type(row["mature"]) is bool,"invalid maturity fields")
            require(row["metric_id"]==f"d{row['age_day']}_retention","cohort metric identity mismatch")
        key=tuple(row[k] for k in grain)
        require(key not in seen,"ambiguous exact slice")
        seen.add(key)
        for k,allowed in query["filters"].items():
            v=row["start"]+"/"+row["end"] if k=="period" else row[k]
            require(v in allowed,"unsupported filter")
        values={}
        for metric in metrics:
            if query["id"]=="retention_cohort":
                if row["metric_id"]!=metric:continue
                raw=row["value"];state="immature" if not row["mature"] else "undefined" if raw is None else "observed"
                require(row["mature"] or raw is None,"immature value present")
            else:
                raw=row[metric];state="undefined" if raw is None else "observed"
            require(raw is None or (type(raw) in (int,float) and math.isfinite(raw)),"invalid metric value")
            unit=contract["metric_units"][metric]
            require(raw is None or unit!="ratio" or 0<=raw<=1,"ratio outside bounds")
            require(raw is None or unit!="count" or (type(raw) is int and raw>=0),"invalid count")
            display=raw/100 if raw is not None and unit=="USD_minor" else raw
            values[metric]={"value":display,"unit":"USD" if unit=="USD_minor" else unit,"state":state}
        require(bool(values),"no recognized metric")
        out.append({"slice":dict(zip(grain,key)),"metrics":values})
    return {"query_id":query["id"],"grain":grain,"as_of":contract["as_of"],"timezone":contract["timezone"],
            "synthetic":True,"publication":"private_only","rows":out}

def exact_slice(payload,filters):
    require(set(filters)==set(payload["grain"]),"incomplete or unsupported slice")
    found=[r for r in payload["rows"] if r["slice"]==filters]
    require(len(found)==1,"missing or ambiguous exact slice")
    return found[0]

def validate_preview(dest,contract,config):
    preview=config["private_preview"]
    require(preview["publication"]=="private_only" and preview["aggregation"]=="exact_slice_only","unsafe preview")
    queries={q["id"]:q for q in contract["queries"]}
    require(set(preview["queries"])==set(queries),"preview query mismatch")
    payloads={}
    for qid,q in sorted(queries.items()):
        source=load(dest/(qid+".json"))
        p=presentation_rows(contract,q,source)
        for raw,converted in zip(source["rows"],p["rows"]):
            require(exact_slice(p,converted["slice"])==converted,"slice lookup mismatch")
            for metric,v in converted["metrics"].items():
                expected=raw["value"] if qid=="retention_cohort" else raw[metric]
                if expected is not None and contract["metric_units"][metric]=="USD_minor":expected/=100
                require(v["value"]==expected,"display conversion mismatch")
        payloads[qid]=p
        if source["rows"]:
            original=source["rows"][0]
            for bad in (dict(source,rows=[dict(original,player_id="not_allowed")]),dict(source,rows=[original,original])):
                try:presentation_rows(contract,q,bad)
                except ValueError:pass
                else:raise AssertionError("invalid source shape accepted")
    for invalid in ({},{"date":"2024-02-01","platform":"PC"}):
        try:exact_slice(payloads["executive_daily"],invalid)
        except ValueError:pass
        else:raise AssertionError("unsupported slice accepted")
    retention=payloads["retention_cohort"]
    require(any(v["state"]=="immature" and v["value"] is None for r in retention["rows"] for v in r["metrics"].values()),"missing immature fixture")
    encoded=json.dumps(payloads,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return {"status":"PASS","queries":len(payloads),"rows":sum(len(p["rows"]) for p in payloads.values()),
            "presentation_sha256":hashlib.sha256(encoded).hexdigest(),"public_release_eligible":False,
            "limitations":"Private isolated pilot only. No cross-slice rollup, browser runtime, public dataset or Power BI embed approval."}

def validate(dest):
    config=load(ROOT/"contracts/web_presentation.json")
    scope=load(ROOT/"contracts/native_bi_scope.json")
    validate_showcase(config,scope)
    bad=dict(config,power_bi_showcase=dict(config["power_bi_showcase"],embed_url="https://app.powerbi.com/view?r=unreviewed"))
    try:validate_showcase(bad,scope)
    except ValueError:pass
    else:raise AssertionError("unapproved embed accepted")
    return validate_preview(dest,load(ROOT/"contracts/static_query_phase0c.json"),config)
