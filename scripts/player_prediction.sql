WITH cohort AS (
 SELECT p.universe_id,p.player_id,CAST(p.registered_at AS DATE) AS registered
 FROM dim_player p JOIN mart_context c USING(universe_id)
 WHERE CAST(p.registered_at AS DATE)+90<c.as_of_exclusive
), observations AS (
 SELECT p.universe_id,p.player_id,p.registered,
 count(*) FILTER(WHERE d.active AND d.date_key<=p.registered+7) AS early_active_days,
 coalesce(sum(d.net_receipts_minor) FILTER(WHERE d.date_key<=p.registered+7),0) AS early_net,
 count(*) FILTER(WHERE d.active AND d.date_key BETWEEN p.registered+8 AND p.registered+37) AS future_active_days,
 coalesce(sum(d.net_receipts_minor) FILTER(WHERE d.date_key BETWEEN p.registered+8 AND p.registered+90),0) AS future_net
 FROM cohort p LEFT JOIN mart_player_daily d ON p.universe_id=d.universe_id AND p.player_id=d.player_id
 AND d.date_key BETWEEN p.registered AND p.registered+90 GROUP BY 1,2,3
)
SELECT o.universe_id,o.player_id,o.registered,o.early_active_days,o.early_net,o.future_active_days,o.future_net,l.cumulative_net
FROM observations o JOIN registration_ltv_detail l USING(universe_id,player_id)
WHERE l.age_day=90 AND l.mature ORDER BY 1,3,2;
