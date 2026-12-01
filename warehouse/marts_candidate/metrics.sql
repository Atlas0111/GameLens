-- activity
WITH player_slice AS (
 SELECT player_id,bool_or(active) AS active,sum(settled_orders) AS orders,sum(session_starts) AS sessions,sum(foreground_seconds) AS seconds,sum(CAST(active AS INTEGER)) AS active_days,bool_or(date_key=registration_date) AS new_player,min(registration_date) AS registered
 FROM mart_player_daily,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day GROUP BY player_id
), slice_counts AS (
 SELECT count(*) FILTER(WHERE active) AS active_players,count(*) FILTER(WHERE active AND orders>0) AS active_payers,count(*) FILTER(WHERE new_player) AS new_players,count(*) FILTER(WHERE active AND registered<(SELECT start_day FROM measure_window)) AS returning_players,coalesce(sum(sessions),0) AS sessions,coalesce(sum(seconds),0) AS seconds,coalesce(sum(active_days),0) AS active_days,count(*) AS registered_players FROM player_slice
), daily AS (
 SELECT count(*) FILTER(WHERE active AND date_key=w.end_day) AS dau,count(DISTINCT player_id) FILTER(WHERE active AND date_key>=w.end_day-6) AS wau,count(DISTINCT player_id) FILTER(WHERE active AND date_key>=w.end_day-29) AS mau,coalesce(sum(session_starts) FILTER(WHERE date_key=w.end_day),0) AS end_sessions FROM mart_player_daily,measure_window w WHERE date_key BETWEEN w.end_day-29 AND w.end_day
)
SELECT dau,wau,mau,new_players,returning_players,dau::DOUBLE/nullif(mau,0) AS stickiness,sessions,end_sessions::DOUBLE/nullif(dau,0) AS sessions_per_dau,seconds/60.0 AS playtime_minutes,seconds/60.0/nullif(active_players,0) AS minutes_per_active,active_days::DOUBLE/nullif(registered_players,0) AS active_days_per_player,active_payers::DOUBLE/nullif(active_players,0) AS payer_rate FROM daily CROSS JOIN slice_counts;

-- retention
SELECT
 sum(exact_active_players) FILTER(WHERE age_day=1)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=1),0) AS d1_retention,
 sum(exact_active_players) FILTER(WHERE age_day=3)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=3),0) AS d3_retention,
 sum(exact_active_players) FILTER(WHERE age_day=7)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=7),0) AS d7_retention,
 sum(exact_active_players) FILTER(WHERE age_day=14)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=14),0) AS d14_retention,
 sum(exact_active_players) FILTER(WHERE age_day=30)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=30),0) AS d30_retention,
 sum(rolling_7_30_active_players) FILTER(WHERE age_day=30)::DOUBLE/nullif(sum(mature_players) FILTER(WHERE age_day=30),0) AS rolling_d7_to_d30
 FROM mart_retention_cohort,measure_window w WHERE mature AND registration_date BETWEEN w.start_day AND w.end_day;

-- revenue
SELECT coalesce(sum(gross_bookings_minor),0) AS gross_bookings,coalesce(sum(net_receipts_minor),0) AS net_receipts,coalesce(sum(refunds_minor),0) AS refunds,coalesce(sum(tax_net_minor),0) AS tax_net,coalesce(sum(platform_fees_net_minor),0) AS platform_fees_net FROM mart_revenue_daily,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day;

-- executive
SELECT arpdau_minor AS arpdau FROM mart_executive_kpi,measure_window w WHERE date_key=w.end_day;

