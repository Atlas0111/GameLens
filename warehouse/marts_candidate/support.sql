-- payment_postings
SELECT universe_id,player_id,CAST(settled_at AS DATE) AS date_key,region_id,platform_id,sku_id,order_id,gross_minor,0::BIGINT AS refund_minor,tax_minor,fee_minor,gross_minor-tax_minor-fee_minor AS net_minor,1::BIGINT AS settled_orders FROM fact_purchase
UNION ALL SELECT p.universe_id,p.player_id,CAST(e.occurred_at AS DATE),p.region_id,p.platform_id,p.sku_id,p.order_id,0,e.refund_minor,-e.tax_reversal_minor,-e.fee_reversal_minor,-e.refund_minor+e.tax_reversal_minor+e.fee_reversal_minor,0 FROM fact_payment_event e JOIN fact_purchase p USING(universe_id,order_id) WHERE e.event_type='purchase_refunded'
UNION ALL SELECT p.universe_id,p.player_id,CAST(e.occurred_at AS DATE),p.region_id,p.platform_id,p.sku_id,p.order_id,0,0,0,e.fee_adjustment_minor,-e.fee_adjustment_minor,0 FROM fact_payment_event e JOIN fact_purchase p USING(universe_id,order_id) WHERE e.event_type='fee_posted';

-- sku_order_detail
WITH refunds AS (SELECT universe_id,order_id,min(occurred_at) AS first_refund_at FROM fact_payment_event WHERE event_type='purchase_refunded' AND refund_minor>0 GROUP BY 1,2)
SELECT p.*,r.first_refund_at,p.settled_at+INTERVAL 30 DAY<=CAST(c.as_of_exclusive AS TIMESTAMPTZ) AS mature,coalesce(r.first_refund_at>=p.settled_at AND r.first_refund_at<p.settled_at+INTERVAL 30 DAY,false) AS refund_within_30d FROM fact_purchase p JOIN mart_context c USING(universe_id) LEFT JOIN refunds r USING(universe_id,order_id);

-- ftue_player_detail
WITH a AS (
 SELECT p.universe_id,p.player_id,p.registered_at,CAST(p.registered_at AS DATE) AS registration_date,p.registration_region_id,CAST(p.registered_at AS DATE)+1<c.as_of_exclusive AS d1_mature,CAST(p.registered_at AS DATE)+2 AS end_d1,p.registered_at+INTERVAL 24 HOUR<=CAST(c.as_of_exclusive AS TIMESTAMPTZ) AS mature_24h
 FROM dim_player p JOIN mart_context c USING(universe_id)
), starts AS (
 SELECT universe_id,player_id,min(event_timestamp) AS tutorial_start_at FROM fact_player_event WHERE event_name='tutorial_started' GROUP BY 1,2
), step_summary AS (
 SELECT a.universe_id,a.player_id,count(DISTINCT t.step_id) FILTER(WHERE t.outcome='completed' AND t.ended_at<CAST(a.end_d1 AS TIMESTAMPTZ)) AS completed_steps,coalesce(bool_or(t.outcome='skipped' AND t.ended_at<CAST(a.end_d1 AS TIMESTAMPTZ)),false) AS skipped
 FROM a LEFT JOIN fact_tutorial_step t USING(universe_id,player_id) GROUP BY 1,2
), wins AS (
 SELECT universe_id,player_id,min(ended_at) AS first_win_at FROM fact_level_attempt WHERE outcome='completed' GROUP BY 1,2
)
SELECT a.*,s.tutorial_start_at,w.first_win_at,coalesce(s.tutorial_start_at<CAST(a.end_d1 AS TIMESTAMPTZ),false) AS tutorial_started_d1,(t.completed_steps=(SELECT count(*) FROM tutorial_steps)) AS tutorial_completed_d1,t.skipped AS tutorial_skipped_d1 FROM a LEFT JOIN starts s USING(universe_id,player_id) JOIN step_summary t USING(universe_id,player_id) LEFT JOIN wins w USING(universe_id,player_id);

-- economy_request_detail
SELECT universe_id,json_extract_string(properties,'$.request_id') AS request_id,player_id,CAST(event_timestamp AS DATE) AS date_key,json_extract_string(properties,'$.item_id') AS item_id,json_extract_string(properties,'$.outcome') AS outcome FROM fact_player_event WHERE event_name='upgrade_requested';

