import plotly.graph_objects as go
import streamlit as st
from common import COLORS, STAPLES, footer, page, query, style, unit_label

page("Bangladesh Food Price Monitor")
st.markdown(
    "What four staple foods cost across Bangladesh now, how fast prices are moving, and where they are likely "
    "to be over the next three months. Built from WFP market prices, refreshed every month."
)

latest = query("""
    select commodity, month, markets, price, change_on_year
    from marts.mart_staple_monthly
    where is_counted
    qualify month = max(month) over (partition by commodity)
""").set_index("commodity")
nxt = query("select unique_id as commodity, ds, forecast, lo_80, hi_80 from forecasts.latest where horizon = 1"
            ).set_index("commodity")

cols = st.columns(4)
for col, c in zip(cols, STAPLES):
    r, f = latest.loc[c], nxt.loc[c]
    with col, st.container(border=True):
        st.metric(f"{c}, per {unit_label(c)}", f"Tk {r.price:,.1f}", f"{r.change_on_year:+.1%} on the year",
                  delta_color="inverse")
        st.caption(f"{r.month:%B %Y}, {r.markets} markets")
        st.caption(f"{f.ds:%B %Y} forecast: Tk {f.forecast:,.1f} (80% range {f.lo_80:,.1f} to {f.hi_80:,.1f})")

st.subheader("Prices since July 2020")
st.caption("Index, July 2020 = 100: the average change in markets that report in two months running.")
idx = query("""
    select commodity, month, chained_index from marts.mart_staple_monthly
    where is_counted order by commodity, month
""")
fig = go.Figure()
for c in STAPLES:
    d = idx[idx.commodity == c]
    fig.add_scatter(x=d.month, y=d.chained_index, name=c, mode="lines", line={"color": COLORS[c], "width": 2},
                    hovertemplate="%{y:.1f}")
# end labels, pushed apart when two lines finish close together
ends = idx.groupby("commodity").last().sort_values("chained_index")
prev_y, shift = None, 0
for c, r in ends.iterrows():
    shift = shift + 14 if prev_y is not None and r.chained_index - prev_y < 8 else 0
    prev_y = r.chained_index
    fig.add_annotation(x=r.month, y=r.chained_index, text=f"{c} {r.chained_index:.0f}", showarrow=False,
                       xanchor="left", xshift=6, yshift=shift, font={"size": 11})
fig.add_hline(y=100, line={"color": "#b0b6bf", "width": 1, "dash": "dot"})
fig.update_xaxes(hoverformat="%B %Y")
style(fig, 420).update_layout(margin={"r": 150})
st.plotly_chart(fig, use_container_width=True)

st.markdown(
    "**How to read this.** The price in taka is the index scaled to the median market price of the latest month, "
    "so it is what a typical market charges now. The forecast is a no-change forecast with a range: in a "
    "twelve-month test, no model, from ETS and ARIMA to LightGBM, beat it. See *Can you trust the forecast?*"
)
with st.expander("Data behind the tiles"):
    st.dataframe(latest.join(nxt, rsuffix="_forecast"), use_container_width=True)
footer()
