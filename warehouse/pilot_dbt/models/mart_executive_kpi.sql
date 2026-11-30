with calendar as (
select distinct p.universe_id,cast(d.day as date) date_key
from {{ ref('dim_player') }} p cross join generate_series(date '2024-02-01',date '2024-02-21',interval 1 day) d(day)
), activity as (
select universe_id,date_key,count(*) filter(where active) dau from {{ ref('mart_player_daily') }} group by 1,2
), revenue as (
select universe_id,date_key,sum(gross_bookings_minor) gross_bookings_minor,sum(refunds_minor) refunds_minor,sum(net_receipts_minor) net_receipts_minor
from {{ ref('mart_revenue_daily') }} group by 1,2
)
select c.*,coalesce(a.dau,0) dau,coalesce(r.gross_bookings_minor,0) gross_bookings_minor,
coalesce(r.refunds_minor,0) refunds_minor,coalesce(r.net_receipts_minor,0) net_receipts_minor,
coalesce(r.net_receipts_minor,0)::double/nullif(coalesce(a.dau,0),0) arpdau_minor
from calendar c left join activity a using(universe_id,date_key) left join revenue r using(universe_id,date_key)