-- monetization
WITH orders_slice AS (
 SELECT o.* FROM sku_order_detail o,measure_window w WHERE CAST(settled_at AS DATE) BETWEEN w.start_day AND w.end_day
), payers AS (
 SELECT player_id,sum(gross_minor) AS gross FROM orders_slice GROUP BY 1
), ranked AS (
 SELECT *,row_number() OVER(ORDER BY gross DESC,player_id) AS rn,count(*) OVER() AS n FROM payers
), totals AS (
 SELECT count(*) AS orders,count(DISTINCT player_id) AS paying_players,coalesce(sum(gross_minor),0) AS gross,count(*) FILTER(WHERE mature) AS mature_orders,count(*) FILTER(WHERE mature AND refund_within_30d) AS refunded_orders,coalesce(sum(gross_minor) FILTER(WHERE sku_id=(SELECT sku_id FROM measure_window)),0) AS selected_gross FROM orders_slice
)
SELECT paying_players,gross::DOUBLE/nullif(paying_players,0) AS arppu,orders,orders::DOUBLE/nullif(paying_players,0) AS orders_per_payer,gross::DOUBLE/nullif(orders,0) AS aov,refunded_orders::DOUBLE/nullif(mature_orders,0) AS refund_order_rate,(SELECT sum(gross) FILTER(WHERE rn<=ceil(n*.01)) FROM ranked)::DOUBLE/nullif(gross,0) AS top_1pct_payer_share,selected_gross::DOUBLE/nullif(gross,0) AS sku_revenue_share FROM totals;

-- ftue
WITH flags AS (
 SELECT coalesce(sum(mature_registrations) FILTER(WHERE f.step_id='ALL'),0) AS mature,coalesce(sum(reached_players) FILTER(WHERE f.step_id='ALL'),0) AS starts,coalesce(sum(completed_players) FILTER(WHERE f.step_id='ALL'),0) AS completions,coalesce(sum(skipped_players) FILTER(WHERE f.step_id='ALL'),0) AS skips,coalesce(sum(reached_players) FILTER(WHERE f.step_id=w.step_id),0) AS selected_reached,coalesce(sum(completed_players) FILTER(WHERE f.step_id=w.step_id),0) AS selected_completed
 FROM mart_ftue_funnel f CROSS JOIN measure_window w WHERE f.registration_date BETWEEN w.start_day AND w.end_day
), elapsed AS (
 SELECT median(epoch(first_win_at-registered_at)/60.0) AS time_to_value_p50,count(*) FILTER(WHERE mature_24h AND first_win_at<registered_at+INTERVAL 24 HOUR)::DOUBLE/nullif(count(*) FILTER(WHERE mature_24h),0) AS time_to_value_24h
 FROM ftue_player_detail,measure_window w WHERE registration_date BETWEEN w.start_day AND w.end_day
)
SELECT starts::DOUBLE/nullif(mature,0) AS tutorial_start_rate,completions::DOUBLE/nullif(mature,0) AS tutorial_completion_rate,selected_completed::DOUBLE/nullif(selected_reached,0) AS tutorial_step_conversion,skips::DOUBLE/nullif(starts,0) AS tutorial_skip_rate,elapsed.* FROM flags CROSS JOIN elapsed;

-- level
WITH a AS (
 SELECT coalesce(sum(valid_starts),0) AS level_attempts,sum(wins)::DOUBLE/nullif(sum(terminal_attempts),0) AS level_win_rate,sum(fails)::DOUBLE/nullif(sum(terminal_attempts),0) AS level_fail_rate,sum(abandons)::DOUBLE/nullif(sum(terminal_attempts),0) AS level_abandon_rate FROM mart_level_performance,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day
), b AS (
 SELECT median(duration_seconds) AS level_duration_p50 FROM fact_level_attempt,measure_window w WHERE CAST(started_at AS DATE) BETWEEN w.start_day AND w.end_day AND outcome IS NOT NULL
) SELECT a.*,b.* FROM a CROSS JOIN b;

-- progression
SELECT coalesce(sum(earned_xp),0)::DOUBLE/nullif(count(*) FILTER(WHERE active),0) AS xp_per_active_day,count(*) FILTER(WHERE date_key=w.end_day AND active AND all_available_levels_cleared)::DOUBLE/nullif(count(*) FILTER(WHERE date_key=w.end_day AND active),0) AS content_exhaustion_rate FROM mart_progression_daily,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day;

