import plotly.graph_objects as go
import streamlit as st
from common import COLORS, ROOT, STAPLES, footer, page, query, style

page("Can you trust the forecast?")
st.markdown(
    "Every month the pipeline saves its forecasts. When WFP publishes the prices for those months, each forecast "
    "is compared with what happened. Scores use the price index, which keeps its scale from month to month."
)
s = query("select * from forecasts.scores order by unique_id, ds, horizon")

st.subheader("Live track record")
if s.empty:
    h = query("select min(made_on) as first, count(*) as n from forecasts.history")
    st.info(f"No forecast can be scored yet. The history started on {h['first'][0]} with {h.n[0]} forecasts; "
            "the first scores arrive with the next WFP upload that adds a new month.")
else:
    c1, c2, c3 = st.columns(3)
    c1.metric("Forecasts scored", f"{len(s)}")
    c2.metric("Typical error", f"{s.pct_error.abs().mean():.1%}")
    c3.metric("Inside the 80% range", f"{s.in80.mean():.0%}", help="Should be close to 80%.")
    fig = go.Figure()
    for c in STAPLES:
        d = s[(s.unique_id == c) & (s.horizon == 1)]
        if d.empty:
            continue
        fig.add_scatter(x=d.ds, y=d.chained_index, name=f"{c}, actual", mode="lines+markers",
                        line={"color": COLORS[c], "width": 2})
        fig.add_scatter(x=d.ds, y=d.forecast_index, name=f"{c}, forecast", mode="markers",
                        marker={"color": COLORS[c], "symbol": "circle-open", "size": 9},
                        error_y={"type": "data", "symmetric": False, "array": d.hi_80_index - d.forecast_index,
                                     "arrayminus": d.forecast_index - d.lo_80_index, "color": COLORS[c]})
    fig.update_yaxes(title="Index, July 2020 = 100")
    st.plotly_chart(style(fig), use_container_width=True)
    with st.expander("Scored forecasts"):
        st.dataframe(s, use_container_width=True, hide_index=True)

st.subheader("Before going live: a twelve-month backtest")
st.image(str(ROOT / "images" / "02_backtest.png"), use_container_width=True)
st.markdown(
    "Forecasts were made from each of twelve months (May 2025 to May 2026), one to three months ahead, for the "
    "four staples. No model beat a plain no-change forecast by a margin that matters: AutoETS was 0.6% better, "
    "AutoARIMA and LightGBM were worse, and the price a year earlier was the worst by far. Typical error of the "
    "no-change forecast was 1.0% one month ahead and 2.2% three months ahead, and its 80% range held the actual "
    "price 96% of the time, so the ranges are cautious. Large shocks, like the 22% rise in wheat flour over "
    "three months to December 2022, are outside what any of these models can see."
)
st.caption("WFP publishes prices about two months after the month they describe, so a forecast is best read as "
           "an estimate for months that have happened but are not published yet.")
footer()
