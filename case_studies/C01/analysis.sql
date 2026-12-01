WITH active AS (
 SELECT universe_id,player_id,date_key FROM mart_player_daily
 WHERE active AND date_key>=?::DATE AND date_key<?::DATE
), orders AS (
 SELECT p.player_id,p.order_id,p.gross_minor,CAST(p.settled_at AS DATE) AS day,
        a.player_id IS NOT NULL AS same_day_active
 FROM fact_purchase p LEFT JOIN active a
 ON p.universe_id=a.universe_id AND p.player_id=a.player_id AND CAST(p.settled_at AS DATE)=a.date_key
 WHERE CAST(p.settled_at AS DATE)>=?::DATE AND CAST(p.settled_at AS DATE)<?::DATE
)
SELECT (SELECT count(*) FROM active),
 count(DISTINCT (player_id,day)) FILTER(WHERE same_day_active),
 count(*) FILTER(WHERE same_day_active),
 coalesce(sum(gross_minor) FILTER(WHERE same_day_active),0),
 count(*) FILTER(WHERE NOT same_day_active),
 coalesce(sum(gross_minor) FILTER(WHERE NOT same_day_active),0),
 count(*),coalesce(sum(gross_minor),0)
FROM orders;