-- economy
WITH c AS (
 SELECT coalesce(sum(credits),0) AS currency_sources,coalesce(sum(debits),0) AS currency_sinks,coalesce(sum(signed_net),0) AS currency_net_flow,sum(nonadjustment_credits)::DOUBLE/nullif(sum(nonadjustment_debits),0) AS source_sink_ratio,coalesce(sum(closing_balance) FILTER(WHERE date_key=w.end_day),0) AS currency_balance_total,median(closing_balance) FILTER(WHERE date_key=w.end_day) AS currency_balance_p50,quantile_cont(closing_balance,.9) FILTER(WHERE date_key=w.end_day) AS currency_balance_p90 FROM mart_economy_daily,measure_window w WHERE asset_type='currency' AND asset_id=w.currency_id AND date_key BETWEEN w.start_day AND w.end_day
), i AS (
 SELECT coalesce(sum(credits),0) AS item_sources,coalesce(sum(debits),0) AS item_sinks FROM mart_economy_daily,measure_window w WHERE asset_type='item' AND asset_id=w.item_id AND date_key BETWEEN w.start_day AND w.end_day
), r AS (
 SELECT count(DISTINCT request_id) FILTER(WHERE outcome='insufficient_resource')::DOUBLE/nullif(count(DISTINCT request_id),0) AS resource_shortage_rate FROM economy_request_detail,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day
) SELECT c.*,i.*,r.* FROM c CROSS JOIN i CROSS JOIN r;

-- social
WITH flags AS (
 SELECT player_id,bool_or(active) AS active,bool_or(active AND guild_member_at_close) AS guild_on_active_day,bool_or(completed_coop) AS coop,bool_or(accepted_friend_or_coop) AS social FROM mart_social_daily,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day GROUP BY 1
), rates AS (
 SELECT count(*) FILTER(WHERE guild_on_active_day)::DOUBLE/nullif(count(*) FILTER(WHERE active),0) AS guild_participation_rate,count(*) FILTER(WHERE active AND coop)::DOUBLE/nullif(count(*) FILTER(WHERE active),0) AS coop_participation_rate,count(*) FILTER(WHERE active AND social)::DOUBLE/nullif(count(*) FILTER(WHERE active),0) AS friend_engagement_rate FROM flags
), missions AS (
 SELECT count(*) AS coop_completions FROM (SELECT DISTINCT party_id,mission_id FROM fact_social_interaction,measure_window w WHERE interaction_type='coop_completed' AND CAST(occurred_at AS DATE) BETWEEN w.start_day AND w.end_day)
) SELECT rates.*,missions.* FROM rates CROSS JOIN missions;

-- experience
WITH daily AS (
 SELECT (sum(valid_sessions)-sum(crashed_sessions))::DOUBLE/nullif(sum(valid_sessions),0) AS crash_free_session_rate,sum(settled_payments)::DOUBLE/nullif(sum(terminal_payments),0) AS payment_success_rate FROM mart_experience_daily,measure_window w WHERE date_key BETWEEN w.start_day AND w.end_day
), active AS (
 SELECT DISTINCT player_id FROM mart_player_daily,measure_window w WHERE active AND date_key BETWEEN w.start_day AND w.end_day
), crash AS (
 SELECT DISTINCT player_id FROM fact_technical_event,measure_window w WHERE event_type='game_crashed' AND CAST(occurred_at AS DATE) BETWEEN w.start_day AND w.end_day
), player_rate AS (
 SELECT count(*) FILTER(WHERE c.player_id IS NULL)::DOUBLE/nullif(count(*),0) AS crash_free_player_rate FROM active a LEFT JOIN crash c USING(player_id)
), latency AS (
 SELECT quantile_cont(t.latency_ms,.95) AS latency_p95 FROM fact_technical_event t JOIN fact_session s USING(universe_id,session_id) CROSS JOIN measure_window w WHERE t.event_type='performance_sampled' AND CAST(s.started_at AS DATE) BETWEEN w.start_day AND w.end_day
) SELECT daily.*,player_rate.*,latency.* FROM daily CROSS JOIN player_rate CROSS JOIN latency;

