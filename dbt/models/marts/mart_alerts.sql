-- Unusual price jumps in a market. For each market, commodity and month, the price is compared with the
-- national median that month (its relative price). The market's usual relative price is the median over its
-- previous six months (at least three of them). A jump is the change from that usual level, so a rise that
-- every market shares is not a jump. An alert is a jump above both alert_floor and the commodity's own
-- alert_quantile of jumps, in a month where at least min_markets markets report (decision 17), so the normal
-- swings of vegetables do not fill the list. Every market-month is kept so the dashboard can show the history.
with prices as (
    select market_id, market, division, district, is_camp_area, commodity, category, unit, is_staple,
        month, price, month_median, month_markets, price / month_median as relative_price
    from {{ ref('int_retail_prices') }}
    where not is_outlier
),

usual as (
    select distinct
        p.market_id, p.commodity, p.unit, p.month,
        count(*) over w as past_months,
        percentile_cont(q.relative_price, 0.5) over w as usual_relative_price
    from prices as p
    join prices as q
        on q.market_id = p.market_id and q.commodity = p.commodity and q.unit = p.unit
        and q.month between date_sub(p.month, interval 6 month) and date_sub(p.month, interval 1 month)
    window w as (partition by p.market_id, p.commodity, p.unit, p.month)
),

jumps as (
    select p.*, u.past_months, u.usual_relative_price, p.relative_price / u.usual_relative_price - 1 as jump
    from prices as p
    join usual as u using (market_id, commodity, unit, month)
    where u.past_months >= 3
),

limits as (
    select distinct
        commodity, unit,
        greatest({{ var('alert_floor') }}, percentile_cont(jump, {{ var('alert_quantile') }}) over (partition by commodity, unit))
            as alert_limit
    from jumps
    where month_markets >= {{ var('min_markets') }}
)

select
    j.*,
    l.alert_limit,
    coalesce(j.month_markets >= {{ var('min_markets') }} and j.jump > l.alert_limit, false) as is_alert
from jumps as j
left join limits as l using (commodity, unit)
