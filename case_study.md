# Case study: staple food prices in Bangladesh

**To:** Programme Manager, cash-based assistance
**From:** Jahid Hasan
**Live dashboard:** https://bd-food-prices.streamlit.app/

## The question

When you set a transfer value, you need to know what rice, wheat flour, lentils and palm oil cost now, how fast
they are moving, what they will probably cost over the next three months, and which markets look wrong this
month. I built a dashboard that answers this from the WFP market price file, rebuilt automatically every month.

## What the prices are doing

Against July 2020 (= 100), the latest figures are palm oil 234.7, wheat flour 166.3, rice 123.5 and lentils
122.4. Over the last year the picture is mixed:

| Staple | Latest price | Change on a year ago |
|---|---|---|
| Rice (coarse), per kg | Tk 49.0 (July 2026) | -8.2% |
| Wheat flour, per kg | Tk 55.8 (August 2026) | +7.7% |
| Lentils (masur), per kg | Tk 92.5 (July 2026) | -10.9% |
| Palm oil, per litre | Tk 167.5 (July 2026) | +7.2% |

The price is the typical market price across 46 to 75 markets, depending on the staple. The change is measured
in markets that report in both months, so it does not move just because different markets reported.

## What to expect next

I forecast no change from the latest month, with a range. I tested four other models over twelve past months
and none beat that by a margin that matters. A price from a year earlier was far worse, so there is no seasonal
rule to lean on.

Over three months the 80% range is about ±4% for rice, ±5% for lentils, ±6% for wheat flour and ±8 to 9% for
palm oil. In the test the range held the real price in 96% of cases. The test year was calm; wheat flour rose
22.4% in the three months to December 2022 and no model here would have seen it coming.

## Markets to watch

The alert rule flags a market whose price jumped more than 20% against its usual position to the national
median, and more than the usual swing for that commodity. It gave 84 alerts from September 2024 to August 2026,
a median of 4 a month. 53 of them are vegetables and fruits. One staple alert repeats: coarse rice in Narsingdi
Sadar was 28% above its usual position in June 2026 and 25% in July. It is one market and I have not checked it
against another source, so I would call the field team before acting on it.

## Recommendations

1. Set transfer values from the latest price and its range, not from the forecast point.
2. Review staple alerts first. A repeat alert in the same market is worth a call; a single vegetable alert
   usually is not.
3. Use the figures as a guide to the national level, not to what a household pays: they cover four items, with
   no quantities.

## What this cannot tell you

- **The present.** WFP publishes about two months after the price month, so a July forecast covers August to
  October, partly already past.
- **Why prices moved.** The data has no cause. In September 2024 WFP changed how prices are marked, in the same
  month as floods and a change of government, and the two cannot be separated.
- **Division-level forecasts.** A division has 3 to 10 markets a month for a staple, too few for a reliable series.
- **Forecast track record on live data.** The pipeline has run once. The dashboard's "Can you trust the forecast?"
  page will score its own forecasts as WFP adds months.

## How it runs

On the 10th of every month a free GitHub job downloads the file, checks it, rebuilds the tables in BigQuery with
dbt, makes new forecasts and updates the dashboard. It costs $0 a month. Code, decisions and method:
https://github.com/jahidstm/bd-food-price-monitor

Data: WFP, *Bangladesh - Food Prices*, via the Humanitarian Data Exchange, CC BY-IGO. Not endorsed by WFP.
