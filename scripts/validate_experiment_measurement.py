"""Small deterministic measurement fixtures; never generate additional event data."""
from pathlib import Path
from datetime import date
import sys,math
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"simulator"))
from experiment_measurement import Unit,analyze,chi2_sf
from experiment_decision import focused,assess,permutation
def rejected(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("invalid outcome accepted")
def main():
    d=date(2024,2,1);stop=date(2024,3,1)
    rows=[Unit(str(i),"player","NA","control" if i<20 else "treatment",d,(str(i),),True,i%3==0,float(i%2 if i<20 else 1),1.) for i in range(40)]
    a=analyze("fixture","E01","test-v1",rows,stop)
    assert a["unit_rows"]==40 and a["experiment_itt_effect"]==.5
    assert a["experiment_ci_lower"] is not None and a["experiment_ci_upper"] is not None
    assert a["srm"]["experiment_srm_p"]==1 and a==analyze("fixture","E01","test-v1",list(reversed(rows)),stop)
    assert abs(chi2_sf(3.841458820694124,1)-.05)<1e-8
    assert abs(chi2_sf(5.991464547107979,2)-.05)<1e-8
    rejected(lambda:analyze("fixture","E01","test-v1",rows+rows[:1],stop))
    rejected(lambda:analyze("fixture","E11","test-v1",rows,stop))
    rejected(lambda:analyze("fixture","E01","test-v1",rows,date(2024,2,8)))
    bad=Unit("bad","player","NA","control",d,("bad",),True,False,None,None)
    rejected(lambda:analyze("fixture","E01","test-v1",[bad],stop))
    censored=Unit("new","player","NA","control",date(2024,2,27),("new",),False,False,None,None)
    assert analyze("fixture","E01","test-v1",rows+[censored],stop)["censored_units"]==1
    d=date(2025,1,10);stop=date(2025,2,7)
    clusters=[Unit("a","server","size","control",d,("p1",),True,True,10.,1.),Unit("b","server","size","control",d,("p2","p3","p4"),True,False,0.,3.),Unit("c","server","size","treatment",d,("p5","p6"),True,True,10.,2.),Unit("d","server","size","treatment",d,("p7","p8"),True,False,10.,2.)]
    r=analyze("fixture","E07","test-v1",clusters,stop)
    assert r["arms"]["control"]["mean"]==2.5 and r["arms"]["treatment"]["mean"]==5 and r["experiment_itt_effect"]==2.5 and r["srm"]["units"]==4
    empty=analyze("fixture","E07","test-v1",[],stop);assert empty["experiment_itt_effect"] is None and empty["experiment_exposure_rate"] is None
    focused()
    diag=assess(a,rows)
    assert not diag["ship_eligible"] and not diag["checks"]["all_candidate_guardrails_pass"]
    assert permutation(rows)==permutation(list(reversed(rows)))
    assert 0<diag["primary_randomization_diagnostic"]["p_two_sided"]<=1
    print("PASS: candidate experiment unit spine, bootstrap, weighted clusters, SRM, maturity and missing outcome gates")
if __name__=="__main__":main()
