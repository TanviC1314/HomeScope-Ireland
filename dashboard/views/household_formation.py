"""Day 19 dashboard: Household Formation & Size Trends."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import household_formation as hf

st.set_page_config(page_title="Household Formation", page_icon="👨‍👩‍👧", layout="wide")
st.title("👨‍👩‍👧 Household Formation & Size Trends")
st.caption(
    "Census 1971–2022 · Smaller households = more dwellings needed to house the same population"
)

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = hf.national_summary(tables)
nat = hf.national_hh_trend(tables)
hvp = hf.hh_vs_population(tables)
sdr = hf.size_decline_rate(tables)
imp = hf.implied_demand(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg household size (2022)", f"{summary['latest_avg_household_size']:.2f} persons")
c2.metric("Decline since 1971", f"−{summary['size_decline_since_1971']:.2f} persons/HH",
          delta_color="inverse")
c3.metric("Total households (2022)", f"{summary['total_households_2022']:,}")
c4.metric("Extra HH from size decline",
          f"≈{summary['additional_hh_due_to_size_decline']:,}",
          help="Dwellings needed in 2022 that wouldn't be if 1971 avg size still held")

st.divider()

tab1, tab2, tab3 = st.tabs(["Household size decline", "HH vs population growth", "County comparison"])

with tab1:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=nat["census_year"], y=nat["avg_household_size"],
        mode="lines+markers",
        name="Avg household size",
        line=dict(color="#2563eb", width=2.5),
        yaxis="y",
    ))
    fig.add_trace(go.Bar(
        x=nat["census_year"], y=nat["households"],
        name="Total households",
        marker_color="#93c5fd", opacity=0.5,
        yaxis="y2",
    ))
    fig.update_layout(
        title="National avg household size vs total households (1971–2022)",
        yaxis=dict(title="Avg persons per household", range=[2, 4.5]),
        yaxis2=dict(title="Total households", overlaying="y", side="right"),
        xaxis=dict(type="category"),
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("Implied demand from household size decline"):
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=imp["census_year"], y=imp["actual_hh"],
            name="Actual households", mode="lines+markers", line=dict(color="#2563eb"),
        ))
        fig2.add_trace(go.Scatter(
            x=imp["census_year"], y=imp["hh_at_1971_size"],
            name="If 1971 avg size held", mode="lines+markers",
            line=dict(color="#6b7280", dash="dot"),
        ))
        fig2.add_traces([go.Scatter(
            x=list(imp["census_year"]) + list(imp["census_year"])[::-1],
            y=list(imp["actual_hh"]) + list(imp["hh_at_1971_size"])[::-1],
            fill="toself", fillcolor="rgba(37,99,235,0.1)",
            line=dict(width=0), showlegend=False,
        )])
        fig2.update_layout(
            title="Extra dwellings created by household size decline",
            xaxis=dict(type="category"), height=400,
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig2, use_container_width=True)
        st.metric(
            "Extra dwellings needed in 2022",
            f"{summary['additional_hh_due_to_size_decline']:,}",
            help="Gap between actual households and what would be needed if 1971 avg size still held",
        )

with tab2:
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(
        x=hvp["census_year"], y=hvp["hh_index"],
        name="Households (1971=100)", mode="lines+markers",
        line=dict(color="#2563eb"),
    ))
    fig3.add_trace(go.Scatter(
        x=hvp["census_year"], y=hvp["population_index"],
        name="Population (1971=100)", mode="lines+markers",
        line=dict(color="#f59e0b"),
    ))
    fig3.add_hline(y=100, line_dash="dot", line_color="#6b7280", annotation_text="1971 baseline")
    fig3.update_layout(
        title="Household growth vs population growth (1971=100)",
        xaxis=dict(type="category"), height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig3, use_container_width=True)
    st.caption(
        f"Households grew {summary['hh_growth_outpaced_pop_by_pp']:.0f} percentage points "
        "faster than population since 1971 — purely due to smaller household sizes."
    )

with tab3:
    fig4 = px.bar(
        sdr.sort_values("decline_abs"),
        x="decline_abs", y="county",
        orientation="h",
        color="decline_abs",
        color_continuous_scale="Purples",
        title="Household size decline 1971-2022 by county (persons per HH)",
        labels={"decline_abs": "Decline (persons/HH)", "county": "County"},
    )
    fig4.update_layout(height=620, coloraxis_showscale=False)
    st.plotly_chart(fig4, use_container_width=True)
