# Shared pieces for every page: the BigQuery connection, cached queries, colours and the footer.
from pathlib import Path

import pandas as pd
import streamlit as st
from google.cloud import bigquery

PROJECT = "bd-food-price-monitor"
ROOT = Path(__file__).resolve().parents[1]
STAPLES = ["Rice (coarse)", "Wheat flour", "Lentils (masur)", "Oil (palm)"]
# Categorical colours checked for colour-blind separation; navy is kept for text and the side bar.
COLORS = dict(zip(STAPLES, ["#257de0", "#f47230", "#00b894", "#f2a600"]))
NAVY, GREY, LIGHT_GREY = "#1E2A44", "#666666", "#e3e6eb"


@st.cache_resource
def client():
    """Read-only service account on Streamlit Cloud; the local gcloud sign-in elsewhere."""
    try:
        info = dict(st.secrets["gcp_service_account"])
    except (FileNotFoundError, KeyError):
        info = None
    if info:
        from google.oauth2 import service_account

        creds = service_account.Credentials.from_service_account_info(info)
        return bigquery.Client(project=PROJECT, credentials=creds)
    return bigquery.Client(project=PROJECT)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def query(sql):
    df = client().query(sql).to_dataframe(create_bqstorage_client=False)
    for c in ("month", "ds", "origin"):
        if c in df:
            df[c] = pd.to_datetime(df[c])
    return df


def unit_label(commodity):
    return "litre" if commodity.startswith("Oil") else "kg"


def page(title):
    st.set_page_config(page_title=f"{title} · Bangladesh Food Price Monitor", layout="wide")
    st.title(title)


def style(fig, height=380):
    """Quiet axes and grid, hover on, legend above the plot."""
    fig.update_layout(height=height, margin={"l": 10, "r": 10, "t": 30, "b": 10}, plot_bgcolor="white",
                      font={"color": NAVY}, hovermode="x unified",
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0, "title": None})
    fig.update_xaxes(showgrid=False, linecolor=LIGHT_GREY, title=None)
    fig.update_yaxes(gridcolor=LIGHT_GREY, zeroline=False)
    return fig


def footer():
    m = query("select max(month) as month from marts.mart_commodity_monthly")
    r = query("select max(made_on) as made_on from forecasts.latest")
    st.divider()
    st.caption(
        f"Prices to {m.month[0]:%B %Y} · pipeline last run {r.made_on[0]} · "
        "Source: World Food Programme, Bangladesh food prices, via the Humanitarian Data Exchange "
        "([CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/)). Not endorsed by WFP. · "
        "[Code and method](https://github.com/jahidstm/bd-food-price-monitor)"
    )
