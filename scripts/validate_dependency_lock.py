"""Verify clean environment matches observed version lock and requirements are consistent."""
import importlib.metadata as md
import json,platform,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def canonical(s):return re.sub(r"[-_.]+","-",s).lower()
def main():
    lock={canonical(x.split("==")[0]):x.split("==")[1] for x in (ROOT/"requirements-phase0c.lock").read_text().splitlines() if x and not x.startswith("#")}
    installed={canonical(d.metadata["Name"]):d.version for d in md.distributions()}
    missing={k:v for k,v in lock.items() if installed.get(k)!=v}
    extras=sorted(set(installed)-set(lock)-{"pip","setuptools","wheel"})
    assert not missing and not extras,(missing,extras)
    subprocess.run([sys.executable,"-m","pip","check"],check=True)
    print(json.dumps({"status":"PASS","python":platform.python_version(),"platform":platform.platform(),"locked_runtime_packages":len(lock),"installer_version":installed.get("pip"),"limitation":"Version lock only, not hash-verified wheels or container digest."},indent=2))
if __name__=="__main__":main()
