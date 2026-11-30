with player_age as (
select p.universe_id,p.player_id,p.registration_date,p.registration_region_id,a.age_day,
p.registration_date+a.age_day<=date '2024-02-21' as mature,
coalesce(d.active,false) as exact_active
from {{ ref('dim_player') }} p cross join (values (1),(3),(7),(14),(30)) a(age_day)
left join {{ ref('mart_player_daily') }} d on d.universe_id=p.universe_id and d.player_id=p.player_id and d.date_key=p.registration_date+a.age_day
)
select universe_id,registration_date,registration_region_id,age_day,mature,
count(*) filter(where mature) mature_players,
case when mature then count(*) filter(where exact_active) else null end exact_active_players,
null::bigint as rolling_7_30_active_players
from player_age group by 1,2,3,4,5
