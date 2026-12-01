"""Parquet round trip, content equivalence, cross-batch social and safe repeat build."""
import sys,json,time
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/"simulator"),str(R)]
from partitioned_pipeline import build,verify_parquet,source_hash
from gameplay import generate
from validate_core_warehouse import validate as validate_core
from validate_analytical_marts import validate as validate_marts

def main():
    start=time.perf_counter()
    evidence_path=R/"build/phase0c/integrated_evidence.json"
    evidence=json.loads(evidence_path.read_text())
    assert evidence["status"]=="PASS" and evidence["players"]==300 and evidence["seed"]==202601
    with TemporaryDirectory(prefix="partition-ci-",dir=evidence_path.parent) as tmp:
        root=Path(tmp)
        full=build(root/"full",300,202601,batch_size=50,reverse=True)
        assert full["logical_sha256"]==evidence["logical_sha256"]
        assert full["events"]==evidence["events"] and full["event_counts"]==evidence["event_counts"]
        assert full["write_strategy"]=="sequential_month_event_type" and full["max_open_partition_writers"]==1
        assert full["partition_count"]==len(full["files"]) and full["duckdb_memory_limit_mb"]==256
        core=validate_core(root/"full",root/"core.duckdb",evidence)
        marts=validate_marts(root/"core.duckdb",evidence,core)
        # Changed batch boundary and traversal with the same complete population.
        small=build(root/"small",60,202601,batch_size=13)
        other=build(root/"other",60,202601,batch_size=37,reverse=True)
        assert small["logical_sha256"]==other["logical_sha256"]
        ref,_=generate(60,202601,integrated=True)
        assert source_hash(ref)==small["logical_sha256"]
        del ref
        # Existing output is immutable; intentional overwrite is rejected.
        try:build(root/"small",60)
        except FileExistsError:pass
        else:raise AssertionError("overwrite permitted")
        # Physical corruption is detected before logical validation.
        file=root/"other"/other["files"][0]["path"]
        with file.open("ab") as out:out.write(b"corrupt")
        try:verify_parquet(root/"other")
        except ValueError as e:assert "checksum" in str(e)
        else:raise AssertionError("corruption not detected")
        # Failed build leaves no committed dataset or temporary stage directory.
        try:build(root/"failed",60,server_row_limit=1)
        except RuntimeError as e:assert "row budget" in str(e)
        else:raise AssertionError("server budget not enforced")
        assert not (root/"failed").exists() and not list(root.glob(".gamelens-*"))
        report={"status":"PASS","universe":full["universe"],"players":300,"events":full["events"],"logical_sha256":full["logical_sha256"],"parquet_files":len(full["files"]),"parquet_bytes":full["file_bytes"],"peak_batch_rows":full["peak_batch_rows"],"peak_social_input_rows":full["peak_social_input_rows"],"duckdb_memory_limit_mb":full["duckdb_memory_limit_mb"],"write_strategy":full["write_strategy"],"max_open_partition_writers":full["max_open_partition_writers"],"peak_partition_rows":full["peak_partition_rows"],"full_reference_equivalence":True,"batch_boundary_equivalence":True,"overwrite_rejected":True,"corruption_rejected":True,"failed_build_cleaned":True,"elapsed_seconds":round(time.perf_counter()-start,3),"limitations":"SMOKE only. Per-batch and per-server Python lists; no measured process RSS, incremental append, resume, late arrivals or scale certification."}
    (evidence_path.parent/"analytical_marts_evidence.json").write_text(json.dumps(marts,indent=2)+"\n");print(json.dumps(marts,indent=2))
    (evidence_path.parent/"core_warehouse_evidence.json").write_text(json.dumps(core,indent=2)+"\n");print(json.dumps(core,indent=2))
    out=evidence_path.parent/"partitioned_evidence.json";out.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