-- calendar_version
SELECT d.universe_id,d.date_key,max(CAST(substr(l.level_id,2) AS INTEGER)) AS level_cap FROM dim_date d JOIN dim_game_version v ON d.universe_id=v.universe_id AND d.date_key>=CAST(v.released_at AS DATE) AND (v.retired_at IS NULL OR d.date_key<CAST(v.retired_at AS DATE)) JOIN dim_level l ON v.universe_id=l.universe_id AND v.version_id=l.version_id GROUP BY 1,2;

-- lifecycle_player_detail
WITH completed AS (
 SELECT universe_id,player_id,CASE WHEN count(DISTINCT step_id)=(SELECT count(*) FROM tutorial_steps) THEN max(first_done) END AS tutorial_done_at
 FROM (SELECT universe_id,player_id,step_id,min(ended_at) AS first_done FROM fact_tutorial_step WHERE outcome='completed' GROUP BY 1,2,3) t GROUP BY 1,2
), active AS (
 SELECT universe_id,player_id,max(CAST(event_timestamp AS DATE)) AS last_active FROM fact_player_event WHERE event_name IN ('level_started','level_completed','level_failed','level_abandoned','xp_earned','player_level_up','equipment_upgraded','mission_completed','coop_completed') GROUP BY 1,2
)
SELECT f.*,CASE WHEN t.tutorial_done_at IS NOT NULL AND f.first_win_at IS NOT NULL THEN greatest(t.tutorial_done_at,f.first_win_at) END AS activated_at,a.last_active,c.as_of_exclusive
FROM ftue_player_detail f LEFT JOIN completed t USING(universe_id,player_id) LEFT JOIN active a USING(universe_id,player_id) JOIN mart_context c USING(universe_id);

-- lifecycle_anchor_detail
WITH days AS (
 SELECT DISTINCT universe_id,player_id,CAST(event_timestamp AS DATE) AS active_day FROM fact_player_event WHERE event_name IN ('level_started','level_completed','level_failed','level_abandoned','xp_earned','player_level_up','equipment_upgraded','mission_completed','coop_completed')
), eligible AS (
 SELECT d.universe_id,d.player_id,d.active_day,l.as_of_exclusive,lead(d.active_day) OVER(PARTITION BY d.universe_id,d.player_id ORDER BY d.active_day) AS next_active
 FROM days d JOIN lifecycle_player_detail l USING(universe_id,player_id) WHERE l.activated_at IS NOT NULL AND d.active_day>=CAST(l.activated_at AS DATE)
)
SELECT universe_id,player_id,active_day,active_day+7 AS dormant_anchor,active_day+30 AS churn_anchor,next_active,as_of_exclusive
FROM eligible WHERE date_diff('day',active_day,coalesce(next_active,as_of_exclusive))>7;

-- commerce_player_detail
WITH ranked AS (
 SELECT universe_id,player_id,settled_at,row_number() OVER(PARTITION BY universe_id,player_id ORDER BY settled_at,order_id) AS rn FROM fact_purchase
), orders AS (
 SELECT universe_id,player_id,min(settled_at) FILTER(WHERE rn=1) AS first_order_at,min(settled_at) FILTER(WHERE rn=2) AS second_order_at FROM ranked GROUP BY 1,2
)
SELECT p.universe_id,p.player_id,p.registered_at,CAST(p.registered_at AS DATE) AS registration_date,p.registration_region_id,o.first_order_at,o.second_order_at,c.as_of_exclusive
FROM dim_player p JOIN mart_context c USING(universe_id) LEFT JOIN orders o USING(universe_id,player_id);

-- commerce_offer_detail
WITH checkout AS (
 SELECT universe_id,player_id,offer_exposure_id,min(occurred_at) AS first_checkout_at FROM fact_payment_event WHERE event_type='checkout_started' AND offer_exposure_id IS NOT NULL GROUP BY 1,2,3
)
SELECT e.universe_id,e.player_id,e.exposure_id,e.occurred_at AS exposed_at,p.registration_region_id,x.first_checkout_at,c.as_of_exclusive
FROM fact_offer_exposure e JOIN dim_player p USING(universe_id,player_id) JOIN mart_context c USING(universe_id) LEFT JOIN checkout x ON e.universe_id=x.universe_id AND e.player_id=x.player_id AND e.exposure_id=x.offer_exposure_id;

-- commerce_attempt_detail
SELECT e.universe_id,e.player_id,e.payment_attempt_id,e.occurred_at,p.registration_region_id,e.event_type='purchase_completed' AS settled FROM fact_payment_event e JOIN dim_player p USING(universe_id,player_id) WHERE e.event_type IN ('payment_failed','purchase_completed');

