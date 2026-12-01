"""Explicit local scale diagnostic, never a hosted Actions large-data run.

Run each stage in a separate Linux process, measure GNU time max RSS and wall time.
Keep all outputs in build/private. Budgets are candidate gates, not production SLA.
"""
import argparse,json,os,platform,shutil,signal,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/"build/private"
PROFILES={"SMOKE":300,"DEV":5000,"STANDARD":100000}
STAGES=("events","core","marts","metrics","forecast")

def validate_request(profile,out,allow,hosted):
    if profile not in PROFILES:raise ValueError("unknown profile")
    if hosted:raise ValueError("scale diagnostics are local only")
    if profile!="SMOKE" and not allow:raise ValueError("explicit large local run opt-in required")
    out=Path(out).resolve()
    if out==PRIVATE.resolve() or not out.is_relative_to(PRIVATE.resolve()):raise ValueError("output must be a new subdirectory of build/private")
    if out.exists():raise FileExistsError(out)
    return out

def commands(profile,out,seed,batch_size):
    events=out/"events";db=out/"core.duckdb"
    generator=["simulator/partitioned_pipeline.py","--profile",profile,"--out",str(events),"--seed",str(seed),"--batch-size",str(batch_size)]
    if profile!="SMOKE":generator.append("--allow-large-local-run")
    return {
        "events":generator,
        "core":["simulator/core_warehouse.py","--dataset",str(events),"--out",str(db)],
        "marts":["simulator/analytical_marts.py","--db",str(db),"--as-of-exclusive","2026-01-01"],
        "metrics":["simulator/measure_metrics.py","--db",str(db),"--start","2024-01-01","--end","2025-12-31"],
        "forecast":["simulator/forecast_baseline.py","--db",str(db)]
    }

def parse_time(path):
    seconds,rss=path.read_text().strip().split()
    seconds=float(seconds);rss=int(rss)
    if seconds<0 or rss<0:raise ValueError("invalid GNU time output")
    return seconds,rss

def budget_ok(wall,rss,wall_limit,rss_limit_mib):
    return 0<=wall<=wall_limit and 0<=rss<=rss_limit_mib*1024

def directory_bytes(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink())

def write_report(out,report):
    tmp=out/"scale_evidence.tmp"
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    tmp.replace(out/"scale_evidence.json")

def run_stage(name,args,out,wall_limit,rss_limit_mib):
    stamp=out/(name+".time");log=out/(name+".json");err=out/(name+".stderr")
    start=time.monotonic()
    timed_out=False
    with log.open("x") as stdout,err.open("x") as stderr:
        proc=subprocess.Popen(["/usr/bin/time","-f","%e %M","-o",str(stamp),sys.executable,*args],cwd=ROOT,stdout=stdout,stderr=stderr,start_new_session=True)
        try:proc.wait(timeout=wall_limit)
        except subprocess.TimeoutExpired:
            timed_out=True
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    elapsed=round(time.monotonic()-start,3)
    measured=None
    if stamp.is_file() and proc.returncode==0:measured=parse_time(stamp)
    result={"stage":name,"returncode":proc.returncode,"timed_out":timed_out,"wall_seconds":elapsed,"gnu_time_seconds":measured[0] if measured else None,"peak_rss_kib":measured[1] if measured else None,"wall_limit_seconds":wall_limit,"rss_limit_mib":rss_limit_mib,"within_candidate_budget":bool(measured and not timed_out and budget_ok(elapsed,measured[1],wall_limit,rss_limit_mib)),"output_bytes_after_stage":directory_bytes(out),"disk_free_after_stage":shutil.disk_usage(out).free}
    if proc.returncode==0 and not timed_out:
        try:
            payload=json.loads(log.read_text())
            if not isinstance(payload,dict):raise ValueError("stage output not object")
            result["summary_status"]=payload.get("status","completed")
        except (ValueError,OSError):result["within_candidate_budget"]=False
    return result

def run(profile,out,seed,batch_size,allow,wall_limit,rss_limit_mib,min_free_gib):
    out=validate_request(profile,out,allow,os.getenv("GITHUB_ACTIONS")=="true")
    if platform.system()!="Linux" or not Path("/usr/bin/time").is_file():raise RuntimeError("Linux and GNU time required")
    if not 1<=batch_size<=500 or min(wall_limit,rss_limit_mib,min_free_gib)<=0:raise ValueError("invalid limits")
    out.parent.mkdir(parents=True,exist_ok=True)
    minimum=min_free_gib*1024**3
    if shutil.disk_usage(out.parent).free<minimum:raise RuntimeError("insufficient free disk before run")
    out.mkdir(exist_ok=False)
    report={"status":"RUNNING","profile":profile,"players":PROFILES[profile],"seed":seed,"batch_size":batch_size,"python":platform.python_version(),"platform":platform.system(),"cpu_count":os.cpu_count(),"stages":[],"limitations":"Local synthetic candidate scale diagnostic only. GNU time reports max RSS, not a process-tree sum or hard memory cap. Disk guard checks between stages, not peak transient spill. Timeout kills process group; failed outputs remain private for diagnosis. No proof of canonical readiness, calibration, joint experiments or release. No upload."}
    write_report(out,report)
    try:
        for name,args in commands(profile,out,seed,batch_size).items():
            if shutil.disk_usage(out).free<minimum:raise RuntimeError("free disk below requested reserve")
            result=run_stage(name,args,out,wall_limit,rss_limit_mib);report["stages"].append(result)
            write_report(out,report)
            if not result["within_candidate_budget"]:raise RuntimeError("stage failed or exceeded candidate budget: "+name)
        manifest=json.loads((out/"events/manifest.json").read_text())
        core=json.loads((out/"core.json").read_text());marts=json.loads((out/"marts.json").read_text());metrics=json.loads((out/"metrics.json").read_text());forecast=json.loads((out/"forecast.json").read_text())
        if manifest["players"]!=PROFILES[profile] or manifest["seed"]!=seed or core["source_logical_sha256"]!=manifest["logical_sha256"] or core["accepted_events"]!=manifest["events"]:raise ValueError("stage provenance mismatch")
        report.update(status="PASS",logical_sha256=manifest["logical_sha256"],events=manifest["events"],parquet_bytes=manifest["file_bytes"],core_tables=core["materialized_tables"],mart_tables=marts["materialized_marts"],candidate_metric_count=len(metrics["metrics"]),forecast_groups=len(forecast["summaries"]))
    except Exception as e:
        report.update(status="FAILED",error=str(e));write_report(out,report);raise
    write_report(out,report);return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--profile",choices=PROFILES,default="SMOKE");p.add_argument("--out",type=Path,required=True);p.add_argument("--seed",type=int,default=202601);p.add_argument("--batch-size",type=int,default=50);p.add_argument("--allow-large-local-run",action="store_true")
    p.add_argument("--wall-limit-seconds",type=int,required=True);p.add_argument("--rss-limit-mib",type=int,required=True);p.add_argument("--min-free-gib",type=float,required=True)
    a=p.parse_args();report=run(a.profile,a.out,a.seed,a.batch_size,a.allow_large_local_run,a.wall_limit_seconds,a.rss_limit_mib,a.min_free_gib);print(json.dumps(report,indent=2))
if __name__=="__main__":main()
