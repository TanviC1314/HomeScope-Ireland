"""Day 17 dashboard: Vacancy Deep-Dive."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import vacancy_analysis as va

st.set_page_config(page_title="Vacancy Deep-Dive", page_icon="🏚️", layout="wide")
st.title("🏚️ Vacancy Deep-Dive")
st.caption("LA vacancy estimates (Q4 2022–2024) · Long-term vacancies (Q4 2024) · Census 2022 vacancy reasons")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = va.national_summary(tables)
cc = va.county_comparison(tables)
nr = va.national_reasons(tables)
vt = va.vacancy_trend(tables)
snap = va.county_snapshot(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("National vacant dwellings (2024)", f"{summary['national_vacant_dwellings']:,}")
c2.metric("National vacancy rate", f"{summary['national_vacancy_rate_pct']:.2f}%")
c3.metric("Long-term vacant", f"{summary['long_term_vacant_total']:,}",
          help="Dwellings vacant > 12 months")
c4.metric("Top vacancy reason", summary["top_vacancy_reason"])

st.divider()

tab1, tab2, tab3 = st.tabs(["County ranking", "Vacancy reasons", "Trend 2022-2024"])

with tab1:
    view = st.radio("Show", ["Overall vacancy rate %", "Long-term vacancy rate %"], horizontal=True)
    col = "vacancy_rate_pct" if "Overall" in view else "long_term_rate_pct"
    fig = px.bar(
        cc.sort_values(col),
        x=col, y="county",
        orientation="h",
        color=col,
        color_continuous_scale="YlOrRd",
        title=f"{view} by county (Q4 2024)",
        labels={col: view, "county": "County"},
    )
    fig.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("Long-term vacancy as share of all vacant"):
        fig2 = px.bar(
            cc.sort_values("long_term_share_of_vacant_pct", ascending=False),
            x="county", y="long_term_share_of_vacant_pct",
            color="long_term_share_of_vacant_pct",
            color_continuous_scale="Reds",
            title="Long-term vacant as % of total vacant dwellings (2024)",
            labels={"long_term_share_of_vacant_pct": "Long-term share (%)", "county": "County"},
        )
        fig2.update_layout(height=400, coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)

with tab2:
    col_a, col_b = st.columns([2, 3])
    with col_a:
        fig3 = px.pie(
            nr, names="reason", values="share_pct",
            title="National vacancy by reason (Census 2022)",
        )
        fig3.update_traces(textinfo="percent+label")
        fig3.update_layout(showlegend=False, height=440)
        st.plotly_chart(fig3, use_container_width=True)
    with col_b:
        county_sel = st.selectbox("County detail", sorted(snap["county"].tolist()))
        reason_df = va.vacancy_reasons(tables)
        county_reasons = reason_df[reason_df["county"] == county_sel].sort_values("share_pct", ascending=True)
        fig4 = px.bar(
            county_reasons,
            x="share_pct", y="reason",
            orientation="h",
            color="share_pct",
            color_continuous_scale="Oranges",
            title=f"{county_sel}: vacancy reasons",
            labels={"share_pct": "Share (%)", "reason": ""},
        )
        fig4.update_layout(height=440, coloraxis_showscale=False)
        st.plotly_chart(fig4, use_container_width=True)

with tab3:
    county_t = st.selectbox("County trend", sorted(vt["county"].unique()), key="trend_county")
    trend = vt[vt["county"] == county_t].sort_values("year")
    fig5 = px.line(
        trend, x="year", y="vacancy_rate_pct",
        markers=True,
        title=f"{county_t}: vacancy rate Q4 2022–2024",
        labels={"year": "Year", "vacancy_rate_pct": "Vacancy rate (%)"},
    )
    fig5.update_layout(xaxis=dict(type="category"), height=360)
    st.plotly_chart(fig5, use_container_width=True)
    st.dataframe(
        trend[["year", "vacant_dwellings", "dwelling_stock", "vacancy_rate_pct", "rate_change_pp"]].round(2),
        use_container_width=True, hide_index=True,
    )
