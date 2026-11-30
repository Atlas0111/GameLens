select universe_id,session_id,player_id,
min(event_timestamp) filter(where event_name='session_start') as started_at,
max(event_timestamp) filter(where event_name='session_end') as ended_at,
sum(case when event_name='heartbeat' then cast(properties->>'active_seconds' as bigint) else 0 end) as active_seconds
from {{ ref('stg_events') }} where session_id is not null
group by universe_id,session_id,player_id
