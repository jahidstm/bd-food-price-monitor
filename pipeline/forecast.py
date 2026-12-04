# Forecast the national price of the four staples one to three months ahead.
# Models work on the log of the price, so intervals stay positive and changes are in percent.
import warnings

import numpy as np
import pandas as pd

PROJECT = "bd-food-price-monitor"
H = 3
LEVELS = [80, 95]
# Chosen by the backtest in notebooks/02_forecast.ipynb: no model beat a no-change forecast by 5% (decision 16).
MODEL = "Naive"


def load_series(client):
    """National staple prices from July 2020 (mart_staple_monthly), one row per staple and month."""
    sql = """
        select commodity as unique_id, month as ds, price, chained_index, is_counted
        from marts.mart_staple_monthly
        where segment = 'local markets'
        order by 1, 2
    """
    df = client.query(sql).to_dataframe()
    df["ds"] = pd.to_datetime(df["ds"])
    return df


def fill_gaps(df):
    """Monthly series from the first to the last counted month of each staple.

    A month that is missing or not counted (decision 5) is filled by straight-line interpolation of the log
    price and flagged, so it can be used to fit the models but is never scored (decision 8).
    """
    out = []
    for uid, g in df[df["is_counted"]].groupby("unique_id"):
        months = pd.date_range(g["ds"].min(), g["ds"].max(), freq="MS")
        s = g.set_index("ds")["price"].reindex(months)
        y = np.log(s).interpolate()
        out.append(pd.DataFrame({"unique_id": uid, "ds": months, "y": y.values, "filled": s.isna().values}))
    return pd.concat(out, ignore_index=True)


def stats_models():
    from statsforecast.models import AutoARIMA, AutoETS, Naive, SeasonalNaive

    return [SeasonalNaive(season_length=12), Naive(), AutoETS(season_length=12), AutoARIMA(season_length=12)]


def lgbm_model():
    """One LightGBM model over all four staples, on month-to-month changes of the log price."""
    import lightgbm as lgb
    from mlforecast import MLForecast
    from mlforecast.lag_transforms import RollingMean
    from mlforecast.target_transforms import Differences

    model = lgb.LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=7, min_child_samples=10,
                              random_state=1, verbosity=-1)
    return MLForecast(models={"LightGBM": model}, freq="MS", lags=[1, 2, 3, 12],
                      lag_transforms={1: [RollingMean(window_size=3)]}, date_features=["month"],
                      target_transforms=[Differences([1])])


def backtest(series, n_windows=12):
    """Rolling-origin backtest: forecasts from each of the last n_windows origins, 1 to H months ahead.

    Returns one row per staple, origin and target month, prices in taka, filled months removed.
    """
    from mlforecast.utils import PredictionIntervals
    from statsforecast import StatsForecast

    data = series[["unique_id", "ds", "y"]]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sf = StatsForecast(models=stats_models(), freq="MS")
        cv = sf.cross_validation(df=data, h=H, n_windows=n_windows, step_size=1, level=LEVELS)
        ml = lgbm_model().cross_validation(df=data, h=H, n_windows=n_windows, step_size=1, level=LEVELS,
                                           prediction_intervals=PredictionIntervals(n_windows=3, h=H))
    cv = cv.merge(ml.drop(columns="y"), on=["unique_id", "ds", "cutoff"])
    cv = cv.merge(series[["unique_id", "ds", "filled"]], on=["unique_id", "ds"])
    cv = cv[~cv["filled"]].drop(columns="filled")
    cv["horizon"] = (cv["ds"].dt.year - cv["cutoff"].dt.year) * 12 + cv["ds"].dt.month - cv["cutoff"].dt.month
    value_cols = [c for c in cv.columns if c not in ("unique_id", "ds", "cutoff", "horizon")]
    cv[value_cols] = np.exp(cv[value_cols])
    return cv


def score(cv, series, models):
    """MASE, sMAPE and interval coverage by model and horizon.

    MASE is scaled by the in-sample error of a one-month no-change forecast, the natural benchmark for prices,
    so a value below 1 means better than that benchmark is in its own training data.
    """
    rows = []
    for (uid, cutoff), g in cv.groupby(["unique_id", "cutoff"]):
        train = np.exp(series[(series.unique_id == uid) & (series.ds <= cutoff)].set_index("ds")["y"])
        scale = np.mean(np.abs(np.diff(train.values)))
        for m in models:
            err = g[m] - g["y"]
            rows.append(pd.DataFrame({
                "unique_id": uid, "model": m, "horizon": g["horizon"].values,
                "ase": np.abs(err.values) / scale,
                "sape": 200 * np.abs(err.values) / (np.abs(g[m].values) + np.abs(g["y"].values)),
                "in80": g["y"].between(g[f"{m}-lo-80"], g[f"{m}-hi-80"]).values,
                "in95": g["y"].between(g[f"{m}-lo-95"], g[f"{m}-hi-95"]).values,
            }))
    s = pd.concat(rows)
    return s.groupby(["model", "horizon"]).agg(MASE=("ase", "mean"), sMAPE=("sape", "mean"),
                                               cover80=("in80", "mean"), cover95=("in95", "mean"))


def forecast(series, model=MODEL):
    """Forecast each staple H months past its last month, in taka, with 80% and 95% intervals."""
    from statsforecast import StatsForecast

    chosen = [m for m in stats_models() if str(m) == model]
    sf = StatsForecast(models=chosen, freq="MS")
    fc = sf.forecast(df=series[["unique_id", "ds", "y"]], h=H, level=LEVELS)
    cols = [c for c in fc.columns if c.startswith(model)]
    fc[cols] = np.exp(fc[cols])
    fc.columns = [c.replace(model, "forecast").replace("forecast-", "") for c in fc.columns]
    last = series.groupby("unique_id")["ds"].max().rename("origin")
    return fc.join(last, on="unique_id").assign(model=model)
