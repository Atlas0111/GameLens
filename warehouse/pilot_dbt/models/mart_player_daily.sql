with spine as (
select p.universe_id,p.player_id,p.registration_date,p.registration_region_id,cast(d.day as date) as date_key
from {{ ref('dim_player') }} p
cross join lateral generate_series(p.registration_date,date '2024-02-21',interval 1 day) d(day)
), activity as (
select universe_id,player_id,cast(event_timestamp as date) date_key,true as active
from {{ ref('stg_events') }} where event_name in ('level_started','level_completed','level_failed','level_abandoned','xp_earned','player_level_up','equipment_upgraded','mission_completed','coop_completed')
group by 1,2,3
), starts as (
select universe_id,player_id,cast(started_at as date) date_key,count(*) as session_starts
from {{ ref('fact_session') }} group by 1,2,3
), heartbeat as (
select universe_id,player_id,cast(properties->>'interval_start' as timestamptz) as start_at,event_timestamp as end_at
from {{ ref('stg_events') }} where event_name='heartbeat'
), duration as (
select s.universe_id,s.player_id,s.date_key,
sum(date_diff('second',greatest(h.start_at,cast(s.date_key as timestamptz)),least(h.end_at,cast(s.date_key+1 as timestamptz)))) as foreground_seconds
from spine s join heartbeat h on s.universe_id=h.universe_id and s.player_id=h.player_id
and h.start_at<cast(s.date_key+1 as timestamptz) and h.end_at>cast(s.date_key as timestamptz)
group by 1,2,3
), orders as (
select universe_id,player_id,cast(settled_at as date) date_key,count(*) as settled_orders
from {{ ref('fact_purchase') }} group by 1,2,3
), finance as (
select universe_id,player_id,date_key,sum(gross_minor) gross_minor,sum(net_receipts_minor) net_receipts_minor
from {{ ref('fact_payment_posting') }} group by 1,2,3
)
select s.*,coalesce(a.active,false) active,coalesce(st.session_starts,0) session_starts,
coalesce(d.foreground_seconds,0) foreground_seconds,coalesce(o.settled_orders,0) settled_orders,
coalesce(f.gross_minor,0) gross_minor,coalesce(f.net_receipts_minor,0) net_receipts_minor
from spine s left join activity a using(universe_id,player_id,date_key)
left join starts st using(universe_id,player_id,date_key)
left join duration d using(universe_id,player_id,date_key)
left join orders o using(universe_id,player_id,date_key)
left join finance f using(universe_id,player_id,date_key)
