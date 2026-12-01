WITH technical AS (
 SELECT universe_id,session_id,count(*) FILTER(WHERE event_type='performance_sampled' AND latency_ms IS NOT NULL) AS samples
 FROM fact_technical_event WHERE session_id IS NOT NULL GROUP BY 1,2
)
SELECT s.universe_id,s.platform_id,s.version_id,s.device_tier,count(*) AS sessions,
 count(*) FILTER(WHERE s.crashed) AS crashes,
 count(*) FILTER(WHERE t.samples>0) AS sampled_sessions,coalesce(sum(t.samples),0) AS samples
FROM fact_session s LEFT JOIN technical t USING(universe_id,session_id)
GROUP BY 1,2,3,4 ORDER BY 1,2,3,4;
