# Decision log

## Google Cloud setup (`infra/setup_gcp.sh`, `infra/make_datasets.py`)

**Project:** `bd-food-price-monitor`, a new Google Cloud project with no billing account, so it uses the
BigQuery sandbox and cannot be charged. `gcloud` shows billing as disabled.

**What the sandbox allows, tested on 4 December 2026 in `asia-south1` (Mumbai):**

| Test | Result |
|---|---|
| Create a dataset in `asia-south1` and in `US` | works in both |
| `CREATE OR REPLACE TABLE ... AS SELECT` and `CREATE OR REPLACE VIEW` | works |
| Load job from a file or rows | works |
| `INSERT` and `MERGE` | blocked: "DML queries are not allowed in the free tier" |
| Table lifetime | 60 days (datasets default to 5,184,000,000 ms) |

**What I decided because of that:**
- Datasets are in `asia-south1`, the closest region, since the sandbox allows it.
- Every monthly run rebuilds all tables from the source file with load jobs and `CREATE OR REPLACE`, so a
  table expiring after 60 days does not matter and no DML is needed. dbt models use the `table` and `view`
  materialisations only, never `incremental` or snapshots.
- The history of past forecasts cannot live in a table that expires, so it is kept as a CSV in the repo
  (`forecasts/history.csv`) and loaded each run.
- If a limit ever blocks the work, the fallback is to link billing with a budget alert of $1; the usage would
  stay inside the free tier (10 GB storage, 1 TB of queries a month). Not needed so far.

**Datasets:** `raw` (the source file as loaded), `staging`, `marts`, `forecasts`.

**Accounts, with the least access that works:**
- `pipeline`: BigQuery Data Editor and Job User on the project. It has **no key**. The GitHub Actions run
  signs in through Workload Identity Federation: a pool `github` with an OIDC provider `github-actions`
  (issuer `https://token.actions.githubusercontent.com`) that accepts only tokens where
  `assertion.repository == 'jahidstm/bd-food-price-monitor'`, and only that repository may act as the account.
- `dashboard`: Job User on the project, and read access only on `marts` and `forecasts`. Its key is made in
  Phase 6, written outside the repo, pasted into Streamlit's secrets and deleted locally.

**Not secrets:** the project ID, the project number and the provider name appear in the workflow files. They
identify the project but give no access without a token from this repository.

## Source

