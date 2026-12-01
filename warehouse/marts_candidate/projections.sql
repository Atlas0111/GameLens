-- mart_player_daily
WITH spine AS (
 SELECT p.universe_id,p.player_id,d.date_key,CAST(p.registered_at AS DATE) AS registration_date,p.registration_region_id
 FROM dim_player p JOIN dim_date d ON p.universe_id=d.universe_id AND d.date_key>=CAST(p.registered_at AS DATE)
 JOIN mart_context c ON d.universe_id=c.universe_id AND d.date_key<c.as_of_exclusive
), activity AS (
 SELECT universe_id,player_id,CAST(event_timestamp AS DATE) AS date_key,true AS active
 FROM fact_player_event WHERE event_name IN ('level_started','level_completed','level_failed','level_abandoned','xp_earned','player_level_up','equipment_upgraded','mission_completed','coop_completed') GROUP BY 1,2,3
), starts AS (
 SELECT universe_id,player_id,CAST(started_at AS DATE) AS date_key,count(*) AS session_starts FROM fact_session GROUP BY 1,2,3
), heartbeat AS (
 SELECT universe_id,player_id,CAST(json_extract_string(properties,'$.interval_start') AS TIMESTAMPTZ) AS start_at,event_timestamp AS end_at FROM fact_player_event WHERE event_name='heartbeat'
), duration AS (
 SELECT h.universe_id,h.player_id,d.date_key,sum(date_diff('second',greatest(h.start_at,CAST(d.date_key AS TIMESTAMPTZ)),least(h.end_at,CAST(d.date_key+1 AS TIMESTAMPTZ)))) AS foreground_seconds
 FROM heartbeat h JOIN dim_date d ON h.universe_id=d.universe_id AND d.date_key BETWEEN CAST(h.start_at AS DATE) AND CAST(h.end_at AS DATE) AND h.end_at>CAST(d.date_key AS TIMESTAMPTZ)
 GROUP BY 1,2,3
), postings AS (
 SELECT universe_id,player_id,date_key,sum(gross_minor) AS gross_minor,sum(net_minor) AS net_receipts_minor,sum(settled_orders) AS settled_orders FROM payment_postings GROUP BY 1,2,3
)
SELECT s.*,coalesce(a.active,false),coalesce(st.session_starts,0),coalesce(d.foreground_seconds,0),coalesce(p.settled_orders,0),coalesce(p.gross_minor,0),coalesce(p.net_receipts_minor,0)
FROM spine s LEFT JOIN activity a USING(universe_id,player_id,date_key) LEFT JOIN starts st USING(universe_id,player_id,date_key) LEFT JOIN duration d USING(universe_id,player_id,date_key) LEFT JOIN postings p USING(universe_id,player_id,date_key);

-- mart_retention_cohort
WITH a AS (
 SELECT p.universe_id,p.player_id,CAST(p.registered_at AS DATE) AS registration_date,p.registration_region_id,ages.age_day,CAST(p.registered_at AS DATE)+ages.age_day<c.as_of_exclusive AS mature
 FROM dim_player p JOIN mart_context c USING(universe_id) CROSS JOIN (VALUES (1),(3),(7),(14),(30)) ages(age_day)
), rolling AS (
 SELECT universe_id,player_id,bool_or(active) AS retained FROM mart_player_daily WHERE date_key BETWEEN registration_date+7 AND registration_date+30 GROUP BY 1,2
)
SELECT a.universe_id,a.registration_date,a.registration_region_id,a.age_day,a.mature,count(*) FILTER(WHERE a.mature),
 CASE WHEN a.mature THEN count(*) FILTER(WHERE d.active) END,
 CASE WHEN a.mature AND a.age_day=30 THEN count(*) FILTER(WHERE r.retained) END
FROM a LEFT JOIN mart_player_daily d ON a.universe_id=d.universe_id AND a.player_id=d.player_id AND d.date_key=a.registration_date+a.age_day
LEFT JOIN rolling r ON a.universe_id=r.universe_id AND a.player_id=r.player_id GROUP BY 1,2,3,4,5;

