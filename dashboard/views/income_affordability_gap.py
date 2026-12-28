"""Day 12 dashboard: Income & Affordability Gap."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import income_affordability_gap as iag

st.set_page_config(page_title="Income & Affordability Gap", page_icon="💶", layout="wide")
st.title("💶 Income & Affordability Gap")
st.caption("Household disposable income vs rents & property prices · CSO / RTB / CSO-RPPI")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = iag.national_summary(tables)
inc = iag.income_trend(tables)
pii = iag.price_income_index(tables)
gap = iag.county_affordability_gap(tables)
rir = iag.rent_income_ratio(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Disposable income/person (2024)", f"€{summary['national_disposable_income_per_person']:,.0f}")
c2.metric("Income growth since 2016", f"+{summary['income_change_since_2016_pct']:.1f}%")
c3.metric("RPPI vs income index (2024)", f"{summary['rppi_vs_income_ratio_latest']:.2f}×",
          help="How much faster property prices have grown than income since 2016 (2016=1.0)")
c4.metric("Dublin rent-to-income ratio", f"{summary['highest_rent_income_ratio']:.2f}",
          help="Annual rent as a fraction of estimated household disposable income")

st.divider()

tab1, tab2, tab3 = st.tabs(["Income trend", "RPPI vs income", "County rent burden"])

with tab1:
    fig = px.line(
        inc,
        x="year", y="disposable_income_per_person",
        markers=True,
        title="National disposable income per person (€, 2000–2024)",
        labels={"year": "Year", "disposable_income_per_person": "€ per person"},
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(
        x=pii["year"], y=pii["rppi_index_2016"],
        name="Residential Property Price Index",
        mode="lines+markers",
        line=dict(color="#ef4444"),
    ))
    fig2.add_trace(go.Scatter(
        x=pii["year"], y=pii["income_index_2016"],
        name="Disposable income per person",
        mode="lines+markers",
        line=dict(color="#2563eb"),
    ))
    fig2.add_hline(y=100, line_dash="dot", line_color="#6b7280", annotation_text="2016 baseline")
    fig2.update_layout(
        title="Property prices vs household income (2016 = 100)",
        xaxis_title="Year",
        yaxis_title="Index (2016=100)",
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig2, use_container_width=True)
    st.caption(
        "Property prices have grown faster than disposable income since 2016, "
        f"reaching {summary['rppi_vs_income_ratio_latest']:.2f}× the income index by 2024."
    )

with tab3:
    view = st.radio("Show", ["Rent-to-income ratio", "Average monthly rent (€)"], horizontal=True)
    col = "rent_income_ratio" if "ratio" in view else "avg_monthly_rent"
    fig3 = px.bar(
        gap.sort_values(col),
        x=col, y="county",
        orientation="h",
        color=col,
        color_continuous_scale="YlOrRd",
        title=f"{view} by county ({gap.attrs['year']})",
        labels={col: view, "county": "County"},
    )
    fig3.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig3, use_container_width=True)

    with st.expander("County trend for selected county"):
        county_sel = st.selectbox("County", sorted(gap["county"].tolist()), index=gap["county"].tolist().index("Dublin"))
        trend = rir[rir["county"] == county_sel].sort_values("year")
        fig4 = px.line(
            trend, x="year", y="rent_income_ratio",
            markers=True,
            title=f"{county_sel}: rent-to-income ratio trend",
            labels={"year": "Year", "rent_income_ratio": "Ratio"},
        )
        fig4.update_layout(xaxis=dict(type="category"), height=350)
        st.plotly_chart(fig4, use_container_width=True)
