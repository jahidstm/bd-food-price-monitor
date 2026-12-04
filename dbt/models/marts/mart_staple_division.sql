-- Plain median of each staple by division and month, local markets from July 2020.
-- No chained index here: a division has 3 to 10 markets in a typical month, too few for the matched-market
-- rule (decision 12). The number of markets is kept so the reader can judge each figure.
select distinct
    commodity, division, month, unit,
    count(*) over w as markets,
    percentile_cont(price, 0.5) over w as median_price
from {{ ref('int_retail_prices') }}
where is_staple and not is_outlier and not is_division_series and month >= '2020-07-01'
window w as (partition by commodity, division, month, unit)