-- mart_revenue_daily
SELECT universe_id,date_key,region_id,platform_id,sum(gross_minor),sum(refund_minor),sum(tax_minor),sum(fee_minor),sum(net_minor) FROM payment_postings GROUP BY 1,2,3,4;

-- mart_monetization_sku
SELECT universe_id,CAST(settled_at AS DATE),sku_id,region_id,platform_id,sum(gross_minor),count(*),count(DISTINCT player_id),count(*) FILTER(WHERE mature),count(*) FILTER(WHERE mature AND refund_within_30d) FROM sku_order_detail GROUP BY 1,2,3,4,5;

-- mart_ftue_funnel
WITH mature AS (
 SELECT p.* FROM ftue_player_detail p WHERE d1_mature
), step_flags AS (
 SELECT a.universe_id,a.player_id,a.registration_date,a.registration_region_id,s.step_id,
 coalesce(bool_or(t.started_at<CAST(a.registration_date+2 AS TIMESTAMPTZ)),false) AS reached,
 coalesce(bool_or(t.outcome='completed' AND t.ended_at<CAST(a.registration_date+2 AS TIMESTAMPTZ)),false) AS completed,
 coalesce(bool_or(t.outcome='skipped' AND t.ended_at<CAST(a.registration_date+2 AS TIMESTAMPTZ)),false) AS skipped
 FROM mature a CROSS JOIN tutorial_steps s LEFT JOIN fact_tutorial_step t ON a.universe_id=t.universe_id AND a.player_id=t.player_id AND t.step_id=s.step_id GROUP BY 1,2,3,4,5
), flags AS (
 SELECT * FROM step_flags UNION ALL SELECT universe_id,player_id,registration_date,registration_region_id,'ALL',tutorial_started_d1,tutorial_completed_d1,tutorial_skipped_d1 FROM mature
)
SELECT universe_id,registration_date,step_id,registration_region_id,count(*),count(*) FILTER(WHERE reached),count(*) FILTER(WHERE completed),count(*) FILTER(WHERE skipped) FROM flags GROUP BY 1,2,3,4;

-- mart_level_performance
SELECT a.universe_id,CAST(a.started_at AS DATE),a.level_id,a.version_id,p.registration_region_id,count(*),count(*) FILTER(WHERE a.outcome IS NOT NULL),count(*) FILTER(WHERE a.outcome='completed'),count(*) FILTER(WHERE a.outcome='failed'),count(*) FILTER(WHERE a.outcome='abandoned') FROM fact_level_attempt a JOIN dim_player p USING(universe_id,player_id) GROUP BY 1,2,3,4,5;

