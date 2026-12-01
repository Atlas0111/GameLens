"""Private experiment fixture outcome spine and candidate inference.

Single protocol/universe; caller supplies verified observed assignments and outcomes.
Never feed forced-arm replay, latent data, or unverified telemetry coverage.
"""
from collections import defaultdict,Counter
from dataclasses import dataclass
from datetime import date,timedelta
from math import erfc,exp,sqrt,isfinite,lgamma,log
from random import Random
import duckdb
from canonical_config import read
from core_warehouse import ident

ARMS=("control","treatment")
SUPPORTED={"E01","E04","E05","E06","E07","E08","E09","E10","E12"}

@dataclass(frozen=True)
class Unit:
    unit_id:str
    unit_type:str
    stratum:str
    variant:str
    assigned_day:date
    members:tuple
    mature:bool
    exposed:bool
    numerator:float|None
    denominator:float|None

def chi2_sf(x,df):
    if df<1 or not isfinite(x) or x<0:raise ValueError("invalid chi-square")
    if x==0:return 1.
    z=x/2
    if df%2:shape=.5;p=erfc(sqrt(z))
    else:shape=1.;p=exp(-z)
    while shape<df/2:
        p+=exp(shape*log(z)-z-lgamma(shape+1))
        shape+=1
    return min(1.,max(0.,p))

def srm(units,allocation):
    strata=defaultdict(Counter)
    for u in units:strata[u.stratum][u.variant]+=1
    statistic=0.;small=False
    for counts in strata.values():
        n=sum(counts.values())
        for arm,p in zip(ARMS,allocation):
            expected=n*p
            small|=expected<5
            statistic+=(counts[arm]-expected)**2/expected
    df=len(strata)
    return {"experiment_srm_p":chi2_sf(statistic,df) if df else None,"statistic":statistic if df else None,"df":df,"sparse_expected_counts":small,"units":len(units)}

def arm_mean(rows):
    denom=sum(u.denominator for u in rows)
    return sum(u.numerator for u in rows)/denom if denom else None

def percentile(values,p):
    xs=sorted(values);pos=(len(xs)-1)*p;i=int(pos)
    return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(pos-i)

def bootstrap(groups,seed=202601,reps=999):
    """Resample randomized units within realized arm/stratum; not cluster members."""
    strata={a:defaultdict(list) for a in ARMS}
    for arm,rows in groups.items():
        for u in rows:strata[arm][u.stratum].append(u)
    keys=set(strata["control"])|set(strata["treatment"])
    if not keys or any(len(strata[a].get(k,()))<2 for a in ARMS for k in keys):return None,None
    rng=Random(seed);diff=[]
    for _ in range(reps):
        means={}
        for arm in ARMS:
            sample=[u for k in sorted(keys) for u in rng.choices(strata[arm][k],k=len(strata[arm][k]))]
            means[arm]=arm_mean(sample)
        diff.append(means["treatment"]-means["control"])
    return percentile(diff,.025),percentile(diff,.975)

