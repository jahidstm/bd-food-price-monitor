# The monthly run: ingest -> dbt build -> forecast -> forecast tables in BigQuery -> forecast history.
# Every table is rebuilt on every run, so the BigQuery sandbox's 60-day table expiry never empties the dashboard.
# The history only grows when the source has a newer month; past forecasts are scored on the chained index,
# which keeps its scale from month to month, unlike the price in taka (decision 18).
import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import forecast as fc
from pipeline import ingest

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "forecasts" / "history.csv"
DBT = str(ROOT / "dbt")
VALUES = ["forecast", "lo-80", "hi-80", "lo-95", "hi-95"]


def dbt_build():
    from dbt.cli.main import dbtRunner

    res = dbtRunner().invoke(["build", "--project-dir", DBT, "--profiles-dir", DBT])
    if not res.success:
        raise RuntimeError("dbt build failed; see the log above")


def new_forecasts(raw):
    """This month's forecasts, with the factor that turns taka into the chained index at their origin."""
    series = fc.fill_gaps(raw)
    out = fc.forecast(series)
    counted = raw[raw.is_counted]
    factor = (counted.chained_index / counted.price).groupby(counted.unique_id).last().rename("index_per_taka")
    out = out.join(factor.round(6), on="unique_id")
    out[VALUES] = out[VALUES].round(3)
    out["horizon"] = (out.ds.dt.year - out.origin.dt.year) * 12 + out.ds.dt.month - out.origin.dt.month
    out["made_on"] = datetime.date.today().isoformat()
    return out[["unique_id", "origin", "ds", "horizon", "model", *VALUES, "index_per_taka", "made_on"]]


def add_to_history(history, new):
    """Append forecasts from an origin not yet in the history; return the history and the rows added."""
    if history.empty:
        return new.copy(), len(new)
    seen = set(zip(history.unique_id, history.origin))
    add = new[[(u, o) not in seen for u, o in zip(new.unique_id, new.origin)]]
    return pd.concat([history, add], ignore_index=True), len(add)


def score_history(history, raw):
    """Past forecasts whose month now has a counted price, compared on the chained index."""
    actual = raw[raw.is_counted][["unique_id", "ds", "chained_index"]]
    s = history.merge(actual, on=["unique_id", "ds"])
    for c in VALUES:
        s[c + "_index"] = s[c] * s.index_per_taka
    s["pct_error"] = s.forecast_index / s.chained_index - 1
    s["in80"] = s.chained_index.between(s["lo-80_index"], s["hi-80_index"])
    s["in95"] = s.chained_index.between(s["lo-95_index"], s["hi-95_index"])
    return s


def write_tables(client, tables):
    from google.cloud import bigquery

    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    for name, df in tables.items():
        df = df.rename(columns=lambda c: c.replace("-", "_"))
        client.load_table_from_dataframe(df, f"{fc.PROJECT}.forecasts.{name}", job_config=config).result()
        print(f"forecasts.{name}: {len(df):,} rows")


def read_history():
    if not HISTORY.exists():
        return pd.DataFrame()
    return pd.read_csv(HISTORY, parse_dates=["origin", "ds"])


def main():
    from google.cloud import bigquery

    frames, meta = ingest.download()
    print(f"source: prices to {meta['last_month']}, updated on HDX {meta['prices_hdx_modified']}")
    ingest.load_bigquery(frames, meta)
    dbt_build()

    client = bigquery.Client(project=fc.PROJECT)
    raw = fc.load_series(client)
    new = new_forecasts(raw)
    history, added = add_to_history(read_history(), new)
    scores = score_history(history, raw)
    write_tables(client, {"latest": new, "history": history, "scores": scores})

    HISTORY.parent.mkdir(exist_ok=True)
    history.to_csv(HISTORY, index=False, date_format="%Y-%m-%d")
    if added:
        print(f"added {added} forecasts to the history")
    else:
        print("no new month in the source; tables rebuilt, history unchanged")
    if len(scores):
        print(f"scored forecasts: {len(scores)}, mean absolute error {np.mean(np.abs(scores.pct_error)):.1%}, "
              f"inside 80% interval {scores.in80.mean():.0%}")


if __name__ == "__main__":
    main()
