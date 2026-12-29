"""Day 15 dashboard: Population vs Housing Supply."""
import streamlit as st
import plotly.express as px

from src.database.repository import load_tables
from src.indicators import population_housing as ph

st.set_page_config(page_title="Population vs Housing Supply", page_icon="👥", layout="wide")
st.title("👥 Population vs Housing Supply")
st.caption("County population growth vs dwelling completions · CSO population estimates · 2017–2026")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = ph.national_summary(tables)
hsi = ph.housing_stress_index(tables)
pt = ph.population_trend(tables)
svd = ph.supply_vs_demand(tables)
nat_pop = ph.national_population(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("National population (2026)", f"{summary['national_population']:,}")
c2.metric("Fastest growing county", summary["fastest_growing_county"])
c3.metric("Highest housing stress county", summary["highest_stress_county"])
c4.metric("Avg completions per 1,000 new residents", f"{summary['avg_completions_per_1000_new']:,}")

st.divider()

tab1, tab2, tab3 = st.tabs(["Housing stress index", "Population trend", "Supply vs demand"])

with tab1:
    fig = px.bar(
        hsi.sort_values("stress_score"),
        x="stress_score", y="county",
        orientation="h",
        color="stress_score",
        color_continuous_scale="YlOrRd",
        title="County housing stress index (high growth + low supply = highest stress)",
        labels={"stress_score": "Stress score (0-100)", "county": "County"},
        hover_data={"population_growth_pct": ":.2f", "completions_per_1000_pop": ":.1f"},
    )
    fig.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        "Stress score = normalised (population growth − completions per 1,000 residents). "
        "100 = most stressed (high growth, very low supply)."
    )

with tab2:
    county_sel = st.selectbox("County", sorted(pt["county"].unique()), index=0)
    trend = pt[pt["county"] == county_sel].sort_values("year")
    fig2 = px.line(
        trend, x="year", y="population",
        markers=True,
        title=f"{county_sel}: population 2017–2026",
        labels={"year": "Year", "population": "Population"},
    )
    fig2.update_layout(height=360, xaxis=dict(type="category"))
    st.plotly_chart(fig2, use_container_width=True)

    with st.expander("National Census long-run trend"):
        fig3 = px.line(
            nat_pop, x="year", y="population",
            markers=True,
            title="National population (Census, 1971-2022)",
            labels={"year": "Census year", "population": "Population"},
        )
        fig3.update_layout(xaxis=dict(type="category"), height=360)
        st.plotly_chart(fig3, use_container_width=True)

with tab3:
    latest_yr = svd["year"].max()
    latest_svd = svd[svd["year"] == latest_yr].sort_values("completions_per_1000_new", ascending=False)
    fig4 = px.scatter(
        latest_svd.dropna(subset=["completions_per_1000_new"]),
        x="pop_growth", y="completions",
        size="completions_per_1000_new",
        color="completions_per_1000_new",
        text="county",
        color_continuous_scale="RdYlGn",
        title=f"Population growth vs completions ({int(latest_yr)})",
        labels={"pop_growth": "Population growth", "completions": "Completions",
                "completions_per_1000_new": "Per 1,000 new residents"},
    )
    fig4.update_traces(textposition="top center")
    fig4.update_layout(height=500, coloraxis_showscale=True)
    st.plotly_chart(fig4, use_container_width=True)
