select universe_id,player_id,event_timestamp as registered_at,cast(event_timestamp as date) registration_date,
region as registration_region_id,platform as registration_platform_id,properties->>'server_id' as server_id
from {{ ref('stg_events') }} where event_name='account_created'