-- acquisition_attribution_detail
SELECT i.*,CAST(i.installed_at AS DATE) AS cohort_date,c.paid,CASE WHEN i.is_initial_attribution THEN CAST(p.registered_at AS DATE) END AS registration_date
FROM fact_install i JOIN dim_channel c USING(universe_id,channel_id) LEFT JOIN dim_player p USING(universe_id,player_id);

-- acquisition_cohort_base
WITH installs AS (
 SELECT universe_id,cohort_date,channel_id,campaign_id,region_id,count(*) AS installs,count(*) FILTER(WHERE paid) AS paid_installs,count(*) FILTER(WHERE is_initial_attribution) AS registrations FROM acquisition_attribution_detail GROUP BY 1,2,3,4,5
), spend AS (
 SELECT universe_id,date_key AS cohort_date,channel_id,campaign_id,region_id,sum(spend_minor) AS spend_minor FROM fact_marketing_spend GROUP BY 1,2,3,4,5
)
SELECT universe_id,cohort_date,channel_id,campaign_id,region_id,coalesce(i.installs,0) AS installs,coalesce(i.paid_installs,0) AS paid_installs,coalesce(i.registrations,0) AS registrations,coalesce(s.spend_minor,0) AS spend_minor FROM installs i FULL OUTER JOIN spend s USING(universe_id,cohort_date,channel_id,campaign_id,region_id);

-- registration_ltv_detail
WITH ages AS (
 SELECT p.universe_id,p.player_id,CAST(p.registered_at AS DATE) AS registration_date,a.age_day,CAST(p.registered_at AS DATE)+a.age_day<c.as_of_exclusive AS mature
 FROM dim_player p JOIN mart_context c USING(universe_id) CROSS JOIN (VALUES (30),(90)) a(age_day)
)
SELECT a.universe_id,a.player_id,a.registration_date,a.age_day,a.mature,CASE WHEN a.mature THEN coalesce(sum(p.net_minor),0) END AS cumulative_net
FROM ages a LEFT JOIN payment_postings p ON a.universe_id=p.universe_id AND a.player_id=p.player_id AND p.date_key BETWEEN a.registration_date AND a.registration_date+a.age_day GROUP BY 1,2,3,4,5;

-- event_entitlement_detail
SELECT e.universe_id,e.player_id,e.liveops_id,json_extract_string(r.properties,'$.entitlement_id') AS entitlement_id,min(r.event_timestamp) FILTER(WHERE r.event_name='reward_entitled') AS earned_at,min(r.event_timestamp) FILTER(WHERE r.event_name='reward_claimed') AS claimed_at,e.eligible_at,d.ends_at
FROM fact_liveops_participation e JOIN dim_liveops_event d USING(universe_id,liveops_id) JOIN fact_player_event r ON e.universe_id=r.universe_id AND e.player_id=r.player_id AND json_extract_string(r.properties,'$.reference_type')='liveops' AND json_extract_string(r.properties,'$.reference_id')=e.liveops_id AND r.event_name IN ('reward_entitled','reward_claimed') GROUP BY 1,2,3,4,7,8;

-- season_entitlement_detail
WITH launch AS (
 SELECT universe_id,season_id,min(valid_from) AS available_at FROM dim_sku WHERE sku_type='pass' AND season_id IS NOT NULL GROUP BY 1,2
), level10 AS (
 SELECT universe_id,player_id,min(occurred_at) AS level10_at FROM fact_progression WHERE progression_type='player_level_up' AND new_level>=10 GROUP BY 1,2
), eligible AS (
 SELECT l.universe_id,l.player_id,s.season_id,greatest(l.level10_at,a.available_at,s.starts_at) AS eligible_at,s.ends_at,s.tier_count
 FROM level10 l JOIN dim_season s ON l.universe_id=s.universe_id AND l.level10_at<s.ends_at JOIN launch a ON a.universe_id=l.universe_id AND a.season_id=s.season_id
), progression AS (
 SELECT universe_id,player_id,season_id,min(occurred_at) AS first_progress_at,max(tier_after) AS highest_tier FROM fact_battle_pass_progress GROUP BY 1,2,3
), pass_orders AS (
 SELECT p.universe_id,p.player_id,s.season_id,min(p.settled_at) AS first_order_at,sum(p.gross_minor) AS gross_minor,count(*) AS orders FROM fact_purchase p JOIN dim_sku s ON p.universe_id=s.universe_id AND p.sku_id=s.sku_id AND p.region_id=s.region_id AND p.platform_id=s.platform_id AND p.settled_at>=s.valid_from AND p.settled_at<s.valid_to WHERE s.sku_type='pass' GROUP BY 1,2,3
)
SELECT e.*,p.first_progress_at,coalesce(p.highest_tier,0) AS highest_tier,o.first_order_at,coalesce(o.gross_minor,0) AS gross_minor,coalesce(o.orders,0) AS orders FROM eligible e LEFT JOIN progression p USING(universe_id,player_id,season_id) LEFT JOIN pass_orders o USING(universe_id,player_id,season_id) WHERE e.eligible_at<e.ends_at;

