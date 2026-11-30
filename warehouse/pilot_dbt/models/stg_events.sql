select distinct universe_id,event_id,event_name,player_id,session_id,event_timestamp,ingested_at,platform,region,game_version,properties
from {{ source('pilot','raw_events') }}
where ingested_at < timestamptz '2024-02-23 00:00:00+00'