-- lifecycle
WITH snap AS (
 SELECT l.* FROM mart_player_lifetime l,measure_window w WHERE registration_date BETWEEN w.start_day AND w.end_day
), rates AS (
 SELECT count(*) FILTER(WHERE activated_d1)::DOUBLE/nullif(count(*) FILTER(WHERE d1_mature),0) AS activation_rate,count(*) FILTER(WHERE activated AND inactive_days BETWEEN 7 AND 29)::DOUBLE/nullif(count(*) FILTER(WHERE activated),0) AS dormancy_rate,count(*) FILTER(WHERE activated AND inactive_days>=30)::DOUBLE/nullif(count(*) FILTER(WHERE activated),0) AS churn_proxy_rate FROM snap
), anchors AS (
 SELECT a.* FROM lifecycle_anchor_detail a,measure_window w WHERE dormant_anchor BETWEEN w.start_day AND w.end_day AND dormant_anchor+14<=as_of_exclusive QUALIFY row_number() OVER(PARTITION BY universe_id,player_id ORDER BY dormant_anchor)=1
), return_rates AS (
 SELECT count(*) FILTER(WHERE next_active>=dormant_anchor AND next_active<dormant_anchor+14)::DOUBLE/nullif(count(*),0) AS reactivation_rate FROM anchors
), survival AS (
 SELECT date_diff('day',CAST(p.activated_at AS DATE),coalesce(s.first_churn_confirmed_date,s.as_of_date)) AS duration,s.first_churn_confirmed_date IS NOT NULL AS failed FROM snap s JOIN lifecycle_player_detail p USING(universe_id,player_id) WHERE s.activated
), times AS (
 SELECT duration,count(*) AS exits,count(*) FILTER(WHERE failed) AS failures FROM survival GROUP BY 1
), risk AS (
 SELECT *,sum(exits) OVER(ORDER BY duration DESC ROWS UNBOUNDED PRECEDING) AS at_risk FROM times
), curve AS (
 SELECT duration,sum(CASE WHEN failures=at_risk THEN 1 ELSE 0 END) OVER(ORDER BY duration ROWS UNBOUNDED PRECEDING) AS zero_survival,sum(CASE WHEN failures<at_risk THEN ln(1-failures::DOUBLE/at_risk) ELSE 0 END) OVER(ORDER BY duration ROWS UNBOUNDED PRECEDING) AS log_survival FROM risk
), median_churn AS (
 SELECT min(duration) FILTER(WHERE zero_survival>0 OR log_survival<=ln(.5)) AS median_time_to_churn FROM curve
) SELECT rates.*,return_rates.*,median_churn.* FROM rates CROSS JOIN return_rates CROSS JOIN median_churn;

