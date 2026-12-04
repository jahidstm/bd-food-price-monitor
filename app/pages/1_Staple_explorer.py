import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import COLORS, GREY, STAPLES, footer, page, query, style, unit_label

page("Staple explorer")
divisions = query("select distinct division from marts.mart_staple_division order by 1").division.tolist()
c1, c2 = st.columns(2)
staple = c1.selectbox("Staple", STAPLES)
area = c2.selectbox("Area", ["Bangladesh"] + divisions)
colour, unit = COLORS[staple], unit_label(staple)

if area == "Bangladesh":
    d = query(f"""
        select month, markets, matched_markets, median_price, price, is_counted from marts.mart_staple_monthly
        where commodity = '{staple}' and segment = 'local markets' order by month
    """)
    f = query(f"select * from forecasts.latest where unique_id = '{staple}' order by ds")
    shown = d[d.is_counted]
    last = shown.iloc[-1]
    fig = go.Figure()
    x = [last.month, *f.ds]
    for lo, hi, op, name in [("lo_95", "hi_95", 0.12, "95% range"), ("lo_80", "hi_80", 0.25, "80% range")]:
        fig.add_scatter(x=x + x[::-1], y=[last.price, *f[hi], *f[lo][::-1], last.price], fill="toself", mode="lines",
                        fillcolor=colour, opacity=op, line={"width": 0}, name=name, hoverinfo="skip")
    fig.add_scatter(x=shown.month, y=shown.price, name="Price", mode="lines", line={"color": colour, "width": 2},
                    hovertemplate="Tk %{y:.1f}")
    fig.add_scatter(x=x, y=[last.price, *f.forecast], name="Forecast", mode="lines",
                    line={"color": colour, "width": 2, "dash": "dash"}, hovertemplate="Tk %{y:.1f}")
    fig.update_yaxes(title=f"Taka per {unit}")
    fig.update_xaxes(hoverformat="%B %Y", range=[shown.month.min(), f.ds.max() + pd.DateOffset(days=20)])
    st.subheader(f"{staple}, national price and the next three months")
    st.plotly_chart(style(fig), use_container_width=True)
    gaps = d[~d.is_counted]
    if len(gaps):
        st.caption("Months left out because too few markets reported (fewer than six, or fewer than six "
                   "matching the month before): " + ", ".join(f"{m:%b %Y}" for m in gaps.month) + ".")
    bars = d.rename(columns={"markets": "Markets reporting"})
else:
    d = query(f"""
        select month, markets, median_price from marts.mart_staple_division
        where commodity = '{staple}' and division = '{area}' order by month
    """)
    fig = go.Figure()
    fig.add_scatter(x=d.month, y=d.median_price, name="Median price", mode="lines+markers",
                    line={"color": colour, "width": 2}, marker={"size": 5}, hovertemplate="Tk %{y:.1f}")
    fig.update_yaxes(title=f"Taka per {unit}")
    fig.update_xaxes(hoverformat="%B %Y")
    st.subheader(f"{staple} in {area} division, median across markets")
    st.plotly_chart(style(fig), use_container_width=True)
    st.caption("A division has 3 to 10 markets in a typical month, so this is a plain median with no "
               "forecast. Check the number of markets below before reading a single month.")
    bars = d.rename(columns={"markets": "Markets reporting"})

st.subheader("Markets behind each month")
fb = go.Figure(go.Bar(x=bars.month, y=bars["Markets reporting"], marker_color=GREY, hovertemplate="%{y}"))
fb.update_xaxes(hoverformat="%B %Y")
st.plotly_chart(style(fb, 220), use_container_width=True)

if area == "Bangladesh":
    with st.expander("The long view, 2004 to June 2020"):
        old = query(f"""
            select month, markets, median_price from marts.mart_staple_monthly
            where commodity = '{staple}' and segment = 'division series' order by month
        """)
        fo = go.Figure(go.Scatter(x=old.month, y=old.median_price, mode="lines", line={"color": GREY, "width": 2},
                                  hovertemplate="Tk %{y:.1f}"))
        fo.update_yaxes(title=f"Taka per {unit}")
        st.plotly_chart(style(fo, 280), use_container_width=True)
        st.caption("Median of the six division series and Dhaka. These markets stop in mid 2020 and a different "
                   "set starts, so the two periods are not joined.")
with st.expander("Data"):
    st.dataframe(d, use_container_width=True, hide_index=True)
footer()
