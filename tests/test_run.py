import pandas as pd

from pipeline.run import add_to_history, score_history


def make(origin, forecast=100.0):
    return pd.DataFrame({
        "unique_id": ["rice"], "origin": [pd.Timestamp(origin)], "ds": [pd.Timestamp(origin) + pd.DateOffset(months=1)],
        "horizon": [1], "model": ["Naive"], "forecast": [forecast], "lo-80": [90.0], "hi-80": [110.0],
        "lo-95": [80.0], "hi-95": [120.0], "index_per_taka": [2.0], "made_on": ["2026-12-10"],
    })


def test_history_adds_only_new_origins():
    h, added = add_to_history(pd.DataFrame(), make("2026-07-01"))
    h, added = add_to_history(h, make("2026-07-01", forecast=999))
    assert added == 0 and len(h) == 1 and h.forecast[0] == 100
    h, added = add_to_history(h, make("2026-08-01"))
    assert added == 1 and len(h) == 2


def test_scores_on_the_index_not_on_taka():
    # forecast 100 taka at 2 index points per taka = 200; actual index 210 -> 5% too low, inside the 80% band
    raw = pd.DataFrame({"unique_id": ["rice"], "ds": [pd.Timestamp("2026-08-01")], "price": [999.0],
                        "chained_index": [210.0], "is_counted": [True]})
    s = score_history(make("2026-07-01"), raw)
    assert len(s) == 1 and round(s.pct_error[0], 4) == round(200 / 210 - 1, 4) and s.in80[0]
