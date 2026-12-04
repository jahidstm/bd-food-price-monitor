import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import GREY, footer, page, query, style

page("Alerts")
st.markdown(
    "**The rule.** A market is flagged when its price, compared with the national median, jumps more than 20% "
    "above where it usually sits (its median over the previous six months), and more than that commodity's "
    "largest 1% of past jumps, so that ordinary swings in vegetables are not flagged."
)
a = query("""
    select month, market, division, commodity, category, is_staple, price, month_median, jump, alert_limit
    from marts.mart_alerts where is_alert and month >= date_sub((select max(month) from marts.mart_alerts),
                                                                  interval 23 month)
""")
staples_only = st.toggle("Staples and other non-perishables only (leave out vegetables and fruits)")
if staples_only:
    a = a[a.category != "vegetables and fruits"]

last = a.month.max()
recent = a[a.month >= last - pd.DateOffset(months=2)].sort_values(["month", "jump"], ascending=[False, False])
st.subheader(f"Alerts in the last three months of data (to {last:%B %Y})")
if recent.empty:
    st.info("No alerts in the last three months of data.")
else:
    st.dataframe(recent[["month", "market", "division", "commodity", "price", "month_median", "jump", "alert_limit"]]
                 .assign(jump=lambda x: 100 * x.jump, alert_limit=lambda x: 100 * x.alert_limit),
                 use_container_width=True, hide_index=True, column_config={
                     "month": st.column_config.DateColumn("Month", format="MMM YYYY"),
                     "market": "Market", "division": "Division", "commodity": "Commodity",
                     "price": st.column_config.NumberColumn("Price, Tk", format="%.1f"),
                     "month_median": st.column_config.NumberColumn("National median, Tk", format="%.1f"),
                     "jump": st.column_config.NumberColumn("Jump, %", format="%+.0f"),
                     "alert_limit": st.column_config.NumberColumn("Limit for this commodity, %", format="%.0f"),
                 })

st.subheader("Alerts per month, last two years")
per = a.groupby("month").size()
fig = go.Figure(go.Bar(x=per.index, y=per.values, marker_color=GREY, hovertemplate="%{y} alerts"))
fig.update_xaxes(hoverformat="%B %Y")
st.plotly_chart(style(fig, 260), use_container_width=True)
st.caption("An alert is a prompt to check with the market, not proof of a problem: a single entry error can "
           "cause one. Two months in a row for the same market and commodity is a stronger signal.")
footer()
