WITH eligible AS (
 SELECT universe_id,player_id FROM dim_player
 WHERE CAST(registered_at AS DATE)<=?::DATE-27
), history AS (
 SELECT d.universe_id,d.player_id,max(d.date_key) FILTER(WHERE settled_orders>0) AS last_order,
 coalesce(sum(settled_orders) FILTER(WHERE date_key>=?::DATE-27),0) AS orders,
 coalesce(sum(net_receipts_minor) FILTER(WHERE date_key>=?::DATE-27),0) AS net
 FROM mart_player_daily d JOIN eligible e USING(universe_id,player_id)
 WHERE d.date_key<=?::DATE GROUP BY 1,2
)
SELECT e.universe_id,e.player_id,h.last_order,coalesce(h.orders,0),coalesce(h.net,0)
FROM eligible e LEFT JOIN history h USING(universe_id,player_id) ORDER BY 1,2;
