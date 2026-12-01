SELECT a.universe_id,a.channel_id,ch.paid,a.age_day,
 count(*),sum(a.installs),sum(a.paid_installs),sum(a.registrations),sum(a.spend_minor),
 sum(a.cumulative_net_minor),sum(a.paid_install_net_minor)
FROM mart_acquisition_cohort a JOIN dim_channel ch USING(universe_id,channel_id)
WHERE a.cohort_date+a.age_day<?::DATE
GROUP BY 1,2,3,4 ORDER BY 1,2,4;
