SELECT day, COUNT(DISTINCT CASE WHEN active=1 THEN player_id END) AS dau, SUM(sessions) AS sessions, SUM(seconds)/60.0 AS playtime_minutes FROM activity GROUP BY day
