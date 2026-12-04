select
    market_id,
    market,
    admin1 as division,
    admin2 as district,
    latitude,
    longitude,
    -- markets in the Rohingya response area of Cox's Bazar, tagged and kept (decision 10)
    market_id in (6424, 4054, 3159, 3162) as is_camp_area
from {{ source('raw', 'markets') }}
