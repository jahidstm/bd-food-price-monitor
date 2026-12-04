-- Plain national median of every retail commodity by month, for tracking (forecasts cover staples only).
select distinct
    commodity, category, unit, month, is_staple,
    count(*) over w as markets,
    percentile_cont(price, 0.5) over w as median_price
from {{ ref('int_retail_prices') }}
where not is_outlier
window w as (partition by commodity, category, unit, month, is_staple)