-- commerce
WITH rates AS (
 SELECT sum(converted_count) FILTER(WHERE anchor_type='registration')::DOUBLE/nullif(sum(mature_count) FILTER(WHERE anchor_type='registration'),0) AS first_purchase_d14,sum(converted_count) FILTER(WHERE anchor_type='first_settlement')::DOUBLE/nullif(sum(mature_count) FILTER(WHERE anchor_type='first_settlement'),0) AS repeat_purchase_d30,sum(converted_count) FILTER(WHERE anchor_type='checkout_attempt')::DOUBLE/nullif(sum(mature_count) FILTER(WHERE anchor_type='checkout_attempt'),0) AS checkout_success_rate FROM mart_purchase_funnel,measure_window w WHERE anchor_date BETWEEN w.start_day AND w.end_day
), active AS (
 SELECT DISTINCT player_id FROM mart_player_daily,measure_window w WHERE active AND date_key BETWEEN w.start_day AND w.end_day
), visitors AS (
 SELECT DISTINCT player_id FROM fact_player_event,measure_window w WHERE event_name='store_viewed' AND CAST(event_timestamp AS DATE) BETWEEN w.start_day AND w.end_day
), visit_rate AS (
 SELECT count(*) FILTER(WHERE v.player_id IS NOT NULL)::DOUBLE/nullif(count(*),0) AS store_visit_rate FROM active a LEFT JOIN visitors v USING(player_id)
), first_offers AS (
 SELECT o.* FROM commerce_offer_detail o,measure_window w WHERE CAST(exposed_at AS DATE) BETWEEN w.start_day AND w.end_day QUALIFY row_number() OVER(PARTITION BY universe_id,player_id ORDER BY exposed_at,exposure_id)=1
), offer_rate AS (
 SELECT count(*) FILTER(WHERE exposed_at+INTERVAL 24 HOUR<=CAST(as_of_exclusive AS TIMESTAMPTZ) AND first_checkout_at>=exposed_at AND first_checkout_at<exposed_at+INTERVAL 24 HOUR)::DOUBLE/nullif(count(*) FILTER(WHERE exposed_at+INTERVAL 24 HOUR<=CAST(as_of_exclusive AS TIMESTAMPTZ)),0) AS offer_checkout_rate FROM first_offers
) SELECT rates.*,visit_rate.*,offer_rate.* FROM rates CROSS JOIN visit_rate CROSS JOIN offer_rate;

-- acquisition
WITH cohorts AS (
 SELECT a.* FROM mart_acquisition_cohort a,measure_window w WHERE cohort_date BETWEEN w.start_day AND w.end_day
), base AS (
 SELECT coalesce(sum(installs),0) AS installs,coalesce(sum(paid_installs),0) AS paid_installs,coalesce(sum(spend_minor),0) AS marketing_spend,coalesce(sum(spend_minor),0)::DOUBLE/nullif(sum(paid_installs),0) AS cpi,coalesce(sum(spend_minor),0)::DOUBLE/nullif(sum(registrations) FILTER(WHERE ch.paid),0) AS cac FROM cohorts a JOIN dim_channel ch USING(universe_id,channel_id) WHERE age_day=0
), roas AS (
 SELECT sum(paid_install_net_minor) FILTER(WHERE age_day=30)::DOUBLE/nullif(sum(spend_minor) FILTER(WHERE age_day=30 AND paid_install_net_minor IS NOT NULL),0) AS roas_d30,sum(paid_install_net_minor) FILTER(WHERE age_day=90)::DOUBLE/nullif(sum(spend_minor) FILTER(WHERE age_day=90 AND paid_install_net_minor IS NOT NULL),0) AS roas_d90 FROM cohorts a JOIN dim_channel ch USING(universe_id,channel_id) WHERE ch.paid
), ltv AS (
 SELECT sum(cumulative_net) FILTER(WHERE age_day=30 AND mature)::DOUBLE/nullif(count(*) FILTER(WHERE age_day=30 AND mature),0) AS ltv_d30,sum(cumulative_net) FILTER(WHERE age_day=90 AND mature)::DOUBLE/nullif(count(*) FILTER(WHERE age_day=90 AND mature),0) AS ltv_d90 FROM registration_ltv_detail,measure_window w WHERE registration_date BETWEEN w.start_day AND w.end_day
) SELECT base.*,roas.*,ltv.* FROM base CROSS JOIN roas CROSS JOIN ltv;

