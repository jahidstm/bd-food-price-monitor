# Download the WFP food price files for Bangladesh from HDX, check them, and load them to BigQuery.
# Source: https://data.humdata.org/dataset/wfp-food-prices-for-bangladesh (CC BY-IGO).
# The file links are looked up through the HDX API on every run, so a new upload is picked up.
import datetime
import io
import json
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROJECT = "bd-food-price-monitor"
HDX_API = "https://data.humdata.org/api/3/action/package_show?id=wfp-food-prices-for-bangladesh"
FILES = {"prices": "wfp_food_prices_bgd.csv", "markets": "wfp_markets_bgd.csv"}

# Columns the rest of the pipeline relies on; if HDX changes them the run stops here, not halfway.
COLUMNS = {
    "prices": {"date": "date", "admin1": "str", "admin2": "str", "market": "str", "market_id": "int",
               "latitude": "float", "longitude": "float", "category": "str", "commodity": "str",
               "commodity_id": "int", "unit": "str", "priceflag": "str", "pricetype": "str",
               "currency": "str", "price": "float", "usdprice": "float"},
    "markets": {"market_id": "int", "market": "str", "countryiso3": "str", "admin1": "str", "admin2": "str",
                "latitude": "float", "longitude": "float"},
}


def find_resources():
    """Return {name: (url, last_modified)} for the two files, from the HDX dataset page."""
    r = requests.get(HDX_API, timeout=60)
    r.raise_for_status()
    found = {}
    for res in r.json()["result"]["resources"]:
        for name, file in FILES.items():
            if res["url"].endswith(file):
                found[name] = (res["url"], res["last_modified"])
    missing = set(FILES) - set(found)
    if missing:
        raise RuntimeError(f"HDX no longer lists {missing}; check the dataset page")
    return found


def parse(text, name):
    """Read one file and check it has the expected columns and types."""
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    # Some HDX files have a second header row of HXL tags (#date, #adm1 ...); these do not, but drop it if it comes back.
    if len(df) and df.iloc[0, 0].startswith("#"):
        df = df.iloc[1:]
    want = COLUMNS[name]
    if list(df.columns) != list(want):
        raise ValueError(f"{name}: columns changed.\nexpected {list(want)}\ngot      {list(df.columns)}")
    if df.empty:
        raise ValueError(f"{name}: file is empty")
    for col, kind in want.items():
        if kind == "date":
            df[col] = pd.to_datetime(df[col], format="%Y-%m-%d").dt.date
        elif kind == "int":
            df[col] = df[col].astype("int64")
        elif kind == "float":
            df[col] = df[col].astype("float64")
    return df.reset_index(drop=True)


def download():
    """Download, check and save both files; return the frames and a small description of the source."""
    RAW.mkdir(parents=True, exist_ok=True)
    frames, meta = {}, {"downloaded_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")}
    for name, (url, modified) in find_resources().items():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        text = r.content.decode("utf-8-sig")
        frames[name] = parse(text, name)
        (RAW / FILES[name]).write_text(text, encoding="utf-8")
        meta[f"{name}_hdx_modified"] = modified
        meta[f"{name}_rows"] = len(frames[name])
    p = frames["prices"]
    meta["first_month"], meta["last_month"] = str(p.date.min()), str(p.date.max())
    meta["markets"], meta["commodities"] = int(p.market_id.nunique()), int(p.commodity_id.nunique())
    unknown = set(p.market_id) - set(frames["markets"].market_id)
    if unknown:
        raise ValueError(f"prices name markets missing from the markets file: {sorted(unknown)}")
    (RAW / "source_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return frames, meta


def load_bigquery(frames, meta):
    """Replace raw.prices, raw.markets and raw.source_meta (load jobs, so the sandbox needs no DML)."""
    from google.cloud import bigquery

    client = bigquery.Client(project=PROJECT)
    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    tables = dict(frames, source_meta=pd.DataFrame([meta]))
    for name, df in tables.items():
        client.load_table_from_dataframe(df, f"{PROJECT}.raw.{name}", job_config=config).result()
        n = client.get_table(f"{PROJECT}.raw.{name}").num_rows
        assert n == len(df), f"raw.{name}: loaded {n} rows, expected {len(df)}"
        print(f"raw.{name}: {n:,} rows")


if __name__ == "__main__":
    frames, meta = download()
    print(json.dumps(meta, indent=2))
    load_bigquery(frames, meta)
