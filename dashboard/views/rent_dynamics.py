"""Day 18 dashboard: Rent Dynamics Analysis."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import rent_dynamics as rd

st.set_page_config(page_title="Rent Dynamics", page_icon="📈", layout="wide")
st.title("📈 Rent Dynamics Analysis")
st.caption("RTB rents by bedroom count, property type, and city vs county · 2007–2025")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = rd.national_summary(tables)
bc = rd.bedroom_comparison(tables)
ptm = rd.property_type_mix(tables)
cvc = rd.city_vs_county(tables)
gb = rd.rent_growth_by_size(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("National avg rent (2024)", f"€{summary['avg_national_rent_2024']:,.0f}/month")
c2.metric("Change since 2016", f"+{summary['national_rent_change_pct']:.1f}%")
c3.metric("Fastest rising size", summary["highest_growth_bedroom"],
          delta=f"+{summary['highest_growth_pct']:.1f}% since 2016")
c4.metric("Highest city premium", summary["city_with_highest_premium"])

st.divider()

tab1, tab2, tab3 = st.tabs(["Bedroom comparison", "Property type trend", "City vs county"])

with tab1:
    county_sel = st.selectbox("County", sorted(bc["county"].unique()), index=0)
    latest_county = bc[(bc["county"] == county_sel) & (bc["year"] == rd.LATEST_YEAR)]
    fig = px.bar(
        latest_county[latest_county["bedrooms"] != "All bedrooms"].sort_values("avg_monthly_rent"),
        x="avg_monthly_rent", y="bedrooms",
        orientation="h",
        color="avg_monthly_rent",
        color_continuous_scale="Blues",
        title=f"{county_sel}: rent by bedroom size (2024)",
        labels={"avg_monthly_rent": "Avg monthly rent (€)", "bedrooms": ""},
    )
    fig.update_layout(height=360, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("Rent growth 2016 → 2024 by bedroom size (national)"):
        fig2 = px.bar(
            gb, x="change_pct", y="bedrooms",
            orientation="h",
            color="change_pct",
            color_continuous_scale="Reds",
            title="National rent growth by bedroom size 2016-2024 (%)",
            labels={"change_pct": "Change (%)", "bedrooms": ""},
        )
        fig2.update_layout(height=300, coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)

with tab2:
    fig3 = px.line(
        ptm,
        x="year", y="avg_monthly_rent",
        color="property_type",
        markers=True,
        title="National average rent by property type (2007–2025)",
        labels={"year": "Year", "avg_monthly_rent": "Avg monthly rent (€)", "property_type": "Type"},
    )
    fig3.update_layout(height=440, xaxis=dict(type="category"),
                       legend=dict(orientation="h", yanchor="bottom", y=1.02))
    st.plotly_chart(fig3, use_container_width=True)

with tab3:
    fig4 = go.Figure()
    for _, row in cvc.iterrows():
        fig4.add_trace(go.Bar(
            x=[row["location"], row["county"] + " (county avg)"],
            y=[row["avg_monthly_rent"], row["county_avg"]],
            name=row["county"],
        ))
    fig4.update_layout(
        barmode="group",
        title="City rents vs host county average (2024, €/month)",
        xaxis_title="", yaxis_title="Avg monthly rent (€)",
        height=440,
        showlegend=False,
    )
    st.plotly_chart(fig4, use_container_width=True)
    st.dataframe(
        cvc[["location", "county", "avg_monthly_rent", "county_avg", "vs_county_pct"]]
        .rename(columns={
            "avg_monthly_rent": "City rent (€)",
            "county_avg": "County avg (€)",
            "vs_county_pct": "City premium (%)",
        }).round(1),
        use_container_width=True, hide_index=True,
    )
