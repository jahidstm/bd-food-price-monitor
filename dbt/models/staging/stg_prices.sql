-- Typed and renamed prices. Units given as a weight (500 G, 12 KG, 100 KG) become per kg; piece, litre and
-- pack units stay as they are. The month is stored as its first day (decision 11).
with src as (
    select * from {{ source('raw', 'prices') }}
)

select
    date_trunc(date, month) as month,
    market_id,
    market,
    admin1 as division,
    admin2 as district,
    commodity_id,
    commodity,
    category,
    pricetype as price_type,
    priceflag as price_flag,
    unit as source_unit,
    case when unit in ('500 G', '12 KG', '100 KG') then 'KG' else unit end as unit,
    case unit when '500 G' then price * 2 when '12 KG' then price / 12 when '100 KG' then price / 100 else price end as price,
    price as source_price,
    usdprice as price_usd,
    market like '% Division' or market = 'Dhaka' as is_division_series
from src
where true
-- one row per key; the source has none twice, this guards a future file
qualify row_number() over (
    partition by src.market_id, src.commodity_id, src.unit, src.pricetype, src.date order by src.price
) = 1
