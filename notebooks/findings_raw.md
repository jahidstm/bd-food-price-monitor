# Findings, raw (Phase 4)

Each finding has its number, where it comes from, and how strong it is. Strength: **strong** (large effect,
many points, robust to the method), **moderate** (clear but on few points or sensitive to a choice),
**weak** (suggestive only).

## Prices

1. **Staple prices are much higher than in mid 2020, and the rise is uneven.** Chained index, July 2020 = 100,
   latest counted month: palm oil 234.7, wheat flour 166.3, rice 123.5, lentils 122.4. Source:
   `mart_staple_monthly`. **Strong.**
2. **Over the last year, two staples fell and two rose.** Change against the same month a year before:
   lentils −10.9% and rice −8.2% (July 2026), palm oil +7.2% (July 2026), wheat flour +7.7% (August 2026).
   **Strong** for the direction; the size depends on 46 to 75 markets a month.
3. **Most markets keep the same price from one month to the next.** In July 2026, 60% of the 72 lentil markets
   that reported in both June and July had the same price. This is why the national index uses the geometric
   mean of price ratios (decision 6). **Strong.**

## Forecasting

4. **Nothing beat a no-change forecast.** Rolling-origin backtest, 12 origins (May 2025 to May 2026), 41 scored
   points per horizon. Mean MASE: AutoETS 0.972, no change 0.978, AutoARIMA 1.186, LightGBM 1.408, price a year
   earlier 4.642. AutoETS is 0.6% better than no change, which is noise at this size. **Strong** that the
   seasonal baseline and the complex models lose; **moderate** on the order of the top two.
5. **There is no useful seasonal pattern in these four staples.** The price twelve months earlier has a mean
   sMAPE of 7.7% against 1.6% for no change. **Strong.**
6. **Typical forecast error is small, because prices are sticky.** No-change sMAPE: 1.0% one month ahead, 1.7%
   two months, 2.2% three months. **Moderate:** the last year was calm; larger moves have happened within
   three months (wheat flour +22.4% in the three months to December 2022, palm oil +20.7% to January 2021),
   and no model here would have seen that coming.
7. **The intervals are cautious.** 80% intervals of the no-change model held the actual price in 96% of cases,
   95% intervals in 98%. Three months out, the 80% interval is about ±4% for rice, ±5% for lentils, ±6% for
   wheat flour and ±8 to 9% for palm oil. **Moderate** (41 points per horizon).
8. **LightGBM over four short series is the worst of the real models**, and its conformal intervals are too
   narrow (72% inside the 80% interval). About 70 months per staple is too little for a learnt model. **Moderate.**

## Alerts

9. **A flat threshold on price jumps mostly flags vegetables.** A jump above 20% gives 620 alerts in 23 months
   (median 30 a month), 91% of them vegetables and fruits, whose 99th percentile jump is 64%. **Strong.**
10. **The chosen rule gives a short list.** Jump above 20% and above the commodity's 99th percentile: 84 alerts
    from September 2024 to August 2026 across 88 markets, median 4 a month, at most 12. 53 of the 84 are still
    vegetables and fruits. **Strong** on the counts; whether each alert matters is for the reader.
11. **One staple alert repeats: coarse rice in Narsingdi Sadar**, 28% above its usual position against the
    national median in June 2026 and 25% in July 2026. Two months in a row makes an entry error less likely.
    **Weak:** one market, no outside source checked.

## What the data cannot answer

- **Why prices moved.** The September 2024 change in how WFP marks prices coincides with the floods and the
  change of government; the data has no cause.
- **The present.** WFP publishes about two months after the price month. A forecast from July 2026 covers
  August to October 2026, which is partly in the past when it is published. Its practical use is an estimate
  for the months not yet published, with a range, not a long view.
- **What households pay in total.** There are no quantities or verified basket weights, so no basket cost
  (decision 14).
- **Division forecasts.** A division has 3 to 10 markets a month for a staple, too few for a reliable series.
