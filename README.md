# Bangladesh Food Price Monitor

**Live dashboard: https://bd-food-prices.streamlit.app/**

![Dashboard overview](images/app_overview.png)

I built this to answer one question for a programme manager running cash-based food assistance in Bangladesh
(or a procurement lead at a food company): what do four staple foods cost now, how fast are prices moving, what
are they likely to cost over the next three months, and which markets show an unusual jump this month?

The four staples are coarse rice, wheat flour, lentils (masur) and palm oil. The data is the WFP market price
file for Bangladesh. A pipeline in the cloud rebuilds everything from it every month, with no one clicking
anything.

## How it fits together

```mermaid
flowchart LR
    A[WFP prices on HDX] -->|GitHub Actions, monthly| B[Python: download and check]
    B --> C[(BigQuery raw)]
    C -->|dbt| D[(staging and marts)]
    D --> E[Forecast: Python]
    E --> F[(BigQuery forecasts)]
    E -->|history.csv| G[Repo: past forecasts]
    G --> E
    D --> H[Streamlit dashboard]
    F --> H
```

- **Ingest** (`pipeline/ingest.py`): looks the file up through the HDX API, checks every column name and type,
  and stops with a message if anything changed.
- **Transform** (`dbt/`): staging, intermediate and mart models with 51 models and tests. The national price is a
  chained index of markets that report in two months running, so a change in which markets report does not move
  the price.
- **Forecast** (`pipeline/forecast.py`): one to three months ahead, with 80% and 95% ranges. Past forecasts are
  kept in `forecasts/history.csv`, so they can be scored later against prices that were not known at the time.
- **Run** (`pipeline/run.py`, `.github/workflows/monthly.yml`): GitHub Actions runs it on the 10th of each month.
  It signs in to Google Cloud without a stored key (Workload Identity Federation).
- **Dashboard** (`app/`): five pages on Streamlit. It reads BigQuery through a service account that can only read
  the final tables.

The dbt model documentation is at https://jahidstm.github.io/bd-food-price-monitor/.

## Data and limits

