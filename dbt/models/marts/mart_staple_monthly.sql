-- National price of each staple by month.
-- From July 2020: plain median across local markets, the chained index, and a price in taka that follows
-- the index and equals the plain median in the latest counted month (decision 7).
-- Before July 2020: plain median of the division series only, kept as a separate long view (decision 3).
with prices as (
    select *, if(is_division_series, 'division series', 'local markets') as segment
    from {{ ref('int_retail_prices') }}
    where is_staple and not is_outlier
        and ((is_division_series and month < '2020-07-01') or (not is_division_series and month >= '2020-07-01'))
),

plain as (
    select distinct
        commodity, month, unit, segment,
        count(*) over w as markets,
        percentile_cont(price, 0.5) over w as median_price
    from prices
    window w as (partition by commodity, month, unit, segment)
),

chain as (
    select * from {{ ref('int_staple_chain') }}
),

latest as (
    select c.commodity, c.chained_index, p.median_price
    from chain as c
    join plain as p using (commodity, month)
    qualify c.month = max(c.month) over (partition by c.commodity)
)

select
    p.commodity,
    p.month,
    p.unit,
    p.segment,
    p.markets,
    p.median_price,
    c.month is not null as is_counted,
    c.matched_markets,
    c.chained_index,
    c.chained_index * l.median_price / l.chained_index as price,
    c.chained_index / m1.chained_index - 1 as change_on_month,
    c.chained_index / m12.chained_index - 1 as change_on_year
from plain as p
left join chain as c using (commodity, month)
left join latest as l using (commodity)
left join chain as m1 on m1.commodity = p.commodity and m1.month = date_sub(p.month, interval 1 month)
left join chain as m12 on m12.commodity = p.commodity and m12.month = date_sub(p.month, interval 12 month)
