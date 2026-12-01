"""Fail closed before artifact upload: aggregate allowlist and size budget."""
from pathlib import Path
import sys
R=Path(__file__).resolve().parents[1]/"build/phase0c"
FILES=("event_pilot_evidence.json","warehouse_pilot_evidence.json","bi_export_evidence.json","configuration/evidence.json","agent_evidence.json","acquisition_evidence.json","gameplay_evidence.json","commerce_evidence.json","liveops_evidence.json","experiment_treatment_evidence.json","pricing_experiment_evidence.json","navigation_experiment_evidence.json","pass_experiment_evidence.json","event_experiment_evidence.json","experiment_batch_evidence.json","integrated_evidence.json","partitioned_evidence.json","core_warehouse_evidence.json","analytical_marts_evidence.json")
def check(paths,limit):
    assert paths and all(p.is_file() and p.suffix==".json" and not p.is_symlink() and p.resolve().is_relative_to(R.resolve()) for p in paths)
    size=sum(p.stat().st_size for p in paths);assert size<=limit,(size,limit)
    print(f"PASS: {len(paths)} allowlisted JSON files, {size} bytes <= {limit}")
def main():
    check([R/p for p in FILES],1_000_000)
    if "--manual" in sys.argv:
        check([R/x for x in ("experiment_calibration.json","e02_sensitivity.json","resource_benchmark.json")],1_000_000)
        check(list((R/"bi_export_pilot").rglob("*.*")),2_000_000)
if __name__=="__main__":main()
