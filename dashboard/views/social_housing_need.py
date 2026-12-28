"""Day 11 dashboard: Social Housing Need Tracker."""
import streamlit as st
import plotly.express as px

from src.database.repository import load_tables
from src.indicators import social_housing_need as shn

st.set_page_config(page_title="Social Housing Need", page_icon="🏠", layout="wide")
st.title("🏠 Social Housing Need Tracker")
st.caption("Households with children on social housing waiting list · DHPLG · 2016–2024")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = shn.national_summary(tables)
nat = shn.national_trend(tables)
ranking = shn.county_ranking(tables)
ca = shn.change_analysis(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("National total (2024)", f"{summary['latest_national_total']:,}")
c2.metric("Change since 2016", f"{summary['change_since_2016_pct']:+.1f}%")
c3.metric("Highest county", summary["highest_county"])
c4.metric("Counties improved since 2016", f"{summary['n_counties_improved_since_2016']}/26")

st.divider()

tab1, tab2, tab3 = st.tabs(["National trend", "County ranking", "Change analysis"])

with tab1:
    fig = px.bar(
        nat,
        x="year", y="total_households",
        title="National social housing need: households with children (2016–2024)",
        labels={"year": "Year", "total_households": "Households with children in need"},
        text="total_households",
    )
    fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
    fig.update_layout(height=440, xaxis=dict(type="category"))
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        "⚠️ Data gap: 2018 and 2019 are not available in the DHPLG dataset. "
        "2020 saw a large reduction partly due to assessment methodology changes."
    )

with tab2:
    view = st.radio("Sort by", ["Households in need", "Need per 1,000 households"], horizontal=True)
    sort_col = "households_in_need" if "Households" in view else "need_per_1000_hh"
    fig2 = px.bar(
        ranking.sort_values(sort_col),
        x=sort_col, y="county",
        orientation="h",
        color=sort_col,
        color_continuous_scale="Reds",
        title=f"County ranking: {view} (2024)",
        labels={sort_col: view, "county": "County"},
    )
    fig2.update_layout(height=600, coloraxis_showscale=False)
    st.plotly_chart(fig2, use_container_width=True)

with tab3:
    county_sel = st.selectbox(
        "Select county for trend",
        options=sorted(ca["county"].tolist()),
        index=sorted(ca["county"].tolist()).index("Dublin"),
    )
    trend_df = shn.county_trend(tables, county_sel)
    fig3 = px.line(
        trend_df,
        x="year", y="households_in_need",
        markers=True,
        title=f"{county_sel}: social housing need trend",
        labels={"year": "Year", "households_in_need": "Households with children in need"},
    )
    fig3.update_layout(xaxis=dict(type="category"), height=380)
    st.plotly_chart(fig3, use_container_width=True)

    st.subheader("All counties: change from peak")
    fig4 = px.bar(
        ca.sort_values("change_from_peak_pct"),
        x="change_from_peak_pct", y="county",
        orientation="h",
        color="change_from_peak_pct",
        color_continuous_scale="RdYlGn",
        title="Change from peak need year to 2024 (%)",
        labels={"change_from_peak_pct": "Change from peak (%)", "county": "County"},
    )
    fig4.update_layout(height=600, coloraxis_showscale=False)
    st.plotly_chart(fig4, use_container_width=True)