-- feature_use_detail
SELECT universe_id,player_id,event_timestamp AS used_at,CASE event_name WHEN 'store_viewed' THEN 'store' WHEN 'guild_joined' THEN 'guild' WHEN 'coop_completed' THEN 'coop' WHEN 'pass_progressed' THEN 'season' END AS feature_id FROM fact_player_event WHERE event_name IN ('store_viewed','guild_joined','coop_completed','pass_progressed');

-- feature_anchor_detail
WITH unlocked AS (
 SELECT universe_id,player_id,json_extract_string(properties,'$.feature_id') AS feature_id,min(event_timestamp) AS unlocked_at FROM fact_player_event WHERE event_name='feature_unlocked' GROUP BY 1,2,3
), launch AS (
 SELECT universe_id,min(valid_from) AS available_at FROM dim_sku WHERE sku_type='pass' GROUP BY 1
), eligible AS (
 SELECT u.universe_id,u.player_id,u.feature_id,CASE WHEN u.feature_id='season' THEN greatest(u.unlocked_at,l.available_at) ELSE u.unlocked_at END AS eligible_at,p.registration_region_id,c.as_of_exclusive FROM unlocked u JOIN dim_player p USING(universe_id,player_id) JOIN mart_context c USING(universe_id) LEFT JOIN launch l USING(universe_id) WHERE u.feature_id<>'season' OR l.available_at IS NOT NULL
), adoption AS (
 SELECT e.universe_id,e.player_id,e.feature_id,min(a.used_at) AS first_use_at FROM eligible e LEFT JOIN feature_use_detail a ON e.universe_id=a.universe_id AND e.player_id=a.player_id AND e.feature_id=a.feature_id AND a.used_at>=e.eligible_at GROUP BY 1,2,3
)
SELECT e.*,a.first_use_at FROM eligible e JOIN adoption a USING(universe_id,player_id,feature_id) WHERE e.eligible_at<CAST(e.as_of_exclusive AS TIMESTAMPTZ);

-- level_attempt_detail
SELECT a.*,row_number() OVER(PARTITION BY universe_id,player_id,level_id,version_id ORDER BY started_at,attempt_id) AS attempt_number,lead(started_at) OVER(PARTITION BY universe_id,player_id,level_id,version_id ORDER BY started_at,attempt_id) AS next_attempt_at FROM fact_level_attempt a;

-- progression_anchor_detail
WITH level10 AS (SELECT universe_id,player_id,min(occurred_at) AS reached_at FROM fact_progression WHERE progression_type='player_level_up' AND new_level>=10 GROUP BY 1,2)
SELECT p.universe_id,p.player_id,p.registered_at AS eligible_at,l.reached_at,c.as_of_exclusive FROM dim_player p JOIN mart_context c USING(universe_id) LEFT JOIN level10 l USING(universe_id,player_id);

-- social_anchor_detail
WITH first_join AS (SELECT universe_id,player_id,min(valid_from) AS first_join_at FROM fact_guild_membership GROUP BY 1,2)
SELECT f.universe_id,f.player_id,f.eligible_at,f.as_of_exclusive,j.first_join_at FROM feature_anchor_detail f LEFT JOIN first_join j USING(universe_id,player_id) WHERE f.feature_id='guild';

-- paid_install_receipt_age_detail
SELECT i.universe_id,i.cohort_date,i.channel_id,i.campaign_id,i.region_id,date_diff('day',i.cohort_date,p.date_key)::INTEGER AS age_day,sum(p.net_minor) AS net_minor
FROM acquisition_attribution_detail i JOIN payment_postings p ON i.universe_id=p.universe_id AND i.player_id=p.player_id AND p.date_key>=i.cohort_date
WHERE i.paid AND i.is_initial_attribution GROUP BY 1,2,3,4,5,6;