-- liveops
SELECT count(*) FILTER(WHERE joined_at IS NOT NULL)::DOUBLE/nullif(count(*),0) AS event_participation_rate,count(*) FILTER(WHERE completed_at IS NOT NULL)::DOUBLE/nullif(count(*) FILTER(WHERE joined_at IS NOT NULL),0) AS event_completion_rate,sum(claimed_entitlements)::DOUBLE/nullif(sum(earned_entitlements),0) AS reward_claim_rate,coalesce(sum(active_days),0) AS event_active_days,count(*) FILTER(WHERE joined_at IS NOT NULL AND post7_mature AND post7_active)::DOUBLE/nullif(count(*) FILTER(WHERE joined_at IS NOT NULL AND post7_mature),0) AS post_event_active_rate FROM mart_liveops_event e JOIN dim_liveops_event d USING(universe_id,liveops_id) CROSS JOIN measure_window w WHERE CAST(d.starts_at AS DATE) BETWEEN w.start_day AND w.end_day;

-- season
SELECT count(*) FILTER(WHERE eligible AND pass_purchased)::DOUBLE/nullif(count(*) FILTER(WHERE eligible),0) AS pass_purchase_rate,count(*) FILTER(WHERE participated AND highest_tier>=final_tier)::DOUBLE/nullif(count(*) FILTER(WHERE participated),0) AS pass_completion_rate,coalesce(sum(pass_gross_minor),0) AS pass_gross_bookings FROM mart_season_performance p JOIN dim_season s USING(universe_id,season_id) CROSS JOIN measure_window w WHERE CAST(s.starts_at AS DATE) BETWEEN w.start_day AND w.end_day;

-- feature
WITH anchors AS (SELECT f.* FROM feature_anchor_detail f CROSS JOIN measure_window w WHERE f.feature_id=w.feature_id AND CAST(f.eligible_at AS DATE) BETWEEN w.start_day AND w.end_day),
rates AS (SELECT count(*) AS feature_eligibles,count(*) FILTER(WHERE eligible_at+INTERVAL 7 DAY<=CAST(as_of_exclusive AS TIMESTAMPTZ) AND first_use_at<eligible_at+INTERVAL 7 DAY)::DOUBLE/nullif(count(*) FILTER(WHERE eligible_at+INTERVAL 7 DAY<=CAST(as_of_exclusive AS TIMESTAMPTZ)),0) AS feature_adoption_d7 FROM anchors),
adopters AS (SELECT a.universe_id,a.player_id,count(DISTINCT CAST(u.used_at AS DATE)) AS use_days FROM anchors a LEFT JOIN feature_use_detail u ON a.universe_id=u.universe_id AND a.player_id=u.player_id AND a.feature_id=u.feature_id AND u.used_at>=a.first_use_at AND u.used_at<a.first_use_at+INTERVAL 14 DAY WHERE a.first_use_at+INTERVAL 14 DAY<=CAST(a.as_of_exclusive AS TIMESTAMPTZ) GROUP BY 1,2)
SELECT rates.*, (SELECT count(*) FILTER(WHERE use_days>=2)::DOUBLE/nullif(count(*),0) FROM adopters) AS feature_repeat_rate FROM rates;

-- level_anchors
WITH failed AS (
 SELECT a.* FROM level_attempt_detail a CROSS JOIN measure_window w WHERE outcome='failed' AND CAST(ended_at AS DATE) BETWEEN w.start_day AND w.end_day QUALIFY row_number() OVER(PARTITION BY universe_id,player_id ORDER BY ended_at,attempt_id)=1
), retry AS (
 SELECT count(*) FILTER(WHERE next_attempt_at>=ended_at AND next_attempt_at<ended_at+INTERVAL 24 HOUR)::DOUBLE/nullif(count(*),0) AS retry_rate FROM failed f JOIN mart_context c USING(universe_id) WHERE f.ended_at+INTERVAL 24 HOUR<=CAST(c.as_of_exclusive AS TIMESTAMPTZ)
), first_attempt AS (
 SELECT universe_id,player_id,level_id,version_id,started_at FROM level_attempt_detail WHERE attempt_number=1
), first_win AS (
 SELECT universe_id,player_id,level_id,version_id,min(attempt_number) AS attempts FROM level_attempt_detail WHERE outcome='completed' GROUP BY 1,2,3,4
), wins AS (
 SELECT median(v.attempts) AS attempts_to_first_win FROM first_attempt a JOIN first_win v USING(universe_id,player_id,level_id,version_id) CROSS JOIN measure_window w WHERE CAST(a.started_at AS DATE) BETWEEN w.start_day AND w.end_day
) SELECT retry.*,wins.* FROM retry CROSS JOIN wins;

