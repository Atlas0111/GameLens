"""Assemble validated private snapshots and case charts from the same evidence set."""
import json,sys,subprocess
from hashlib import sha256
from export_domain_snapshot import build as build_snapshot,R,require
from export_local_case_charts import build as build_cases

def main():
    base=R/"build/phase0c"
    source=(base/"analytical_marts_evidence.json").read_bytes()
    m=json.loads(source)
    files={eid:(base/name).read_bytes() for eid,name in (("E01","experiment_treatment_evidence.json"),("E07","event_experiment_evidence.json"))}
    e={eid:json.loads(b) for eid,b in files.items()}
    data={"schema":"private_workspace_v1","synthetic":True,"publication":"private_only",
          "source_sha256":{"marts":sha256(source).hexdigest(),**{eid:sha256(b).hexdigest() for eid,b in files.items()}},
          "snapshot":build_snapshot(m,e),"cases":build_cases(m)}
    if sys.argv[1:]==["--verify"]:
        p=subprocess.run(["node",str(R/"frontend/scripts/verify-workspace.mjs")],input=json.dumps(data,allow_nan=False),text=True,check=True,capture_output=True)
        print(p.stdout.strip());return
    require(not sys.argv[1:],"unsupported arguments")
    with (base/"private_workspace.json").open("x",encoding="utf-8") as f:
        json.dump(data,f,allow_nan=False,indent=2);f.write("\n")
    print("Private workspace written under ignored build/. Never publish.")
if __name__=="__main__":main()