def analyze(universe,experiment,protocol_version,units,as_of_exclusive,seed=202601):
    if not universe or not protocol_version or experiment not in SUPPORTED:raise ValueError("unsupported or unresolved protocol")
    protocol=next(p for p in read("contracts/experiments.json") if p["id"]==experiment)
    units=sorted(units,key=lambda u:u.unit_id)
    if len({u.unit_id for u in units})!=len(units):raise ValueError("duplicate unit")
    members=set()
    for u in units:
        if not u.unit_id or not u.stratum or u.variant not in ARMS or u.unit_type!=protocol["unit"]:raise ValueError("invalid assignment identity")
        if not u.members or any(not p for p in u.members) or len(set(u.members))!=len(u.members) or members.intersection(u.members):raise ValueError("invalid frozen roster")
        if u.unit_type=="player" and u.members!=(u.unit_id,):raise ValueError("player unit mismatch")
        members.update(u.members)
        if not date.fromisoformat(protocol["enrollment_start"])<=u.assigned_day<=date.fromisoformat(protocol["enrollment_end"]):raise ValueError("outside original enrollment")
        # Server fixtures assign at UTC midnight; player day-grain input uses complete-day cutoff.
        cutoff=u.assigned_day+timedelta(days=protocol["followup_days"]+(0 if experiment in {"E07","E10","E12"} else 1))
        if u.mature!=(cutoff<=as_of_exclusive):raise ValueError("maturity inconsistent with conservative cutoff")
        if u.mature:
            if u.numerator is None or u.denominator is None or not isfinite(u.numerator) or not isfinite(u.denominator) or u.denominator!=len(u.members):raise ValueError("missing or invalid mature outcome")
            if protocol["outcome_type"]=="binary" and u.numerator not in (0,1):raise ValueError("nonbinary outcome")
        elif u.numerator is not None or u.denominator is not None:raise ValueError("immature outcome must be null")
    diagnostics=srm(units,protocol["allocation"])
    mature=[u for u in units if u.mature]
    groups={a:[u for u in mature if u.variant==a] for a in ARMS}
    means={a:arm_mean(groups[a]) for a in ARMS}
    effect=means["treatment"]-means["control"] if None not in means.values() else None
    lower,upper=bootstrap(groups,seed) if effect is not None else (None,None)
    contract=next(c for c in read("contracts/physical_marts_phase0c.json") if c["name"]=="mart_experiment_outcomes")
    records=[(universe,experiment,u.unit_id,protocol["primary_metric"],f"{protocol['followup_days']}d",u.variant,u.unit_type,len(u.members),u.mature,u.exposed,u.numerator,u.denominator,u.numerator/u.denominator if u.mature else None) for u in units]
    with duckdb.connect(":memory:") as con:
        ddl=", ".join(ident(x["name"])+" "+x["type"]+("" if x["nullable"] else " NOT NULL") for x in contract["columns"])
        con.execute("CREATE TABLE mart_experiment_outcomes ("+ddl+")")
        if records:con.executemany("INSERT INTO mart_experiment_outcomes VALUES ("+",".join("?" for _ in contract["columns"])+")",records)
        counts=con.execute("SELECT variant,count(*),count(*) FILTER(WHERE mature),count(*) FILTER(WHERE mature AND exposed),sum(eligible_players) FILTER(WHERE mature),sum(numerator) FILTER(WHERE mature),sum(denominator) FILTER(WHERE mature) FROM mart_experiment_outcomes GROUP BY variant").fetchall()
        assert con.execute("SELECT count(*) FROM mart_experiment_outcomes").fetchone()[0]==len(units)
        arms={a:{"assigned_units":0,"mature_units":0,"exposed_mature_units":0,"mature_players":0,"mean":None} for a in ARMS}
        for a,n,k,x,p,num,den in counts:
            value=num/den if den else None
            arms[a]={"assigned_units":n,"mature_units":k,"exposed_mature_units":x,"mature_players":p or 0,"mean":value}
            assert value==means[a] or (value is not None and means[a] is not None and abs(value-means[a])<1e-10)
    target=protocol.get("cluster_plan",{}).get("minimum_servers_per_arm",protocol["iid_n_per_arm"])
    return {"status":"candidate_fixture_only","universe":universe,"experiment":experiment,"protocol_version":protocol_version,"outcome_id":protocol["primary_metric"],"randomized_unit":protocol["unit"],"as_of_exclusive":as_of_exclusive.isoformat(),"arms":arms,"unit_rows":len(records),"censored_units":len(units)-len(mature),"experiment_itt_effect":effect,"experiment_ci_lower":lower,"experiment_ci_upper":upper,"experiment_exposure_rate":sum(u.exposed for u in mature)/len(mature) if mature else None,"srm":diagnostics,"planning_min_units_per_arm":target,"planning_count_met":all(len(groups[a])>=target for a in ARMS),"decision":"inconclusive_candidate_not_approved","limitations":"Midnight server fixture cutoff; conservative player day-grain cutoff, not general elapsed-time materialization. Candidate stratified unit bootstrap; sparse SRM flagged; no guardrail inference, recalibrated power, joint assignment or ship decision. Input coverage and provenance must be independently verified."}
