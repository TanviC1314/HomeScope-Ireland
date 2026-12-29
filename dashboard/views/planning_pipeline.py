"""Day 14 dashboard: Planning Permission Pipeline."""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from src.database.repository import load_tables
from src.indicators import planning_pipeline as pp

st.set_page_config(page_title="Planning Pipeline", page_icon="📋", layout="wide")
st.title("📋 Planning Permission Pipeline")
st.caption("Residential units granted planning permission · CSO/DHPLG · 1975–2025")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
summary = pp.national_summary(tables)
nlr = pp.national_long_run(tables)
rc = pp.region_comparison(tables)
tm = pp.type_mix(tables)
ptc = pp.pipeline_to_completion(tables)

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Units permitted ({summary['latest_year']})", f"{summary['latest_units_permitted']:,}")
c2.metric(f"Celtic Tiger peak ({summary['peak_year']})", f"{summary['peak_units']:,}")
c3.metric("Apartment share (latest)", f"{summary['apartment_share_latest_pct']:.1f}%")
c4.metric("Permissions/completions ratio", f"{summary['permissions_to_completions_ratio']:.2f}×",
          help="Ratio > 1 means more units approved than built in that year")

st.divider()

tab1, tab2, tab3 = st.tabs(["Long-run trend", "Regional breakdown", "Pipeline ratio"])

with tab1:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=nlr["year"], y=nlr["houses"], name="Houses",
        marker_color="#f59e0b", opacity=0.85,
    ))
    fig.add_trace(go.Bar(
        x=nlr["year"], y=nlr["apartments"], name="Apartments",
        marker_color="#2563eb", opacity=0.85,
    ))
    fig.update_layout(
        barmode="stack",
        title="National residential planning permissions (units, 1975–2025)",
        xaxis_title="Year", yaxis_title="Units permitted",
        height=460,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        f"Peak of {summary['peak_units']:,} units in {summary['peak_year']} (Celtic Tiger); "
        f"current level is {summary['latest_units_permitted']:,} units in {summary['latest_year']}."
    )

with tab2:
    view = st.radio("View", ["Total units", "Apartment share (%)"], horizontal=True)
    col = "total_units" if "Total" in view else "apartment_share_pct"
    fig2 = px.bar(
        rc.sort_values(col),
        x=col, y="region",
        orientation="h",
        color=col,
        color_continuous_scale="Blues" if "units" in col else "Purples",
        title=f"Region comparison: {view} ({rc.attrs['year']})",
        labels={col: view, "region": "Region"},
    )
    fig2.update_layout(height=440, coloraxis_showscale=False)
    st.plotly_chart(fig2, use_container_width=True)

    with st.expander("Type mix trend (national, 2018-2025)"):
        fig3 = go.Figure()
        fig3.add_trace(go.Bar(x=tm["year"], y=tm.get("apartments", 0), name="Apartments", marker_color="#2563eb"))
        fig3.add_trace(go.Bar(x=tm["year"], y=tm.get("houses_scheme", 0), name="Scheme houses", marker_color="#f59e0b"))
        fig3.add_trace(go.Bar(x=tm["year"], y=tm.get("houses_one_off", 0), name="One-off houses", marker_color="#10b981"))
        fig3.update_layout(barmode="stack", height=360, xaxis=dict(type="category"),
                           legend=dict(orientation="h", yanchor="bottom", y=1.02))
        st.plotly_chart(fig3, use_container_width=True)

with tab3:
    fig4 = go.Figure()
    fig4.add_trace(go.Bar(x=ptc["year"], y=ptc["permissions_units"], name="Units permitted", marker_color="#93c5fd"))
    fig4.add_trace(go.Bar(x=ptc["year"], y=ptc["completions"], name="Units completed", marker_color="#6ee7b7"))
    fig4.add_hline(y=0, line_color="gray")
    fig4.update_layout(
        barmode="group",
        title="Planning permissions vs completions (national, 2018–2025)",
        xaxis=dict(type="category"), height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig4, use_container_width=True)
    st.dataframe(
        ptc[["year", "permissions_units", "completions", "ratio"]]
        .rename(columns={"permissions_units": "Units permitted", "completions": "Completions", "ratio": "Ratio"}),
        use_container_width=True, hide_index=True,
    )
