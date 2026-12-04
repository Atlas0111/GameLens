"""Private C03 native Product Analytics supplement from validated integrated evidence.
Separate from the isolated pilot: no joins, no shared date filter, no public asset.
"""
import json,sys,math
from export_local_case_charts import build,ROOT,require
def prepare(m):
    data=build(m)
    p=data["product"];f=data["funnel"];n=p["mature_population"]
    require(sum(p["outcomes"].values())==n==f[0]["mature_registrations"],"outcome population mismatch")
    require(p["outcomes"].get("ordered_complete",0)==f[-1]["ordered_completed"],"completion mismatch")
    rows=p["difficulty"]
    require(len({(r["level"],r["version"]) for r in rows})==len(rows),"duplicate level/version")
    for r in rows:
        require(r["wins"]+r["fails"]+r["abandons"]==r["terminal"]<=r["starts"],"terminal mismatch")
        expected=r["wins"]/r["terminal"] if r["terminal"] else None
        require(r["win_rate"]==expected,"win rate mismatch")
    w=m["metric_window"]
    return {"schema":"private_native_product_v1","publication":"private_only","synthetic":True,
            "manifest_sha256":data["manifest_sha256"],"window":{k:w[k] for k in ("start","end_inclusive","as_of_exclusive")},
            "ftue_ordered":f,"ftue_outcomes":[{"outcome":k,"players":v} for k,v in sorted(p["outcomes"].items())],
            "level_difficulty":rows,"mature_registrations":n}
def main():
    base=ROOT/"build/phase0c";d=prepare(json.loads((base/"analytical_marts_evidence.json").read_text()))
    if sys.argv[1:]==["--verify"]:
        print(json.dumps({"status":"PASS","ftue_steps":len(d["ftue_ordered"]),"level_version_rows":len(d["level_difficulty"]),"native_runtime_verified":False}));return
    require(not sys.argv[1:],"unsupported arguments")
    with (base/"private_native_product.json").open("x",encoding="utf-8") as f:json.dump(d,f,allow_nan=False,indent=2);f.write("\n")
    print("Private integrated product supplement exported under ignored build/.")
if __name__=="__main__":main()
