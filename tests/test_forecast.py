import numpy as np
import pandas as pd

from pipeline.forecast import fill_gaps, forecast


def test_fill_gaps_interpolates_log_price_and_flags_it():
    df = pd.DataFrame({
        "unique_id": "rice",
        "ds": pd.to_datetime(["2024-01-01", "2024-02-01", "2024-03-01", "2024-04-01"]),
        "price": [40.0, None, 99.0, 90.0],
        "is_counted": [True, False, True, True],
    })
    s = fill_gaps(df)
    assert len(s) == 4 and s.filled.tolist() == [False, True, False, False]
    assert np.isclose(np.exp(s.y[1]), np.sqrt(40 * 99))  # halfway on the log scale


def test_forecast_gives_three_months_with_ordered_intervals():
    months = pd.date_range("2022-01-01", periods=30, freq="MS")
    y = np.log(50 + np.arange(30) % 5)
    series = pd.DataFrame({"unique_id": "rice", "ds": months, "y": y, "filled": False})
    fc = forecast(series)
    assert len(fc) == 3 and fc.ds.min() == pd.Timestamp("2024-07-01")
    assert (fc["lo-95"] <= fc["lo-80"]).all() and (fc["lo-80"] <= fc["forecast"]).all()
    assert (fc["forecast"] <= fc["hi-80"]).all() and (fc["hi-80"] <= fc["hi-95"]).all()
