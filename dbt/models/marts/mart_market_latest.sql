-- Each market's latest price for each commodity, against the national median that month and against
-- the market's own median over the twelve months before.
with prices as (
    select * from {{ ref('int_retail_prices') }} where not is_outlier
),

latest as (
    select *
    from prices
    qualify month = max(month) over (partition by market_id, commodity_id, unit)
),

own_past as (
    select distinct
        l.market_id, l.commodity_id, l.unit,
        count(*) over w as past_months,
        percentile_cont(p.price, 0.5) over w as past_median
    from latest as l
    join prices as p
        on p.market_id = l.market_id and p.commodity_id = l.commodity_id and p.unit = l.unit
        and p.month between date_sub(l.month, interval 12 month) and date_sub(l.month, interval 1 month)
    window w as (partition by l.market_id, l.commodity_id, l.unit)
)

select
    l.market_id, l.market, l.division, l.district, m.latitude, m.longitude, l.is_camp_area,
    l.commodity, l.category, l.unit, l.is_staple,
    l.month, l.price, l.price_flag,
    l.month_median as national_median,
    l.month_markets as national_markets,
    l.price / l.month_median - 1 as vs_national,
    o.past_months,
    o.past_median,
    l.price / o.past_median - 1 as vs_own_past,
    l.month >= date_sub((select max(month) from prices), interval 2 month) as is_current
from latest as l
join {{ ref('stg_markets') }} as m using (market_id)
left join own_past as o using (market_id, commodity_id, unit)
