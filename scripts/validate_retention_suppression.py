"""T-PUBLIC isolated retention partition tests. No source data or public export."""
from pathlib import Path
import sys,json
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"publishing"))
from retention_suppression import preview,REGIONS,K
def rows(counts,mature=True):
    leaves=[{"registration_region":r,"mature":mature,"numerator":n,"denominator":d} for r,(n,d) in zip(REGIONS,counts)]
    total={"registration_region":"ALL","mature":mature,"numerator":sum(n for n,d in counts) if mature else None,"denominator":sum(d for n,d in counts)}
    return leaves+[total]
def rejected(data,age=7):
    try:preview("2025-01-01",age,data)
    except ValueError:return
    raise AssertionError("invalid partition accepted")
def main():
    a=rows([(20,40),(30,70),(25,60),(40,100)])
    x=preview("2025-01-01",7,a)
    assert not x["publication_allowed"] and x["rows"][-1]["value"]==115/270
    assert all(r["status"]=="candidate_visible" for r in x["rows"])
    assert x==preview("2025-01-01",7,list(reversed(a)))
    # Small numerator, small complement, zero count, and zero denominator all suppress entire partition.
    for bad in ((19,100),(81,100),(0,100),(0,0),(19,19)):
        p=preview("2025-01-01",7,rows([bad,(30,70),(25,60),(40,100)]))
        assert all(r["status"]=="suppressed" and r["value"] is None for r in p["rows"])
        assert "numerator" not in json.dumps(p) and "denominator" not in json.dumps(p)
    p=preview("2025-01-01",7,rows([(None,0)]*4,False))
    assert all(r["status"]=="immature" and r["value"] is None for r in p["rows"])
    rejected(a[:-1]);rejected(a+[a[0]]);rejected(a,2)
    rejected([dict(a[0],player_id="private")]+a[1:])
    rejected(a[:-1]+[dict(a[-1],numerator=114)])
    rejected([dict(a[0],mature=False,numerator=None,denominator=0)]+a[1:])
    rejected([dict(a[0],numerator=True)]+a[1:])
    assert K==20
    print("PASS: isolated retention partition, threshold 20, full complementary suppression, immutable allowlist, mature/null and reconciliation tests; no public release")
if __name__=="__main__":main()
