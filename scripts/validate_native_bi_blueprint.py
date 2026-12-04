"""Validate the native BI blueprint and reconcile reference measure semantics.
Does not execute M, DAX, or Power BI Desktop.
"""
import json,math,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_text())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate():
    b=read(R/"contracts/native_bi_blueprint.json");s=read(R/"contracts/static_query_phase0c.json");scope=read(R/"contracts/native_bi_scope.json")
    need(b["status"]=="runtime_unverified" and b["publication"]=="private_only" and b["report_count"]==1 and b["service_required"] is False,"unsafe blueprint")
    q={x["id"]:x for x in s["queries"]};f={x["id"]:x for x in b["facts"]}
    need(set(q)==set(f) and len(f)==5,"fact drift")
    for k,v in f.items():
        src=q[k];allowed=set(src["grain"])|set(src["metrics"])|set(src.get("support",[]))
        if k=="retention_cohort":allowed=set(src["grain"])|{"metric_id","mature","numerator","denominator","value"}
        need(v["grain"]==src["grain"] and set(v["fields"])==allowed,"field/grain drift")
        need(v["derived"]==(["period"] if k=="activity_period" else []),"derived column drift")
    need(b["relationships"]=="one_to_many_single_direction","unsafe relationships")
    dims=b["dimensions"];need(len({d["id"] for d in dims})==len(dims)==7,"dimension drift")
    targets={}
    for d in dims:
        for t,col in d["targets"]:
            need(t in f and col in set(f[t]["fields"])|set(f[t]["derived"]),"unknown relationship target")
            need((t,col) not in targets,"duplicate target")
            targets[t,col]=d["id"]
    for k,v in f.items():
        required={"period","registration_region"} if k=="activity_period" else set(v["grain"])
        need({col for t,col in targets if t==k}==required,"incomplete dimension coverage")
    need([p["title"] for p in b["pages"]]==[p["title"] for p in scope["pages"]],"page drift")
    need(len({m["name"] for m in b["measures"]})==len(b["measures"])==18,"measure drift")
    for m in b["measures"]:
        cols=f[m["table"]]["fields"];need(m["field"] in cols,"unknown measure field")
        need(("numerator" in m)==("denominator" in m),"incomplete ratio")
        if "numerator" in m:need(m["numerator"] in cols and m["denominator"] in cols,"unknown ratio support")
    return b
def reference(rows,m,one_dimension_each=True):
    if not one_dimension_each or len(rows)!=1:return None
    r=rows[0]
    if m["table"]=="retention_cohort" and not r["mature"]:return None
    if "numerator" in m:
        n,d=r[m["numerator"]],r[m["denominator"]]
        return None if n is None or not d else n/d/(100 if m["unit"]=="money" else 1)
    v=r[m["field"]]
    return v/100 if v is not None and m["unit"]=="money" else v
def reconcile(b):
    base=R/"build/phase0c/bi_export_pilot"
    data={f["id"]:read(base/(f["id"]+".json"))["rows"] for f in b["facts"]}
    checked=0
    for m in b["measures"]:
        rows=data[m["table"]]
        for r in rows:
            actual=reference([r],m)
            expected=r[m["field"]]
            if m["unit"]=="money" and expected is not None:expected/=100
            need((actual is None and expected is None) or actual is not None and expected is not None and math.isclose(actual,expected,rel_tol=1e-10,abs_tol=1e-10),"reference measure mismatch")
            need(reference([r],m,False) is None and reference([r,r],m) is None and reference([],m) is None,"ambiguous selection accepted")
            checked+=1
    for d in b["dimensions"]:
        def key(r,col):
            return r["start"]+"/"+r["end"] if col=="period" else r[col]
        members={key(r,d["column"]) for r in data[d["source"]]}
        for t,col in d["targets"]:need({key(r,col) for r in data[t]}<=members,"unmatched dimension member")
    print(json.dumps({"status":"PASS","reference_cells":checked,"native_runtime_verified":False,"public_release_eligible":False}))
if __name__=="__main__":
    b=validate()
    if sys.argv[1:]==["--reconcile"]:reconcile(b)
    else:
        need(not sys.argv[1:],"unsupported arguments")
        print("PASS: compact native BI blueprint static checks; runtime unverified")
