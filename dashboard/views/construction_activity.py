"""Day 13 dashboard: Construction Activity Tracker."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import construction_activity as ca

st.set_page_config(page_title="Construction Activity", page_icon="🏗️", layout="wide")
st.title("🏗️ Construction Activity Tracker")
st.caption("Monthly commencement notices (BCMS) · Quarterly completions (DEHLG) · 2011–2026")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = ca.national_summary(tables)
nc = ca.national_commencements(tables)
ncomp = ca.national_completions(tables)
cbt = ca.completions_by_type(tables)
gap = ca.commencement_completion_gap(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Commencements (12m rolling)", f"{summary['latest_12m_commencements']:,}")
c2.metric(
    "Change vs prior 12m",
    f"{summary['commencement_change_vs_prev_year_pct']:+.1f}%"
    if summary["commencement_change_vs_prev_year_pct"] else "N/A",
)
c3.metric(f"Completions ({summary['completions_year']})", f"{summary['latest_annual_completions']:,}")
c4.metric("Apartment share of completions", f"{summary['apartment_share_pct']:.1f}%")

st.divider()

tab1, tab2, tab3 = st.tabs(["Monthly commencements", "Completions by type", "County pipeline"])

with tab1:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=nc["period"], y=nc["units"], name="Monthly units", marker_color="#93c5fd", opacity=0.5))
    fig.add_trace(go.Scatter(x=nc["period"], y=nc["rolling_12m"], name="12-month rolling sum",
                             mode="lines", line=dict(color="#2563eb", width=2)))
    fig.update_layout(
        title="National commencement units (monthly + 12m rolling, 2014–2026)",
        xaxis_title="Month", yaxis_title="Units", height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    view = st.radio("View", ["Stacked bar by type", "Apartment share trend"], horizontal=True)
    if view == "Stacked bar by type":
        melt = cbt.melt(id_vars="year", value_vars=["single_house", "scheme_house", "apartment"],
                        var_name="type", value_name="completions")
        melt["type"] = melt["type"].str.replace("_", " ").str.title()
        fig2 = px.bar(
            melt, x="year", y="completions", color="type",
            title="Annual completions by dwelling type (2011–2026)",
            labels={"completions": "Completions", "year": "Year", "type": "Type"},
            color_discrete_map={"Single House": "#2563eb", "Scheme House": "#f59e0b", "Apartment": "#10b981"},
            barmode="stack",
        )
        fig2.update_layout(height=420, xaxis=dict(type="category"))
        st.plotly_chart(fig2, use_container_width=True)
    else:
        fig3 = px.line(
            cbt, x="year", y="apartment_share_pct",
            markers=True,
            title="Apartment share of annual completions (%)",
            labels={"year": "Year", "apartment_share_pct": "Apartment share (%)"},
        )
        fig3.update_layout(height=400, xaxis=dict(type="category"))
        st.plotly_chart(fig3, use_container_width=True)

with tab3:
    latest_yr = gap["year"].max()
    latest_gap = gap[gap["year"] == latest_yr].sort_values("commencements", ascending=False)
    fig4 = px.bar(
        latest_gap.sort_values("commencements"),
        x="commencements", y="county",
        orientation="h",
        color="commencements",
        color_continuous_scale="Blues",
        title=f"County commencements ({int(latest_yr)})",
        labels={"commencements": "Units started", "county": "County"},
    )
    fig4.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig4, use_container_width=True)

    with st.expander("Commencement vs completion gap by county"):
        st.dataframe(
            latest_gap[["county", "commencements", "completions", "gap"]]
            .rename(columns={"commencements": "Started", "completions": "Completed", "gap": "Gap"}),
            use_container_width=True, hide_index=True,
        )
