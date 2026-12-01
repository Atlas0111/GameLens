-- Activation-relative first confirmed churn; censor at snapshot.
SELECT s.universe_id,s.player_id,CAST(p.activated_at AS DATE) AS activated_day,
 s.first_churn_confirmed_date,s.as_of_date,
 date_diff('day',CAST(p.activated_at AS DATE),coalesce(s.first_churn_confirmed_date,s.as_of_date)) AS duration,
 s.first_churn_confirmed_date IS NOT NULL AS failed
FROM mart_player_lifetime s JOIN lifecycle_player_detail p USING(universe_id,player_id)
WHERE s.activated;