**WFP food prices for Bangladesh**, published by WFP (World Food Programme) on the Humanitarian Data Exchange:
https://data.humdata.org/dataset/wfp-food-prices-for-bangladesh. Licence: CC BY-IGO
(https://creativecommons.org/licenses/by/3.0/igo/). HDX lists the sources inside it as WFP market monitoring,
FAO GIEWS / FPMA, the Department of Agricultural Marketing (DAM) and the Bangladesh Milk Producers'
Co-operative Union. Downloaded on 4 December 2026: the price file was last changed on HDX on 4 November 2026
and runs from July 1998 to September 2026; the markets file was last changed on 18 October 2026.
HDX says the update frequency is monthly, but "updates may occur more or less frequently".

`pipeline/ingest.py` looks the file links up through the HDX API on every run, checks the column names and
types, and stops with a message if they change. It saves the files to `data/raw/` (gitignored, rebuilt on
every run) and replaces `raw.prices`, `raw.markets` and `raw.source_meta` in BigQuery with load jobs.
Result: 34,490 price rows, 124 markets, 73 commodities, 171 markets in the markets file.

## What the profile found (`notebooks/01_profile.ipynb`)

1. **The files have no HXL tag row.** Many HDX files have a second header row of tags (`#date`, `#adm1`); these
   do not. Skipping it by habit would drop the first real row. The ingest drops it only if it starts with `#`.
2. **Clean at the row level:** no missing values, no duplicate market, commodity, unit, price type and month,
   every price above zero, every date on the 15th, one currency (BDT).
3. **Retail dominates.** 33,623 retail rows; 867 wholesale rows, all from a few Dhaka series that end by 2021.
4. **Only four staples have long national series:** coarse rice (from 2004), wheat flour, lentils (masur) and
   palm oil (from 2005), all per kg or per litre. Most of the other 69 commodities start in 2024.
5. **The set of markets changes completely in July 2020.** Before it, the core staples come from six
   division-level series and a Dhaka series, which all end in June or July 2020. About 50 local markets start
   in July 2020. In the overlap months (May to July 2020) the two medians are within 0.91 to 1.05 of each other.
6. **The number of markets changes a lot after 2020** (for example 38 lentil markets in April 2026 and 79 in
   May 2026). A plain median across whichever markets reported moves by up to 7 to 13% for that reason alone.
7. **Some months have almost no markets:** 3 or 4 in November 2025 and January 2026 for wheat flour, lentils and
   palm oil, none for rice; coarse rice has only 7 to 11 markets from December 2021 to April 2022 and January to
   April 2023. In September 2026 palm oil has 9 markets, none of which reported in July or August.
8. **Entry errors exist.** 50 of 29,269 rows (0.17%) in months with at least six markets are more than 2.5 times
   above or below the month's median, for example sugar at 5,804.44 BDT a kg in Chittagong (May 2025), palm oil
   at 680 in Sirajgonj (July 2024, 124.5 the month before and 127.3 after), and every Patuakhali price in March
   2025. The 99.9th percentile of price over the month's median is 2.38.
9. **`priceflag` changes from "aggregate" to "actual" in September 2024** for the local markets. Matched
   markets show coarse rice +2.2% and palm oil +4.0% that month, against a usual monthly change of about 0.5%.
   August and September 2024 also had floods and a change of government, so the data cannot say whether part
   of the rise is a change of method.
10. **Markets in the Rohingya response area** (Bhashan Char, Teknaf, Ukhia, Cox's Bazar Sadar) price the core
    staples at 0.99 to 1.07 of the national median.

## Decisions

| # | Decision | Why | Rows affected | Alternative |
|---|---|---|---|---|
| 1 | Use retail prices only | Wholesale covers only a few Dhaka series that end by 2021 | 867 wholesale rows left out | keep wholesale as its own series |
| 2 | Forecast only the four long staples: coarse rice, wheat flour, lentils (masur), palm oil | Only they have enough months (71 or 72 usable months from July 2020); others start in 2024 | other commodities are tracked in the dashboard, not forecast | forecast every commodity with two years of data |
| 3 | The national series used for modelling starts in July 2020; the division series before it are kept as a separate long view and not joined on | The markets are different; a join would rest on two or three overlap months with one or two new markets | 2004 to June 2020 not used for the model | join the segments with the overlap ratio |
| 4 | Drop a price more than 2.5 times above or below the median of its commodity, unit and month (months with at least six markets) | Catches every clear entry error while keeping real swings (the 99.9th percentile is 2.38) | 50 rows | 2 times (111 rows, drops real vegetable swings) or 3 times (23 rows, keeps clear errors) |
| 5 | A national month counts only if at least six markets report and at least six of them also reported in the last counted month | Six is the number of division series the long history rests on; fewer gives a median of a handful of markets | November 2025 and January 2026 (rice has no prices at all in those months), palm oil September 2026; rice keeps its thin 2022 and 2023 months | 15 markets, which would cut nine rice months |
| 6 | National price change = geometric mean of the month-to-month price ratios in markets that report in both months (a Jevons index), chained into an index (July 2020 = 100). Changed from the median of the ratios after building it in dbt, see below | Removes the jumps that come from different markets reporting, as price indices do | all national figures | median of the ratios (first choice); plain median across markets |
| 7 | The price shown in BDT is the index scaled so that its latest month equals that month's plain median across markets, with the number of markets shown | Readers want a price in taka; the latest median is what markets charge now, and the index gives comparable history | display only | show the index without taka |
| 8 | A month dropped by rule 5 is filled by straight-line interpolation of the log index only inside the model, flagged, and never shown or scored as data | The forecasting models need a regular monthly series | 2 months per staple (November 2025, January 2026) | drop the staple |
| 9 | Keep `aggregate` and `actual` prices together | They never overlap for the same market and month, and the market IDs stay the same; the September 2024 change cannot be separated from real events | all rows | drop the aggregate period (2020 to August 2024) |
| 10 | Keep the markets in the Rohingya response area and tag them | Their staple prices are close to the national median | 4 markets | leave them out of national figures |
| 11 | Store the month as the first day of the month in staging | The source always uses the 15th, which carries no information | all rows | keep the 15th |
| 12 | Prices given for a weight (500 G milk powder, 12 KG gas, 100 KG wholesale) are converted to per kg; piece, roll and pack units stay as they are | Lets the dashboard compare like with like | 148 retail rows and 867 wholesale rows | keep source units |
| 13 | Division figures are the plain median with the number of markets beside it, without a chained index | A division has 3 to 10 markets in a typical month, below the six markets rule 5 needs | all division figures | a chain with a lower minimum |
| 14 | No combined staples index or basket cost | The data has no verified basket quantities for Bangladesh; equal weights would be a choice with no basis | none | equal-weight geometric mean of the four staples |
| 15 | The alerts table is built in Phase 4, with the rule chosen there | The rule needs the backtest of how many alerts it would have given in past months | none | a fixed rule now |
| 16 | The pipeline forecasts no change from the last month, with the model's 80% and 95% intervals | In the backtest no model beat it by the 5% margin set before looking (AutoETS was 0.6% better; AutoARIMA, LightGBM and the seasonal naive were worse) | all forecasts | AutoETS |
| 17 | Alert when a market's jump against its usual position to the national median is above 20% and above the commodity's 99th percentile of jumps, in months with at least six markets | A flat 20% gives 30 alerts a month, 91% vegetables; this rule gives a median of 4 a month since September 2024 and still catches a 20% jump in steady staples | 84 alerts since September 2024 | flat 20% or 30%; the 98th percentile (6 a month) |
| 18 | Past forecasts are stored with the ratio of the chained index to the taka price at their origin, and scored on the chained index | The taka price is rescaled every month to the latest median (decision 7), so a taka forecast from an earlier run is not on the same scale as a later taka price; the index keeps its scale | every scored forecast | score in taka |
| 19 | Every monthly run reloads and rebuilds every table, even when the source has no new month; only the forecast history waits for a new month | Sandbox tables expire after 60 days; a run that stopped early would let the dashboard empty if WFP skipped two uploads | all tables | stop the run when nothing is new |

## The dbt build (`dbt/`)

Layers: `stg_prices` and `stg_markets` (views over `raw`), `int_retail_prices` (retail, outlier flag) and
`int_staple_chain` (counted months and the chained index, a recursive query), and four tables in `marts`:
`mart_staple_monthly`, `mart_staple_division`, `mart_commodity_monthly`, `mart_market_latest`. 47 models and
tests pass. Source freshness warns: the newest month (September 2026) is more than 75 days old on
4 December 2026, which is how WFP publishes, not a fault.

**Why decision 6 changed.** With the median of the ratios, most links were exactly 1, because most markets
keep the same price from one month to the next (in July 2026, 60% of the 72 lentil markets that reported in
both months had the same price). The median then ignores the markets that did change: 43 of 70 lentil links
and 43 of 71 wheat flour links were exactly 1, and over the whole period the rice index drifted away from
the market prices:

| Staple | Change July 2020 to latest, plain median | Median-of-ratios chain | Geometric-mean chain |
|---|---|---|---|
| Rice (coarse) | +21.0% | +35.2% | +23.5% |
| Wheat flour | +69.1% | +56.9% | +66.3% |
| Lentils (masur) | +27.6% | +24.3% | +22.4% |
| Oil (palm) | +138.1% | +125.6% | +134.7% |

The geometric mean of price ratios is the standard formula for the lowest level of a consumer price index.
It is sensitive to extreme ratios, but those are removed by decision 4 first.

**Cross-check against pandas on the raw file** (recomputed from the CSV, not from BigQuery):

| Number | pandas | BigQuery |
|---|---|---|
| Outlier rows (decision 4) | 50 | 50 |
| Counted months: rice, wheat flour, lentils, palm oil | 71, 72, 71, 72 | 71, 72, 71, 72 |
| Chained index in the latest counted month: rice, wheat flour, lentils, palm oil | 123.5065, 166.2674, 122.4059, 234.7339 | the same |
| Rows and price total in `mart_market_latest` | 1,786 and 173,523.26 | 1,786 and 173,523.26 |

## Forecasting and alerts (`notebooks/02_forecast.ipynb`, `pipeline/forecast.py`, `dbt/models/marts/mart_alerts.sql`)

The backtest, the model choice and the alert rule are in the notebook; the findings with their numbers and
strength are in `notebooks/findings_raw.md`. Decision 15 is done: `mart_alerts` holds every market-month with
its jump, so the dashboard can show the history behind each alert.

## Monthly pipeline (`pipeline/run.py`, `.github/workflows/`)

`monthly.yml` runs on the 10th of each month and on manual start. It signs in to Google Cloud through Workload
Identity Federation (no key in GitHub), runs `python -m pipeline.run` (ingest, `dbt build`, forecast, three
tables in the `forecasts` dataset: `latest`, `history`, `scores`), and commits `forecasts/history.csv` as
"monthly data update" under Jahid Hasan's name. `checks.yml` runs `ruff`, `pytest` and `dbt parse` on every
push; `dbt parse` checks the project without a connection to BigQuery.

Tested on 4 December 2026 from `dev`: the first run added 12 forecasts (four staples, three months each) and
committed the history; a second run found no new month, rebuilt the tables and made no commit. No forecast can
be scored yet: the first scores come with the first WFP upload that adds a counted month after each
staple's origin (July 2026, or August 2026 for wheat flour).
