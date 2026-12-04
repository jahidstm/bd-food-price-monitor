-- Retail prices only (decision 1), one row per commodity, market and month, with the month's median for
-- the same commodity and unit. A price more than outlier_ratio times above or below that median is marked
-- as an outlier when at least min_markets markets report (decision 4).
with retail as (
    select p.*, m.is_camp_area
    from {{ ref('stg_prices') }} as p
    left join {{ ref('stg_markets') }} as m using (market_id)
    where p.price_type = 'Retail'
),

with_median as (
    select
        *,
        percentile_cont(price, 0.5) over (partition by commodity_id, unit, month) as month_median,
        count(*) over (partition by commodity_id, unit, month) as month_markets
    from retail
)

select
    month, market_id, market, division, district, is_camp_area, is_division_series,
    commodity_id, commodity, category, unit, price, price_flag, month_median, month_markets,
    commodity in unnest({{ var('staples') }}) as is_staple,
    month_markets >= {{ var('min_markets') }}
        and (price > {{ var('outlier_ratio') }} * month_median
             or price < month_median / {{ var('outlier_ratio') }}) as is_outlier
from with_median
