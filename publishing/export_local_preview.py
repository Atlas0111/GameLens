"""Generate an opt-in local preview from existing validated isolated pilot evidence."""
import hashlib,json
from export_pilot import ROOT,OUT,validate as validate_pilot
from presentation_preview import load,validate, presentation_rows

def main():
    dest=OUT/"bi_export_pilot"
    evidence=load(OUT/"bi_export_evidence.json")
    actual=validate_pilot(dest)
    if not all(evidence.get(k)==v for k,v in actual.items()):
        raise ValueError("pilot evidence does not match current assets")
    verified=validate(dest)
    if evidence.get("presentation_preview")!=verified:
        raise ValueError("missing or stale presentation validation")
    contract=load(ROOT/"contracts/static_query_phase0c.json")
    payloads={q["id"]:presentation_rows(contract,q,load(dest/(q["id"]+".json"))) for q in contract["queries"]}
    digest=hashlib.sha256(json.dumps(payloads,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    if digest!=verified["presentation_sha256"]:
        raise ValueError("presentation digest mismatch")
    result={"schema":"private_pilot_preview_v1","publication":"private_only","synthetic":True,
            "presentation_sha256":digest,"queries":payloads}
    path=OUT/"private_presentation_preview.json"
    with path.open("x",encoding="utf-8") as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
        f.write("\n")
    print("Private local preview written under ignored build/; never publish or upload.")
if __name__=="__main__":main()
