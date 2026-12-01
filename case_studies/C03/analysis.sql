SELECT p.universe_id,p.player_id,p.registered_at,p.end_d1,
       t.step_id,t.started_at,t.ended_at,t.outcome,t.step_attempt_id
FROM ftue_player_detail p LEFT JOIN fact_tutorial_step t
ON p.universe_id=t.universe_id AND p.player_id=t.player_id
AND t.started_at<CAST(p.end_d1 AS TIMESTAMPTZ)
WHERE p.d1_mature
ORDER BY p.universe_id,p.player_id,t.started_at,t.step_attempt_id;