-- mart_progression_daily
WITH progression AS (
 SELECT universe_id,player_id,CAST(occurred_at AS DATE) AS date_key,coalesce(sum(greatest(xp_delta,0)) FILTER(WHERE progression_type='xp_earned'),0) AS xp,max(new_level) AS new_level FROM fact_progression GROUP BY 1,2,3
), cleared AS (
 SELECT universe_id,player_id,CAST(ended_at AS DATE) AS date_key,max(CAST(substr(level_id,2) AS INTEGER)) AS highest FROM fact_level_attempt WHERE outcome='completed' GROUP BY 1,2,3
), states AS (
 SELECT d.universe_id,d.player_id,d.date_key,d.active,coalesce(p.xp,0) AS earned_xp,coalesce(max(p.new_level) OVER w,1) AS closing_level,coalesce(max(l.highest) OVER w,0) AS highest
 FROM mart_player_daily d LEFT JOIN progression p USING(universe_id,player_id,date_key) LEFT JOIN cleared l USING(universe_id,player_id,date_key)
 WINDOW w AS (PARTITION BY d.universe_id,d.player_id ORDER BY d.date_key ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
)
SELECT s.universe_id,s.player_id,s.date_key,s.active,s.earned_xp,s.closing_level,s.highest>=v.level_cap
FROM states s JOIN calendar_version v USING(universe_id,date_key);

-- mart_economy_daily
WITH assets AS (
 SELECT p.universe_id,p.player_id,'currency' AS asset_type,c.currency_id AS asset_id,CAST(p.registered_at AS DATE) AS first_date FROM dim_player p JOIN dim_currency c USING(universe_id)
 UNION ALL SELECT universe_id,player_id,'item',item_id,min(CAST(occurred_at AS DATE)) FROM fact_inventory_transaction GROUP BY 1,2,3,4
), daily AS (
 SELECT universe_id,player_id,CAST(occurred_at AS DATE) AS date_key,'currency' AS asset_type,currency_id AS asset_id,sum(greatest(signed_amount,0)) AS credits,sum(greatest(-signed_amount,0)) AS debits,sum(signed_amount) AS signed_net,sum(greatest(signed_amount,0)) AS nonadjustment_credits,sum(greatest(-signed_amount,0)) AS nonadjustment_debits FROM fact_currency_transaction GROUP BY 1,2,3,4,5
 UNION ALL
 SELECT universe_id,player_id,CAST(occurred_at AS DATE),'item',item_id,sum(greatest(signed_quantity,0)),sum(greatest(-signed_quantity,0)),sum(signed_quantity),sum(greatest(signed_quantity,0)),sum(greatest(-signed_quantity,0)) FROM fact_inventory_transaction GROUP BY 1,2,3,4,5
), asset_rows AS (
 SELECT p.universe_id,p.player_id,p.date_key,a.asset_type,a.asset_id,coalesce(d.credits,0) AS credits,coalesce(d.debits,0) AS debits,coalesce(d.signed_net,0) AS signed_net,coalesce(d.nonadjustment_credits,0) AS nonadjustment_credits,coalesce(d.nonadjustment_debits,0) AS nonadjustment_debits
 FROM assets a JOIN mart_player_daily p ON a.universe_id=p.universe_id AND a.player_id=p.player_id AND p.date_key>=a.first_date LEFT JOIN daily d ON p.universe_id=d.universe_id AND p.player_id=d.player_id AND p.date_key=d.date_key AND a.asset_type=d.asset_type AND a.asset_id=d.asset_id
)
SELECT *,sum(signed_net) OVER(PARTITION BY universe_id,player_id,asset_type,asset_id ORDER BY date_key ROWS UNBOUNDED PRECEDING) AS closing_balance FROM asset_rows;

-- mart_social_daily
WITH interaction AS (
 SELECT universe_id,player_id,CAST(occurred_at AS DATE) AS date_key,interaction_type FROM fact_social_interaction WHERE interaction_type IN ('friend_added','coop_completed')
 UNION ALL SELECT universe_id,other_player_id,CAST(occurred_at AS DATE),interaction_type FROM fact_social_interaction WHERE interaction_type='friend_added' AND other_player_id IS NOT NULL
), flags AS (
 SELECT universe_id,player_id,date_key,bool_or(interaction_type='coop_completed') AS completed_coop,true AS accepted FROM interaction GROUP BY 1,2,3
), membership AS (
 SELECT d.universe_id,d.player_id,d.date_key,true AS member
 FROM mart_player_daily d JOIN fact_guild_membership g ON d.universe_id=g.universe_id AND d.player_id=g.player_id AND g.valid_from<CAST(d.date_key+1 AS TIMESTAMPTZ) AND (g.valid_to IS NULL OR g.valid_to>=CAST(d.date_key+1 AS TIMESTAMPTZ)) GROUP BY 1,2,3
)
SELECT d.universe_id,d.player_id,d.date_key,d.active,coalesce(m.member,false),coalesce(f.completed_coop,false),coalesce(f.accepted,false) FROM mart_player_daily d LEFT JOIN flags f USING(universe_id,player_id,date_key) LEFT JOIN membership m USING(universe_id,player_id,date_key);

-- mart_experience_daily
WITH technical AS (
 SELECT universe_id,session_id,bool_or(event_type='network_error') AS network_error,count(*) FILTER(WHERE event_type='performance_sampled' AND latency_ms IS NOT NULL) AS samples FROM fact_technical_event WHERE session_id IS NOT NULL GROUP BY 1,2
), sessions AS (
 SELECT s.universe_id,CAST(s.started_at AS DATE) AS date_key,s.platform_id,s.version_id,s.device_tier,count(*) AS valid_sessions,count(*) FILTER(WHERE s.crashed) AS crashed_sessions,count(*) FILTER(WHERE t.network_error) AS network_error_sessions,coalesce(sum(t.samples),0) AS latency_samples,0 AS terminal_payments,0 AS settled_payments
 FROM fact_session s LEFT JOIN technical t USING(universe_id,session_id) GROUP BY 1,2,3,4,5
), payments AS (
 SELECT p.universe_id,CAST(p.occurred_at AS DATE),e.platform,e.game_version,s.device_tier,0,0,0,0,count(*),count(*) FILTER(WHERE p.event_type='purchase_completed')
 FROM fact_payment_event p JOIN fact_player_event e ON p.universe_id=e.universe_id AND p.payment_event_id=json_extract_string(e.properties,'$.payment_event_id') JOIN fact_session s ON e.universe_id=s.universe_id AND e.session_id=s.session_id
 WHERE p.event_type IN ('purchase_completed','payment_failed') GROUP BY 1,2,3,4,5
), all_rows AS (SELECT * FROM sessions UNION ALL SELECT * FROM payments)
SELECT universe_id,date_key,platform_id,version_id,device_tier,sum(valid_sessions),sum(crashed_sessions),sum(network_error_sessions),sum(latency_samples),sum(terminal_payments),sum(settled_payments) FROM all_rows GROUP BY 1,2,3,4,5;

-- mart_forecast_inputs
WITH a AS (SELECT universe_id,date_key,count(*) FILTER(WHERE active) AS dau FROM mart_player_daily GROUP BY 1,2),
 r AS (SELECT universe_id,date_key,sum(net_receipts_minor) AS net FROM mart_revenue_daily GROUP BY 1,2),
 base AS (SELECT d.universe_id,d.date_key,coalesce(a.dau,0)::DOUBLE AS dau,coalesce(r.net,0)::DOUBLE AS net,s.season_id,EXISTS(SELECT 1 FROM dim_game_version v WHERE v.universe_id=d.universe_id AND CAST(v.released_at AS DATE)=d.date_key) AS version_release FROM dim_date d JOIN mart_context c USING(universe_id) LEFT JOIN a USING(universe_id,date_key) LEFT JOIN r USING(universe_id,date_key) LEFT JOIN dim_season s ON d.universe_id=s.universe_id AND d.date_key>=CAST(s.starts_at AS DATE) AND d.date_key<CAST(s.ends_at AS DATE) WHERE d.date_key<c.as_of_exclusive)
SELECT universe_id,date_key,'dau',dau,season_id,version_release FROM base UNION ALL SELECT universe_id,date_key,'net_receipts_minor',net,season_id,version_release FROM base;

-- mart_executive_kpi
WITH a AS (SELECT universe_id,date_key,count(*) FILTER(WHERE active) AS dau FROM mart_player_daily GROUP BY 1,2),
 r AS (SELECT universe_id,date_key,sum(gross_bookings_minor) AS gross,sum(refunds_minor) AS refunds,sum(net_receipts_minor) AS net FROM mart_revenue_daily GROUP BY 1,2)
SELECT d.universe_id,d.date_key,coalesce(a.dau,0),coalesce(r.gross,0),coalesce(r.refunds,0),coalesce(r.net,0),coalesce(r.net,0)::DOUBLE/nullif(a.dau,0)
FROM dim_date d JOIN mart_context c USING(universe_id) LEFT JOIN a USING(universe_id,date_key) LEFT JOIN r USING(universe_id,date_key) WHERE d.date_key<c.as_of_exclusive;

-- mart_player_lifetime
WITH churn AS (
 SELECT universe_id,player_id,min(churn_anchor) FILTER(WHERE churn_anchor<as_of_exclusive AND (next_active IS NULL OR next_active>churn_anchor)) AS first_churn FROM lifecycle_anchor_detail GROUP BY 1,2
)
SELECT l.universe_id,l.player_id,l.as_of_exclusive-1,l.registration_date,l.activated_at IS NOT NULL,l.d1_mature,coalesce(l.d1_mature AND l.activated_at<CAST(l.end_d1 AS TIMESTAMPTZ),false),CASE WHEN l.activated_at IS NOT NULL THEN date_diff('day',l.last_active,l.as_of_exclusive-1)::INTEGER END,c.first_churn FROM lifecycle_player_detail l LEFT JOIN churn c USING(universe_id,player_id);

-- mart_purchase_funnel
WITH registration AS (
 SELECT universe_id,registration_date AS anchor_date,'registration' AS anchor_type,'first_purchase_d14' AS step_id,registration_region_id,registration_date+14<as_of_exclusive AS mature,coalesce(CAST(first_order_at AS DATE)<=registration_date+14,false) AS converted FROM commerce_player_detail
), repeat_orders AS (
 SELECT universe_id,CAST(first_order_at AS DATE),'first_settlement','repeat_purchase_d30',registration_region_id,first_order_at+INTERVAL 30 DAY<=CAST(as_of_exclusive AS TIMESTAMPTZ),coalesce(second_order_at<first_order_at+INTERVAL 30 DAY,false) FROM commerce_player_detail WHERE first_order_at IS NOT NULL
), offers AS (
 SELECT universe_id,CAST(exposed_at AS DATE),'offer_exposure','offer_checkout_rate',registration_region_id,exposed_at+INTERVAL 24 HOUR<=CAST(as_of_exclusive AS TIMESTAMPTZ),coalesce(first_checkout_at>=exposed_at AND first_checkout_at<exposed_at+INTERVAL 24 HOUR,false)
 FROM commerce_offer_detail QUALIFY row_number() OVER(PARTITION BY universe_id,player_id,CAST(exposed_at AS DATE) ORDER BY exposed_at,exposure_id)=1
), terminals AS (
 SELECT universe_id,CAST(occurred_at AS DATE),'checkout_attempt','checkout_success_rate',registration_region_id,true,settled FROM commerce_attempt_detail
), visits AS (
 SELECT DISTINCT universe_id,player_id,CAST(event_timestamp AS DATE) AS date_key FROM fact_player_event WHERE event_name='store_viewed'
), active AS (
 SELECT d.universe_id,d.date_key,'activity_day','store_visit_rate',d.registration_region_id,true,v.player_id IS NOT NULL FROM mart_player_daily d LEFT JOIN visits v USING(universe_id,player_id,date_key) WHERE d.active
), all_rows AS (SELECT * FROM registration UNION ALL SELECT * FROM repeat_orders UNION ALL SELECT * FROM offers UNION ALL SELECT * FROM terminals UNION ALL SELECT * FROM active)
SELECT universe_id,anchor_date,anchor_type,step_id,registration_region_id,count(*),CASE WHEN count(*) FILTER(WHERE mature)>0 THEN count(*) FILTER(WHERE mature AND converted) END,count(*) FILTER(WHERE mature) FROM all_rows GROUP BY 1,2,3,4,5;

-- mart_acquisition_cohort
WITH a AS (
 SELECT b.*,ages.age_day,b.cohort_date+ages.age_day<c.as_of_exclusive AS mature FROM acquisition_cohort_base b JOIN mart_context c USING(universe_id) CROSS JOIN (VALUES (0),(30),(90)) ages(age_day)
), receipts AS (
 SELECT i.universe_id,i.cohort_date,i.channel_id,i.campaign_id,i.region_id,ages.age_day,sum(p.net_minor) AS cumulative_net,sum(p.net_minor) FILTER(WHERE i.paid) AS paid_net
 FROM acquisition_attribution_detail i CROSS JOIN (VALUES (0),(30),(90)) ages(age_day) JOIN payment_postings p ON i.universe_id=p.universe_id AND i.player_id=p.player_id AND i.is_initial_attribution AND p.date_key BETWEEN i.cohort_date AND i.cohort_date+ages.age_day GROUP BY 1,2,3,4,5,6
)
SELECT a.universe_id,a.cohort_date,a.channel_id,a.campaign_id,a.region_id,a.age_day,a.installs,a.paid_installs,a.registrations,a.spend_minor,CASE WHEN a.mature THEN a.registrations ELSE 0 END,CASE WHEN a.mature THEN coalesce(r.cumulative_net,0) END,CASE WHEN a.mature THEN coalesce(r.paid_net,0) END FROM a LEFT JOIN receipts r USING(universe_id,cohort_date,channel_id,campaign_id,region_id,age_day);

-- mart_liveops_event
WITH flags AS (
 SELECT e.universe_id,e.player_id,e.liveops_id,count(*) FILTER(WHERE p.active AND p.date_key>=CAST(d.starts_at AS DATE) AND p.date_key<CAST(d.ends_at AS DATE)) AS active_days,coalesce(bool_or(p.active AND p.date_key>=CAST(d.ends_at AS DATE) AND p.date_key<CAST(d.ends_at AS DATE)+7),false) AS post_active
 FROM fact_liveops_participation e JOIN dim_liveops_event d USING(universe_id,liveops_id) LEFT JOIN mart_player_daily p ON e.universe_id=p.universe_id AND e.player_id=p.player_id AND p.date_key>=CAST(d.starts_at AS DATE) AND p.date_key<CAST(d.ends_at AS DATE)+7 GROUP BY 1,2,3
)
SELECT e.universe_id,e.player_id,e.liveops_id,e.eligible_at,e.joined_at,e.completed_at,e.eligible_reward_count,e.claimed_reward_count,f.active_days,CAST(d.ends_at AS DATE)+7<=c.as_of_exclusive,CASE WHEN CAST(d.ends_at AS DATE)+7<=c.as_of_exclusive THEN f.post_active END
FROM fact_liveops_participation e JOIN dim_liveops_event d USING(universe_id,liveops_id) JOIN mart_context c USING(universe_id) JOIN flags f USING(universe_id,player_id,liveops_id);

-- mart_season_performance
SELECT universe_id,player_id,season_id,true,first_progress_at IS NOT NULL,first_order_at IS NOT NULL,highest_tier,tier_count,gross_minor FROM season_entitlement_detail;

-- mart_feature_adoption
SELECT f.universe_id,CAST(f.eligible_at AS DATE),f.feature_id,ages.age_day,f.registration_region_id,count(*),count(*) FILTER(WHERE f.eligible_at+ages.age_day*INTERVAL 1 DAY<=CAST(f.as_of_exclusive AS TIMESTAMPTZ)),CASE WHEN count(*) FILTER(WHERE f.eligible_at+ages.age_day*INTERVAL 1 DAY<=CAST(f.as_of_exclusive AS TIMESTAMPTZ))>0 THEN count(*) FILTER(WHERE f.eligible_at+ages.age_day*INTERVAL 1 DAY<=CAST(f.as_of_exclusive AS TIMESTAMPTZ) AND f.first_use_at<f.eligible_at+ages.age_day*INTERVAL 1 DAY) END FROM feature_anchor_detail f CROSS JOIN (VALUES (7),(14)) ages(age_day) GROUP BY 1,2,3,4,5;
