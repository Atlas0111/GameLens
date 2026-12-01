"""Exact aggregate-only CI shard staging and collection, no raw data transfer."""
import argparse,json,shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from validate_artifact_budget import FILES,R
ROOT=R.parents[1]
GROUPS={"data":["configuration/evidence.json","agent_evidence.json","acquisition_evidence.json","gameplay_evidence.json","commerce_evidence.json","liveops_evidence.json","integrated_evidence.json","partitioned_evidence.json","core_warehouse_evidence.json","analytical_marts_evidence.json"],"experiments":["experiment_treatment_evidence.json","pricing_experiment_evidence.json","navigation_experiment_evidence.json","pass_experiment_evidence.json","event_experiment_evidence.json","experiment_batch_evidence.json"],"legacy":["event_pilot_evidence.json","warehouse_pilot_evidence.json","bi_export_evidence.json"]}
LIMITS={"data":600000,"experiments":250000,"legacy":150000}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def inspect(root,group,exact=False):
    require(group in GROUPS,"unknown group")
    require(root.is_dir() and not root.is_symlink(),"missing shard directory")
    expected=set(GROUPS[group])
    if exact:
        paths=list(root.rglob("*"))
        require(not any(p.is_symlink() for p in paths),"symlink in shard")
        require({p.relative_to(root).as_posix() for p in paths if p.is_file()}==expected,"unexpected/missing shard file")
    total=0
    for name in sorted(expected):
        p=root/name
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),"invalid evidence path")
        total+=p.stat().st_size
        require(total<=LIMITS[group],"shard budget exceeded")
        require(isinstance(json.loads(p.read_text()),dict),"evidence must be JSON object")
    return total
def stage(source,dest,group):
    size=inspect(source,group)
    require(not dest.exists(),"staging destination exists")
    for name in GROUPS[group]:
        out=dest/name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/name,out)
    require(inspect(dest,group,True)==size,"staging mismatch")
    print(f"PASS: {group} aggregate shard {size} bytes")
def collect(source,dest):
    require(source.is_dir() and not source.is_symlink(),"missing received directory")
    require({p.name for p in source.iterdir()}=={"ci-shard-"+g for g in GROUPS},"missing/extra shard")
    sizes={g:inspect(source/("ci-shard-"+g),g,True) for g in GROUPS}
    require(sum(sizes.values())<=1_000_000,"aggregate transfer budget exceeded")
    require(not dest.exists(),"collection destination exists")
    for group,names in GROUPS.items():
        for name in names:
            out=dest/name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/("ci-shard-"+group)/name,out)
    print("PASS: collected exact evidence set",sizes)
def self_test():
    flat=[n for v in GROUPS.values() for n in v]
    require(len(flat)==len(set(flat))==len(FILES) and set(flat)==set(FILES),"shard coverage drift")
    require(sum(LIMITS.values())==1_000_000,"transfer budget drift")
    with TemporaryDirectory() as temp:
        t=Path(temp);src=t/"source";recv=t/"received"
        for name in FILES:
            p=src/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('{"status":"fixture"}')
        for g in GROUPS:stage(src,recv/("ci-shard-"+g),g)
        collect(recv,t/"combined")
        require({p.relative_to(t/"combined").as_posix() for p in (t/"combined").rglob("*.json")}==set(FILES),"collection drift")
        extra=recv/"ci-shard-data"/"raw.parquet";extra.write_text("not evidence")
        try:collect(recv,t/"rejected")
        except ValueError:pass
        else:raise AssertionError("extra file accepted")
        extra.unlink()
        (recv/"ci-shard-data"/GROUPS["data"][0]).unlink()
        try:collect(recv,t/"missing")
        except ValueError:pass
        else:raise AssertionError("missing file accepted")
    print("PASS: shard allowlist, exact union, byte budgets and missing/extra file guards")
def main():
    p=argparse.ArgumentParser();a=p.add_mutually_exclusive_group(required=True);a.add_argument("--self-test",action="store_true");a.add_argument("--stage",choices=GROUPS);a.add_argument("--collect",action="store_true");args=p.parse_args()
    if args.self_test:self_test()
    elif args.stage:stage(R,ROOT/"build/ci-shards"/args.stage,args.stage)
    else:collect(ROOT/"build/ci-received",R)
if __name__=="__main__":main()
