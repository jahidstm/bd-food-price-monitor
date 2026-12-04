-- The national chained index for each staple (decisions 5 and 6), local markets from July 2020.
-- Starting from the first month, the next counted month is the first later month where at least
-- min_markets markets report and at least min_markets of them also reported in the last counted month.
-- The link between two counted months is the geometric mean of the price ratios in the markets that
-- report in both (a Jevons index, as in consumer price indices). Outliers are already removed.
with recursive

prices as (
    select commodity, month, market_id, price
    from {{ ref('int_retail_prices') }}
    where is_staple and not is_outlier and not is_division_series and month >= '2020-07-01'
),

months as (
    select commodity, month, count(*) as markets
    from prices
    group by commodity, month
),

-- price ratios between any two months up to a year apart, for markets that report in both
ratios as (
    select a.commodity, a.month as from_month, b.month as to_month, b.price / a.price as ratio
    from prices as a
    join prices as b
        on a.commodity = b.commodity and a.market_id = b.market_id
        and b.month > a.month and b.month <= date_add(a.month, interval 12 month)
),

links as (
    select distinct
        commodity, from_month, to_month,
        count(*) over w as matched,
        exp(avg(ln(ratio)) over w) as link
    from ratios
    window w as (partition by commodity, from_month, to_month)
),

-- for each month, the next month that would be counted after it
next_counted as (
    select l.commodity, l.from_month, min(l.to_month) as to_month
    from links as l
    join months as m on m.commodity = l.commodity and m.month = l.to_month
    where m.markets >= {{ var('min_markets') }} and l.matched >= {{ var('min_markets') }}
    group by l.commodity, l.from_month
),

chain as (
    select commodity, min(month) as month, cast(null as date) as prev_month
    from months
    group by commodity
    union all
    select c.commodity, n.to_month, c.month
    from chain as c
    join next_counted as n on n.commodity = c.commodity and n.from_month = c.month
)

select
    c.commodity,
    c.month,
    c.prev_month,
    m.markets,
    l.matched as matched_markets,
    coalesce(l.link, 1) as link,
    100 * exp(sum(ln(coalesce(l.link, 1))) over (partition by c.commodity order by c.month)) as chained_index
from chain as c
join months as m using (commodity, month)
left join links as l
    on l.commodity = c.commodity and l.from_month = c.prev_month and l.to_month = c.month
