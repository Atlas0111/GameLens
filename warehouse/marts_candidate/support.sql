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
