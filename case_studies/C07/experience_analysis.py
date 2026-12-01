"""C07 reliability coverage and descriptive social participation."""
from pathlib import Path
from math import isclose
SQL=Path(__file__).with_name("analysis.sql").read_text()

def ratio(a,b):
    return a/b if b else None

def segment(row):
    u,p,v,d,n,crashes,sampled,samples=row
    if not (0<=crashes<=n and 0<=sampled<=n and samples>=sampled):
        raise ValueError("invalid session counts")
    return {"universe":u,"platform":p,"version":v,"device_tier":d,"sessions":n,
            "recorded_crashes":crashes,"sampled_sessions":sampled,"latency_samples":samples,
            "recorded_crash_free_rate":ratio(n-crashes,n),"latency_session_coverage":ratio(sampled,n)}

def close(a,b):
    assert (a is b) if a is None or b is None else isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)

def validate(c,metrics):
    assert segment(("u","p","v","d",0,0,0,0))["recorded_crash_free_rate"] is None
    segments=[segment(r) for r in c.execute(SQL).fetchall()]
    actual=c.execute("SELECT universe_id,platform_id,version_id,device_tier,sum(valid_sessions),sum(crashed_sessions),sum(latency_samples) FROM mart_experience_daily GROUP BY 1,2,3,4").fetchall()
    expected={(r["universe"],r["platform"],r["version"],r["device_tier"]):(r["sessions"],r["recorded_crashes"],r["latency_samples"]) for r in segments}
    assert {r[:4]:r[4:] for r in actual if r[4] or r[5] or r[6]}==expected
    n=sum(r["sessions"] for r in segments);crashes=sum(r["recorded_crashes"] for r in segments)
    close(ratio(n-crashes,n),metrics["crash_free_session_rate"])
    active={(u,p) for u,p in c.execute("SELECT DISTINCT universe_id,player_id FROM mart_player_daily WHERE active").fetchall()}
    guild={(u,p) for u,p in c.execute("SELECT DISTINCT universe_id,player_id FROM mart_social_daily WHERE active AND guild_member_at_close").fetchall()}
    coop={(u,p) for u,p in c.execute("SELECT DISTINCT universe_id,player_id FROM fact_social_interaction WHERE interaction_type='coop_completed'").fetchall()}
    crash_players={(u,p) for u,p in c.execute("SELECT DISTINCT universe_id,player_id FROM fact_technical_event WHERE event_type='game_crashed'").fetchall()}
    close(ratio(len(guild),len(active)),metrics["guild_participation_rate"])
    close(ratio(len(coop&active),len(active)),metrics["coop_participation_rate"])
    close(ratio(len(active-crash_players),len(active)),metrics["crash_free_player_rate"])
    # Explicit hypothetical unrecorded crash count; not an estimated missingness rate.
    sensitivity={str(k):ratio(max(0,n-crashes-k),n) for k in (0,1,10)}
    return {"case_id":"C07","status":"candidate_private_fixture_only","reliability_segments":segments,
            "active_players":len(active),"guild_active_players":len(guild),"coop_active_players":len(coop&active),
            "crash_free_player_rate":metrics["crash_free_player_rate"],"latency_p95":metrics["latency_p95"],
            "d7_retention":metrics["d7_retention"],"hypothetical_additional_crashes":sensitivity,
            "decision":"hold_pending_E10_E11_and_telemetry_coverage",
            "limitations":"Observed crash flags; latency sample coverage is not crash coverage. Guild membership on an active day and observed coop are associations, not eligibility-adjusted causal effects. Support tickets and interference validation pending."}
