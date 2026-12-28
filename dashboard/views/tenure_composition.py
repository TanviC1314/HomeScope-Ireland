"""Day 10 dashboard: Tenure & Housing Stock Composition."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from src.database.repository import load_tables
from src.indicators import tenure_composition as tc

st.set_page_config(page_title="Tenure Composition", page_icon="🏠", layout="wide")
st.title("🏠 Tenure & Housing Stock Composition")
st.caption("Census 2022 • CSO")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = tc.national_summary(tables)
nat = tc.tenure_national(tables)
rp = tc.renting_pressure(tables)
sc = tc.stock_change(tables)

# --- KPI row ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Owner-occupied", f"{summary['owner_occupied_pct']}%")
c2.metric("Private + Social Rented", f"{summary['rented_pct']}%")
c3.metric("Social rented", f"{summary['social_rented_pct']}%")
c4.metric("Stock growth 2016→2022", f"+{summary['stock_change_pct']}%")

st.divider()

tab1, tab2, tab3 = st.tabs(["National tenure breakdown", "County renting pressure", "Housing stock change"])

with tab1:
    col_a, col_b = st.columns([3, 2])
    with col_a:
        fig = px.bar(
            nat.sort_values("households"),
            x="households", y="tenure_type", color="group",
            orientation="h",
            labels={"households": "Households", "tenure_type": "Tenure type", "group": "Group"},
            title="Households by tenure type (Census 2022)",
            color_discrete_map={
                "Owner-occupied": "#2563eb",
                "Rented": "#f59e0b",
                "Other": "#6b7280",
            },
        )
        fig.update_layout(height=360, legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)
    with col_b:
        group_df = nat.groupby("group").agg(
            households=("households", "sum"),
            pct=("pct_of_total", "sum"),
        ).reset_index().sort_values("pct", ascending=False)
        fig2 = px.pie(
            group_df, names="group", values="pct",
            title="Tenure group share (%)",
            color="group",
            color_discrete_map={"Owner-occupied": "#2563eb", "Rented": "#f59e0b", "Other": "#6b7280"},
        )
        fig2.update_traces(textinfo="percent+label")
        fig2.update_layout(showlegend=False, height=360)
        st.plotly_chart(fig2, use_container_width=True)

with tab2:
    view = st.radio("View", ["Total rented %", "Owner-occupied %"], horizontal=True)
    col = "total_rented_pct" if "rented" in view else "owner_pct"
    fig3 = px.bar(
        rp.sort_values(col, ascending=True),
        x=col, y="county",
        orientation="h",
        color=col,
        color_continuous_scale="RdYlBu_r" if col == "total_rented_pct" else "RdYlBu",
        title=f"{view} by county (Census 2022)",
        labels={col: view, "county": "County"},
    )
    fig3.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig3, use_container_width=True)

    with st.expander("Private vs social rented detail"):
        st.dataframe(
            rp[["county", "owner_pct", "private_rented_pct", "social_rented_pct", "total_rented_pct"]]
            .rename(columns={
                "owner_pct": "Owner %",
                "private_rented_pct": "Private rented %",
                "social_rented_pct": "Social rented %",
                "total_rented_pct": "Total rented %",
            }),
            use_container_width=True,
            hide_index=True,
        )

with tab3:
    sub = st.radio("Metric", ["Stock growth %", "Vacancy rate change (pp)"], horizontal=True, key="sc_metric")
    if sub == "Stock growth %":
        y_col, title = "change_pct", "Housing stock growth 2016–2022 (%)"
        clr = "Blues"
    else:
        y_col, title = "vacancy_change_pp", "Vacancy rate change 2016–2022 (percentage points)"
        clr = "RdBu_r"
    fig4 = px.bar(
        sc.sort_values(y_col),
        x=y_col, y="county",
        orientation="h",
        color=y_col,
        color_continuous_scale=clr,
        title=title,
        labels={y_col: "Value", "county": "County"},
    )
    fig4.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig4, use_container_width=True)

    with st.expander("Full stock change table"):
        st.dataframe(
            sc[["county", "stock_2016", "stock_2022", "change_pct",
                "vacancy_rate_2016", "vacancy_rate_2022", "vacancy_change_pp"]]
            .rename(columns={
                "stock_2016": "Stock 2016",
                "stock_2022": "Stock 2022",
                "change_pct": "Growth %",
                "vacancy_rate_2016": "Vacancy 2016 %",
                "vacancy_rate_2022": "Vacancy 2022 %",
                "vacancy_change_pp": "Vacancy Δ pp",
            })
            .round(2),
            use_container_width=True,
            hide_index=True,
        )