-- progression_anchor
SELECT count(*) FILTER(WHERE reached_at>=eligible_at AND reached_at<eligible_at+INTERVAL 14 DAY)::DOUBLE/nullif(count(*),0) AS progression_milestone_d14 FROM progression_anchor_detail a CROSS JOIN measure_window w WHERE CAST(a.eligible_at AS DATE) BETWEEN w.start_day AND w.end_day AND a.eligible_at+INTERVAL 14 DAY<=CAST(a.as_of_exclusive AS TIMESTAMPTZ);

-- guild_anchors
WITH joins AS (
 SELECT count(*) FILTER(WHERE first_join_at>=eligible_at AND first_join_at<eligible_at+INTERVAL 14 DAY)::DOUBLE/nullif(count(*),0) AS guild_join_rate FROM social_anchor_detail a CROSS JOIN measure_window w WHERE CAST(a.eligible_at AS DATE) BETWEEN w.start_day AND w.end_day AND a.eligible_at+INTERVAL 14 DAY<=CAST(a.as_of_exclusive AS TIMESTAMPTZ)
), leaves AS (
 SELECT count(*) FILTER(WHERE valid_to>=CAST(w.start_day AS TIMESTAMPTZ) AND valid_to<CAST(w.end_day+1 AS TIMESTAMPTZ))::DOUBLE/nullif(count(*),0) AS guild_leave_rate FROM fact_guild_membership g CROSS JOIN measure_window w WHERE g.valid_from<CAST(w.start_day AS TIMESTAMPTZ) AND (g.valid_to IS NULL OR g.valid_to>=CAST(w.start_day AS TIMESTAMPTZ))
) SELECT joins.*,leaves.* FROM joins CROSS JOIN leaves;

-- payback
WITH population AS (
 SELECT a.universe_id,a.cohort_date,a.channel_id,a.campaign_id,a.region_id,a.spend_minor
 FROM acquisition_cohort_base a JOIN dim_channel ch USING(universe_id,channel_id) CROSS JOIN measure_window w
 WHERE ch.paid AND a.cohort_date BETWEEN w.start_day AND w.end_day
), bounds AS (
 SELECT coalesce(sum(p.spend_minor),0) AS matched_cost,max(p.cohort_date) AS latest_cohort
 FROM population p
), horizon AS (
 SELECT b.matched_cost,date_diff('day',b.latest_cohort,c.as_of_exclusive)-1 AS max_complete_age
 FROM bounds b CROSS JOIN mart_context c
), ages AS (
 SELECT r.age_day,sum(r.net_minor) AS net_minor
 FROM paid_install_receipt_age_detail r JOIN population p USING(universe_id,cohort_date,channel_id,campaign_id,region_id)
 GROUP BY 1
), cumulative AS (
 SELECT age_day,sum(net_minor) OVER(ORDER BY age_day ROWS UNBOUNDED PRECEDING) AS cumulative_net
 FROM ages
)
SELECT min(a.age_day) FILTER(WHERE h.matched_cost>0 AND a.age_day<=h.max_complete_age AND a.cumulative_net>=h.matched_cost) AS payback_day
FROM horizon h LEFT JOIN cumulative a ON a.age_day<=h.max_complete_age;