The prices come from WFP, *Bangladesh - Food Prices*, on the Humanitarian Data Exchange
(https://data.humdata.org/dataset/wfp-food-prices-for-bangladesh), under CC BY-IGO. The file I used has 34,490
rows from July 1998 to September 2026, 124 markets and 73 commodities. The charts and tables here are my own
work and are not endorsed by WFP. Licence details are in [LICENSE.md](LICENSE.md).

What the data does not give you:

- **Only four staples have a long history.** Most other commodities start in 2024, so only these four are forecast.
- **The markets change in July 2020.** Before it the prices come from six division series, after it from about 50
  local markets. I do not join them, so the national series starts in July 2020.
- **The number of markets reporting jumps around** (38 lentil markets in April 2026, 79 in May 2026). That is why
  the national figure is built from price changes in the same markets.
- **Entry errors exist.** 50 of 29,269 rows are more than 2.5 times above or below the month's median. I drop them.
- **WFP publishes about two months late.** A forecast made from July 2026 covers August to October 2026, partly in
  the past when it comes out. It is an estimate for months not yet published, not a long view.
- **In September 2024 WFP changed how prices are marked** (aggregate to actual), in the same month as floods and a
  change of government. The data cannot separate a change of method from a real rise.

## Decisions

Nineteen choices are written down with the reason, the rows they affect and the alternative in
[decision_log.md](decision_log.md). The ones that matter most:

- Retail prices only; wholesale is a few Dhaka series that end by 2021.
- A national month counts only if at least six markets report, and at least six of them reported in the last
  counted month.
- The national change is the geometric mean of price ratios (a Jevons index). A median of ratios stayed stuck at
  1.0, because most markets keep the same price from month to month.
- No basket index. There are no verified quantities, and equal weights would have no basis.

## Forecast result

I tested five models on twelve forecast origins (May 2025 to May 2026), one to three months ahead, with the model
refitted each time. MASE is scaled by a no-change forecast on the training data, so below 1 beats that benchmark.

| Model | Mean MASE |
|---|---|
| AutoETS | 0.972 |
| No change from last month | 0.978 |
| AutoARIMA | 1.186 |
| LightGBM | 1.408 |
| Price a year earlier | 4.642 |

![Backtest error by model](images/02_backtest.png)

No model beat the no-change forecast by the 5% margin I set before looking, so the pipeline forecasts no change
and gives the range around it. The price a year earlier is by far the worst: these staples follow trends and
shocks, not a calendar. For no change, the average error is 1.0% one month ahead, 1.7% at two months and 2.2% at
three. The 80% ranges held the actual price in 96% of cases and the 95% ranges in 98%, so they are cautious.

This was a calm year. Larger moves have happened within three months (wheat flour +22.4% in the three months to
December 2022, palm oil +20.7% to January 2021), and none of the models would have seen them coming.

The pipeline has only run once, so the dashboard has no scored forecasts of its own yet. The page "Can you trust
the forecast?" fills in as WFP adds months.

## Findings

1. **Prices are much higher than in July 2020, unevenly.** On an index with July 2020 = 100: palm oil 234.7,
   wheat flour 166.3, rice 123.5, lentils 122.4.
2. **Over the last year two staples fell and two rose.** Lentils -10.9% and rice -8.2% (July 2026), palm oil
   +7.2% (July 2026), wheat flour +7.7% (August 2026).
3. **Most markets do not change their price from one month to the next.** In July 2026, 60% of 72 lentil markets
   had the same price as in June.
4. **A flat 20% jump rule mostly flags vegetables.** It gives 620 alerts in 23 months, 91% vegetables and fruits.
   Scaling the limit to each commodity's own history gives 84 alerts since September 2024, a median of 4 a month.
5. **One staple alert repeats:** coarse rice in Narsingdi Sadar was 28% above its usual position against the
   national median in June 2026 and 25% in July 2026. It is one market and I checked no outside source.

![Alerts per month](images/02_alerts.png)

## What I would do with it

- **Set transfer values on the latest index and its range, not on a forecast point.** Over three months the 80%
  range is about ±4% for rice, ±5% for lentils, ±6% for wheat flour and ±8 to 9% for palm oil.
- **Look at the alerts for staples first.** Most of the 84 alerts are vegetables, which swing by half in a normal
  month. A repeat alert on a staple in one market is worth a call to the field team before it is believed.
- **Do not read the national price as a household cost.** It covers four items with no quantities.

## Screenshots

| | |
|---|---|
| ![Staple explorer](images/app_staple.png) | ![Markets](images/app_markets.png) |
| ![Alerts](images/app_alerts.png) | ![Can you trust the forecast](images/app_trust.png) |

## Run it yourself

You need Python 3.13 and a Google Cloud project with BigQuery (the free sandbox works).

```bash
python -m venv .venv && source .venv/bin/activate     # on Windows: .venv/Scripts/activate
pip install -r requirements.txt
gcloud auth application-default login
bash infra/setup_gcp.sh                                # one-time setup: datasets, service accounts
python -m pipeline.run                                 # download, load, dbt build, forecast
streamlit run app/Home.py
```

The project id `bd-food-price-monitor` and the repo name are written in `infra/setup_gcp.sh`,
`pipeline/ingest.py`, `pipeline/forecast.py`, `app/common.py`, `dbt/profiles.yml` and
`.github/workflows/monthly.yml`; change them to yours. Checks: `ruff check pipeline tests`, `python -m pytest`,
`dbt parse --project-dir dbt --profiles-dir dbt`.

## The monthly run

On the 10th of each month at 03:00 UTC, GitHub Actions downloads the file, rebuilds every table, adds new
forecasts and commits `forecasts/history.csv` if there are any. Every table is rebuilt even when WFP has added
nothing, because sandbox tables expire after 60 days. If WFP changes the file layout, the run stops at the first
step with the column that changed.

## Cost

$0 a month, no card on file: the BigQuery sandbox, GitHub Actions on a public repo, Streamlit Community Cloud and
GitHub Pages are all free. The sandbox has no DML, so the pipeline uses load jobs and rebuilds tables. The
trade-off is that a free Streamlit app sleeps after a few idle days, and the first visitor waits about 30 seconds.

## Notebooks

- [notebooks/01_profile.ipynb](notebooks/01_profile.ipynb): what is wrong with the data before any modelling.
- [notebooks/02_forecast.ipynb](notebooks/02_forecast.ipynb): the backtest, the model choice and the alert rule.
- [notebooks/findings_raw.md](notebooks/findings_raw.md): every finding with its source and how strong it is.

Jahid Hasan
