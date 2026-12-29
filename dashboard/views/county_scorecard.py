"""Day 16 dashboard: County Housing Scorecard."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import county_scorecard as cs

st.set_page_config(page_title="County Housing Scorecard", page_icon="🏆", layout="wide")
st.title("🏆 County Housing Scorecard")
st.caption(
    "Composite 5-dimension index: supply, affordability, vacancy, social need, population pressure. "
    "Score 0-10; higher = better performing."
)

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
sc = cs.scorecard(tables)
ds = cs.dimension_summary(tables)

DIMENSION_LABELS = {
    "supply_score": "Supply",
    "affordability_score": "Affordability",
    "vacancy_score": "Vacancy",
    "social_need_score": "Social need",
    "growth_score": "Pop pressure",
}

# --- Top/bottom KPIs ---
c1, c2, c3 = st.columns(3)
c1.metric("🥇 Best overall", f"{sc.iloc[0]['county']} ({sc.iloc[0]['overall_score']:.1f}/10)")
c2.metric("🔴 Needs most attention", f"{sc.iloc[-1]['county']} ({sc.iloc[-1]['overall_score']:.1f}/10)")
c3.metric("National avg supply score", f"{ds.loc[ds['dimension']=='supply_score','national_avg_score'].iloc[0]:.1f}/10",
          help="Supply adequacy is the weakest dimension nationally")

st.divider()

tab1, tab2, tab3 = st.tabs(["Overall ranking", "Radar: county profile", "Dimension heatmap"])

with tab1:
    fig = px.bar(
        sc.sort_values("overall_score"),
        x="overall_score", y="county",
        orientation="h",
        color="overall_score",
        color_continuous_scale="RdYlGn",
        range_color=[0, 10],
        title="County Housing Scorecard — overall score (10 = best)",
        labels={"overall_score": "Overall score (0-10)", "county": "County"},
    )
    fig.update_layout(height=620, coloraxis_showscale=True)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(sc.attrs.get("data_notes", ""))

with tab2:
    county_sel = st.selectbox("Select county for radar chart", sc["county"].tolist())
    row = sc.loc[sc["county"] == county_sel].iloc[0]
    categories = list(DIMENSION_LABELS.values())
    values = [row[k] for k in DIMENSION_LABELS.keys()]
    values_closed = values + [values[0]]
    categories_closed = categories + [categories[0]]

    fig2 = go.Figure()
    fig2.add_trace(go.Scatterpolar(
        r=values_closed, theta=categories_closed,
        fill="toself", name=county_sel,
        line_color="#2563eb", fillcolor="rgba(37,99,235,0.2)",
    ))
    # national average overlay
    nat_values = [ds.loc[ds["dimension"] == k, "national_avg_score"].iloc[0] for k in DIMENSION_LABELS.keys()]
    nat_closed = nat_values + [nat_values[0]]
    fig2.add_trace(go.Scatterpolar(
        r=nat_closed, theta=categories_closed,
        fill="toself", name="National avg",
        line_color="#6b7280", fillcolor="rgba(107,114,128,0.1)",
        line_dash="dot",
    ))
    fig2.update_layout(
        polar=dict(radialaxis=dict(range=[0, 10])),
        title=f"{county_sel}: dimension profile vs national average",
        height=480,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15),
    )
    st.plotly_chart(fig2, use_container_width=True)

with tab3:
    dim_cols = list(DIMENSION_LABELS.keys())
    heat_df = sc.set_index("county")[dim_cols].rename(columns=DIMENSION_LABELS)
    fig3 = px.imshow(
        heat_df,
        color_continuous_scale="RdYlGn",
        zmin=0, zmax=10,
        title="All counties × all dimensions (green = better)",
        labels=dict(color="Score"),
        aspect="auto",
    )
    fig3.update_layout(height=720)
    st.plotly_chart(fig3, use_container_width=True)
