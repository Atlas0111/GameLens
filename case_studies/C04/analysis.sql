WITH dates AS (
 SELECT universe_id,liveops_id,starts_at,CAST(starts_at AS DATE) AS a,CAST(ends_at AS DATE) AS b,
        date_diff('day',CAST(starts_at AS DATE),CAST(ends_at AS DATE))::INTEGER AS n
 FROM dim_liveops_event
), mature AS (
 SELECT * FROM dates WHERE n>0 AND a-n>=?::DATE AND b+n<=?::DATE
), windows AS (
 SELECT *, 'pre' AS period,a-n AS lo,a AS hi FROM mature
 UNION ALL SELECT *, 'event',a,b FROM mature
 UNION ALL SELECT *, 'post',b,b+n FROM mature
), cohort AS (
 SELECT w.universe_id,w.liveops_id,w.period,w.n,w.lo,w.hi,p.player_id
 FROM windows w JOIN fact_liveops_participation p USING(universe_id,liveops_id)
 JOIN dim_player d USING(universe_id,player_id)
 WHERE p.eligible_at<=w.starts_at AND CAST(d.registered_at AS DATE)<w.a-w.n
), postings AS (
 SELECT universe_id,player_id,date_key,sum(net_minor) AS net,
        coalesce(sum(net_minor) FILTER(WHERE sku_id='battle_pass'),0) AS pass_net
 FROM payment_postings GROUP BY 1,2,3
), per_player AS (
 SELECT c.universe_id,c.liveops_id,c.period,c.n,c.player_id,
 coalesce(sum(d.net_receipts_minor),0) AS daily_net,
 coalesce(sum(p.net),0) AS posted_net,coalesce(sum(p.pass_net),0) AS pass_net,
 count(*) FILTER(WHERE d.active) AS active_days
 FROM cohort c LEFT JOIN mart_player_daily d ON c.universe_id=d.universe_id AND c.player_id=d.player_id
 AND d.date_key>=c.lo AND d.date_key<c.hi
 LEFT JOIN postings p ON d.universe_id=p.universe_id AND d.player_id=p.player_id AND d.date_key=p.date_key
 GROUP BY 1,2,3,4,5
)
SELECT universe_id,liveops_id,period,n,count(*),sum(daily_net),sum(posted_net),sum(pass_net),sum(active_days)
FROM per_player GROUP BY 1,2,3,4 ORDER BY 1,2,3;
