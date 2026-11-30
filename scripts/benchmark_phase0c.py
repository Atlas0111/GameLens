"""Measure bounded pilot stages on Linux; no full-scale extrapolation."""
import json,os,platform,subprocess,sys,time,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"build/phase0c"
STAGES=[
 ("recruitment_calibration",["pilot/calibrate_experiments.py","--profile","STANDARD"]),
 ("e02_sensitivity",["pilot/calibrate_e02.py"]),
 ("event_pilot",["scripts/validate_event_pilot.py"]),
 ("warehouse_replay",["scripts/validate_warehouse_pilot.py"]),
 ("static_export",["publishing/export_pilot.py"]),
]
BUDGET={"recruitment_calibration":120,"e02_sensitivity":180,"event_pilot":120,"warehouse_replay":240,"static_export":60}
def main():
    if platform.system()!="Linux":raise RuntimeError("Linux GNU time required")
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name,args in STAGES:
        target=OUT/(name+".time")
        start=time.perf_counter()
        subprocess.run(["/usr/bin/time","-f","%e %M","-o",str(target),sys.executable,*args],cwd=ROOT,check=True)
        elapsed,rss=target.read_text().split()
        wall=round(time.perf_counter()-start,3);peak=int(rss)
        rows.append({"stage":name,"wall_seconds":wall,"gnu_time_seconds":float(elapsed),"peak_rss_kib":peak,"wall_budget_seconds":BUDGET[name],"within_candidate_budget":wall<=BUDGET[name] and peak<=2*1024*1024})
    files={p.name:p.stat().st_size for p in OUT.iterdir() if p.is_file() and p.suffix in (".jsonl",".duckdb")}
    report={"status":"PASS" if all(r["within_candidate_budget"] for r in rows) else "BUDGET_EXCEEDED","stages":rows,"measured_wall_seconds":round(sum(r["wall_seconds"] for r in rows),3),"selected_data_file_bytes":files,"disk_free_bytes":shutil.disk_usage(OUT).free,"python":platform.python_version(),"runner_os":os.getenv("RUNNER_OS"),"runner_image":os.getenv("ImageOS"),"runner_image_version":os.getenv("ImageVersion"),"cpu_count":os.cpu_count(),"limitations":"GNU time max RSS is largest process high-water mark, not summed concurrent tree memory. Wall time excludes dependency installation and other CI steps. STANDARD is recruitment proxy only; event/dbt/export remain 300 accounts. Candidate budgets are not measured quota or production SLA."}
    (OUT/"resource_benchmark.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    assert report["status"]=="PASS", "candidate resource budget exceeded"
if __name__=="__main__":main()
