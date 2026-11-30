with settlement as (
select universe_id,player_id,order_id,cast(settled_at as date) as date_key,region_id,platform_id,
gross_minor,0::bigint as refund_minor,tax_minor as tax_net_minor,fee_minor as fee_net_minor
from {{ ref('fact_purchase') }}
), adjustments as (
select p.universe_id,p.player_id,p.order_id,cast(e.event_timestamp as date) as date_key,p.region_id,p.platform_id,
0::bigint as gross_minor,
case when e.event_name='purchase_refunded' then cast(e.properties->>'refund_minor' as bigint) else 0 end as refund_minor,
case when e.event_name='purchase_refunded' then -cast(e.properties->>'tax_reversal_minor' as bigint) else 0 end as tax_net_minor,
case when e.event_name='purchase_refunded' then -cast(e.properties->>'fee_reversal_minor' as bigint) else cast(e.properties->>'fee_minor' as bigint) end as fee_net_minor
from {{ ref('stg_events') }} e
join {{ ref('fact_purchase') }} p on e.universe_id=p.universe_id and (e.properties->>'order_id')=p.order_id and e.player_id=p.player_id
where e.event_name in ('purchase_refunded','fee_posted')
), ledger as (select * from settlement union all select * from adjustments)
select *,gross_minor-refund_minor-tax_net_minor-fee_net_minor as net_receipts_minor from ledger
