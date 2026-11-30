select universe_id,player_id,properties->>'order_id' as order_id,
properties->>'payment_attempt_id' as payment_attempt_id,properties->>'sku_id' as sku_id,
event_timestamp as settled_at,region as region_id,platform as platform_id,
cast(properties->>'gross_minor' as bigint) as gross_minor,
cast(properties->>'tax_minor' as bigint) as tax_minor,
cast(properties->>'fee_minor' as bigint) as fee_minor
from {{ ref('stg_events') }} where event_name='purchase_completed'
