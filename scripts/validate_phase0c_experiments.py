"""Candidate protocol and assignment invariants."""
import sys,json
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"pilot"))
from assignment import Registry,mature_itt
def load(n):return json.loads((ROOT/"contracts"/n).read_text())
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("expected rejection")
def main():
    original=load("experiments.json"); policy=load("experiment_policy_phase0c.json")
    assert len(policy["protocols"])==12
    for p,o in zip(policy["protocols"],original):
        assert (p["id"],p["unit"],p["primary_metric"],p["allocation"],p["followup_days"])==(o["id"],o["unit"],o["primary_metric"],o["allocation"],o["followup_days"])
        assert p["allocation"]==[0.5,0.5]
        assert len(p["guardrails"])==len(o["guardrails"])
    assert original[0]["enrollment_end"]=="2024-03-15"
    reg=Registry(policy,original); d=date.fromisoformat
    def enroll(e,u,day,m=None,v="u",eligible=True):
        return reg.enroll(v,e,u,"s",d(day),m or [u],eligible)
    a=enroll("E01","p","2024-03-29")
    assert a==enroll("E01","p","2024-03-29")
    reject(lambda:enroll("E01","p","2024-03-28"))
    assert a.variant in ("control","treatment")
    assert Registry(policy,original).enroll("u","E01","p","s",d("2024-03-29"),["p"],True)==a
    assert enroll("E01","late","2024-03-30") is None
    assert enroll("E02","p","2024-04-06") is None
    assert enroll("E02","q","2024-04-06",eligible=False) is None
    b=enroll("E02","q","2024-04-06")
    assert b is not None
    assert enroll("E02","p","2024-04-06",v="other") is not None
    reg.expose("u","E01","p","p",a.variant,d("2024-03-29"),"x")
    reg.expose("u","E01","p","p",a.variant,d("2024-03-29"),"x")
    assert len(reg.exposures)==1
    reject(lambda:reg.expose("u","E01","p","q",a.variant,d("2024-03-29"),"bad"))
    reject(lambda:reg.expose("u","E01","p","p","invalid",d("2024-03-29"),"bad"))
    c=enroll("E04","c","2024-09-30")
    assert c is not None and enroll("E05","c","2024-10-15") is None
    f=enroll("E05","f","2024-11-01")
    assert f is not None and enroll("E06","f","2024-11-15") is None
    assert enroll("E06","f","2024-11-16") is not None
    server=enroll("E07","server","2025-01-10",["p1","p2"])
    assert server is not None
    reject(lambda:enroll("E07","server","2025-01-10",["p1","p3"]))
    reject(lambda:reg.expose("u","E07","server","outsider",server.variant,d("2025-01-10"),"s"))
    assert mature_itt([a,b],{("u","E01","p"):0},d("2024-04-05"))[a.variant]==[0]
    reject(lambda:mature_itt([a,b],{},d("2024-04-20")))
    print("PASS: 12 protocol references; deterministic, immutable assignment; layer exclusions; server membership; exposure and mature ITT fixtures")
if __name__=="__main__":main()
