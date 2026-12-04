import plotly.express as px
import streamlit as st
from common import footer, page, query, unit_label

page("Markets")
m = query("""
    select market, division, district, latitude, longitude, is_camp_area, commodity, category, month, price,
           national_median, national_markets, vs_national, vs_own_past
    from marts.mart_market_latest where is_current
""")
options = sorted(m.commodity.unique())
commodity = st.selectbox("Commodity", options, index=options.index("Rice (coarse)"))
d = m[m.commodity == commodity].sort_values("vs_national", ascending=False)
unit = unit_label(commodity)
st.caption(f"Each market's latest price for {commodity.lower()} against the national median in the same month. "
           f"{len(d)} markets reported in the last three months of data.")

# Diverging: blue cheaper, grey at the national median, red dearer; capped at 30% so one market cannot wash out.
d = d.assign(vs=d.vs_national.clip(-0.3, 0.3), vs_pct=(100 * d.vs_national).round(1),
             own_pct=(100 * d.vs_own_past).round(1))
fig = px.scatter_map(
    d, lat="latitude", lon="longitude", color="vs", range_color=(-0.3, 0.3),
    color_continuous_scale=[(0, "#257de0"), (0.5, "#efefef"), (1, "#ec4647")],
    hover_name="market", center={"lat": 23.7, "lon": 90.35}, zoom=5.6, height=560, map_style="carto-positron",
    hover_data={"vs": False, "latitude": False, "longitude": False, "price": ":.1f", "vs_pct": True,
                "own_pct": True, "month": "|%b %Y"},
    labels={"price": f"Taka per {unit}", "vs_pct": "vs national median, %", "own_pct": "vs own past year, %",
            "month": "Month"},
)
fig.update_traces(marker={"size": 12, "opacity": 0.9})
fig.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0}, coloraxis_colorbar={
    "title": "vs national", "tickvals": [-0.3, -0.15, 0, 0.15, 0.3], "ticktext": ["-30%", "-15%", "0", "+15%", "+30%"]})
st.plotly_chart(fig, use_container_width=True)

st.subheader("Latest prices")
table = d[["market", "division", "month", "price", "national_median", "vs_pct", "own_pct", "is_camp_area"]]
st.dataframe(table, use_container_width=True, hide_index=True, column_config={
    "market": "Market", "division": "Division",
    "month": st.column_config.DateColumn("Month", format="MMM YYYY"),
    "price": st.column_config.NumberColumn(f"Price, Tk per {unit}", format="%.1f"),
    "national_median": st.column_config.NumberColumn("National median", format="%.1f"),
    "vs_pct": st.column_config.NumberColumn("vs national, %", format="%+.1f"),
    "own_pct": st.column_config.NumberColumn("vs own past year, %", format="%+.1f"),
    "is_camp_area": st.column_config.CheckboxColumn("Cox's Bazar response area"),
})
footer()
