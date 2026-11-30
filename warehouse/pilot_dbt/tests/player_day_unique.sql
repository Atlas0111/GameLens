select universe_id,player_id,date_key from {{ ref('mart_player_daily') }} group by 1,2,3 having count(*)<>1
