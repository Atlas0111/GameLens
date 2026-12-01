"""Required final status gate; only explicitly expected job results may pass."""
import os
def verify(event,results):
    expected={
        "pull_request":{"preflight":"success","data":"success","experiments":"success","legacy":"success","manual":"skipped"},
        "push":{"preflight":"success","data":"skipped","experiments":"skipped","legacy":"skipped","manual":"skipped"},
        "workflow_dispatch":{"preflight":"skipped","data":"skipped","experiments":"skipped","legacy":"skipped","manual":"success"},
    }
    if event not in expected or results!=expected[event]:raise RuntimeError(f"required CI jobs did not match expected results: {event} {results}")
def self_test():
    good={"preflight":"success","data":"success","experiments":"success","legacy":"success","manual":"skipped"}
    verify("pull_request",good)
    for job in ("preflight","data","experiments","legacy"):
        for state in ("failure","cancelled","skipped",""):
            try:verify("pull_request",dict(good,**{job:state}))
            except RuntimeError:pass
            else:raise AssertionError("required job bypassed")
    verify("push",dict(good,data="skipped",experiments="skipped",legacy="skipped"))
    verify("workflow_dispatch",dict(good,preflight="skipped",data="skipped",experiments="skipped",legacy="skipped",manual="success"))
if __name__=="__main__":
    self_test()
    verify(os.environ["CI_EVENT"],{name:os.environ["CI_"+name.upper()] for name in ("preflight","data","experiments","legacy","manual")})
    print("PASS: required job outcomes")
