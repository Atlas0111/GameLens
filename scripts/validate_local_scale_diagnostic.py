"""Focused guards only; never spawn a scale run in CI."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from local_scale_diagnostic import validate_request,commands,parse_time,budget_ok,PRIVATE,STAGES
def rejected(fn,error):
    try:fn()
    except error:return
    raise AssertionError("unsafe request allowed")
def main():
    dest=PRIVATE/"unit-test-unused-output"
    rejected(lambda:validate_request("DEV",dest,False,False),ValueError)
    rejected(lambda:validate_request("STANDARD",dest,True,True),ValueError)
    rejected(lambda:validate_request("SMOKE",R/"build/public/foo",True,False),ValueError)
    rejected(lambda:validate_request("STRESS",dest,True,False),ValueError)
    rejected(lambda:validate_request("SMOKE",PRIVATE,False,False),ValueError)
    assert validate_request("DEV",dest,True,False)==dest.resolve()
    for p in ("SMOKE","DEV","STANDARD"):
        c=commands(p,dest,202601,50);assert tuple(c)==STAGES
        assert ("--allow-large-local-run" in c["events"])==(p!="SMOKE")
        assert str(dest/"core.duckdb") in c["marts"] and str(dest/"core.duckdb") in c["forecast"]
    assert budget_ok(1,1024,2,1) and not budget_ok(3,1024,2,1) and not budget_ok(1,1025,2,1)
    with TemporaryDirectory() as tmp:
        t=Path(tmp)/"sample.time";t.write_text("1.25 2048\n");assert parse_time(t)==(1.25,2048)
        t.write_text("-1 2048\n");rejected(lambda:parse_time(t),ValueError)
    print("PASS: local scale opt-in, path isolation, stage command and resource budget guards; no scale simulation executed")
if __name__=="__main__":main()
