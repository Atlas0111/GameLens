"""Independent monthly reconciliation against integrated simulator diagnostics."""
import json
from pathlib import Path
import duckdb
from core_warehouse import build_core

def validate(dataset,output,reference):
    report=build_core(dataset,output)
    assert report["materialized_tables"]==40 and report["accepted_events"]==reference["events"]
    assert report["source_logical_sha256"]==reference["logical_sha256"]
    assert report["rows"]["dim_player"]==reference["players"]
    assert report["net_receipts_minor"]==reference["net_receipts_minor"]
    assert report["foreground_seconds"]==sum(x.get("foreground_seconds",0) for x in reference["months"].values())
    with duckdb.connect(str(output),read_only=True) as c:
        c.execute("SET TimeZone='UTC'");c.execute("SET threads=1");c.execute("SET memory_limit='512MB'")
        queries={
            "registrations":"SELECT strftime(registered_at,'%Y-%m'),count(*) FROM dim_player GROUP BY 1",
            "sessions":"SELECT strftime(started_at,'%Y-%m'),count(*) FROM fact_session GROUP BY 1",
            "foreground_seconds":"SELECT strftime(started_at,'%Y-%m'),sum(active_seconds) FROM fact_session GROUP BY 1",
            "distinct_active_players":"SELECT strftime(event_timestamp,'%Y-%m'),count(DISTINCT player_id) FROM fact_player_event WHERE event_name='level_started' GROUP BY 1",
            "crashes":"SELECT strftime(occurred_at,'%Y-%m'),count(*) FROM fact_technical_event WHERE event_type='game_crashed' GROUP BY 1",
            "gold_sources":"SELECT strftime(occurred_at,'%Y-%m'),sum(signed_amount) FROM fact_currency_transaction WHERE currency_id='gold' AND signed_amount>0 GROUP BY 1",
            "gold_sinks":"SELECT strftime(occurred_at,'%Y-%m'),-sum(signed_amount) FROM fact_currency_transaction WHERE currency_id='gold' AND signed_amount<0 GROUP BY 1",
            "gross_minor":"SELECT strftime(settled_at,'%Y-%m'),sum(gross_minor) FROM fact_purchase GROUP BY 1",
            "net_receipts_minor":"""WITH postings AS (SELECT settled_at AS ts,gross_minor-tax_minor-fee_minor AS amount FROM fact_purchase UNION ALL SELECT occurred_at,-refund_minor+tax_reversal_minor+fee_reversal_minor FROM fact_payment_event WHERE event_type='purchase_refunded') SELECT strftime(ts,'%Y-%m'),sum(amount) FROM postings GROUP BY 1""",
            "marketing_spend_minor":"SELECT strftime(date_key,'%Y-%m'),sum(spend_minor) FROM fact_marketing_spend GROUP BY 1",
        }
        n=0
        for metric,sql in queries.items():
            observed=dict(c.execute(sql).fetchall())
            for month in set(observed)|set(reference["months"]):
                expected=reference["months"].get(month,{}).get(metric,0)
                assert observed.get(month,0)==expected,(metric,month,observed.get(month,0),expected)
                n+=1
        assert dict(c.execute("SELECT event_name,count(*) FROM fact_player_event GROUP BY 1").fetchall())==reference["event_counts"]
        # Typed table grain must not omit observed fact rows.
        counts=report["rows"];events=reference["event_counts"]
        mapping={"fact_level_attempt":["level_started"],"fact_tutorial_step":["tutorial_step_started"],"fact_progression":["xp_earned","player_level_up","equipment_upgraded"],"fact_currency_transaction":["currency_earned","currency_spent"],"fact_inventory_transaction":["item_acquired","item_consumed"],"fact_purchase":["purchase_completed"],"fact_payment_event":["checkout_started","purchase_completed","purchase_refunded","payment_failed"],"fact_install":["install_attributed"],"fact_offer_exposure":["offer_viewed"],"fact_battle_pass_progress":["pass_progressed"],"fact_social_interaction":["friend_added","guild_joined","party_created","coop_completed"],"fact_guild_membership":["guild_joined"],"fact_technical_event":["game_crashed","network_error","payment_failed","performance_sampled"],"dim_guild":["guild_created"]}
        for table,names in mapping.items():
            assert counts[table]==sum(events.get(name,0) for name in names),(table,counts[table])
        report["fact_source_count_checks"]=len(mapping);report["monthly_reconciliation_checks"]=n
    try:build_core(dataset,output)
    except FileExistsError:pass
    else:raise AssertionError("warehouse overwrite permitted")
    report["overwrite_rejected"]=True
    return report
