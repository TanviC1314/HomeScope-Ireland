"""Homelessness Trend Analysis dashboard page (Phase 2 Day 8)."""
from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components import data as D
from dashboard.components.charts import T, style
from src.indicators import homelessness as hm

st.set_page_config(page_title="Homelessness Trends", layout="wide")


@st.cache_data(show_spinner=False)
def _load():
    t = D.get_tables()[0]
    return (
        hm.national_trend(t),
        hm.regional_trend(t),
        hm.demographic_breakdown(t),
        hm.accommodation_mix(t),
        hm.annual_summary(t),
        hm.family_analysis(t),
        hm.national_kpis(t),
    )


def main():
    nat, reg, dem, mix, ann, fam, kpis = _load()

    st.title("🏠 Homelessness Trend Analysis")
    st.caption(
        f"Monthly homeless report data (DOHLGH/CSO). "
        f"Latest: **{kpis['latest_date']}**  |  Source: Department of Housing monthly reports"
    )

    # ---- KPI cards ----
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total persons", f"{kpis['total_persons']:,}",
              f"{kpis['pct_change_1y_total']:+.1f}% vs 1 yr ago")
    c2.metric("Adults", f"{kpis['adults_total']:,}")
    c3.metric("Families", f"{kpis['families']:,}",
              f"{kpis['pct_change_1y_families']:+.1f}% vs 1 yr ago")
    c4.metric("Dependants (children)", f"{kpis['dependants']:,}")
    c5.metric("Dublin share", f"{kpis['dublin_share_pct']}%")

    st.caption(
        f"Change since Jan 2019: **+{kpis['change_since_2019_pct']}%**"
    )

    # ---- Tabs ----
    tab_nat, tab_reg, tab_dem, tab_fam, tab_ann = st.tabs([
        "National trend", "Regional", "Demographics", "Families", "Annual summary"
    ])

    # --- tab: National trend ---
    with tab_nat:
        st.subheader("National monthly homeless persons (total)")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=nat["date"], y=nat["total_persons"],
            name="Total persons", mode="lines",
            line=dict(color=T.CATEGORICAL[0], width=2.5),
            hovertemplate="<b>%{x|%b %Y}</b><br>Total: %{y:,}<extra></extra>"
        ))
        fig.add_trace(go.Scatter(
            x=nat["date"], y=nat["adults_total"],
            name="Adults only", mode="lines",
            line=dict(color=T.CATEGORICAL[1], width=1.5, dash="dot"),
            hovertemplate="<b>%{x|%b %Y}</b><br>Adults: %{y:,}<extra></extra>"
        ))
        fig.add_trace(go.Scatter(
            x=nat["date"], y=nat["families"] * 3,  # scale for visibility — label on hover
            name="Families × 3 (scale)", mode="lines",
            line=dict(color=T.CATEGORICAL[2], width=1.5, dash="dash"),
            hovertemplate="<b>%{x|%b %Y}</b><br>Families: %{customdata:,}<extra></extra>",
            customdata=nat["families"],
        ))
        fig = style(fig, "", 460)
        fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
        st.plotly_chart(fig, use_container_width=True, key="hm_nat_trend")

        st.subheader("Accommodation type breakdown over time")
        mix_pivot = mix.pivot(index="date", columns="accommodation_type", values="persons").fillna(0)
        fig2 = px.area(mix_pivot.reset_index().melt(id_vars="date", value_name="persons", var_name="type"),
                       x="date", y="persons", color="type",
                       color_discrete_sequence=T.CATEGORICAL,
                       labels={"date": "", "persons": "Persons", "type": "Accommodation type"})
        fig2 = style(fig2, "", 400)
        st.plotly_chart(fig2, use_container_width=True, key="hm_accom_area")

    # --- tab: Regional ---
    with tab_reg:
        all_regions = reg.attrs["regions"]
        selected = st.multiselect("Regions", all_regions, default=all_regions[:4], key="hm_regions")
        filtered = reg[reg["region"].isin(selected)] if selected else reg

        st.subheader("Monthly persons by region")
        fig = px.line(filtered, x="date", y="total_persons", color="region",
                      color_discrete_sequence=T.CATEGORICAL,
                      labels={"date": "", "total_persons": "Persons", "region": "Region"},
                      hover_data={"families": True, "dependants": True})
        fig = style(fig, "", 460)
        st.plotly_chart(fig, use_container_width=True, key="hm_reg_lines")

        # Latest month stacked bar
        st.subheader("Latest month regional breakdown")
        reg_latest = reg[reg["date"] == reg["date"].max()].sort_values("total_persons", ascending=True)
        fig3 = px.bar(reg_latest, x="total_persons", y="region", orientation="h",
                      color_discrete_sequence=[T.CATEGORICAL[0]],
                      labels={"total_persons": "Total persons", "region": ""})
        fig3 = style(fig3, "", 380, legend=False)
        st.plotly_chart(fig3, use_container_width=True, key="hm_reg_bar")

    # --- tab: Demographics ---
    with tab_dem:
        st.subheader(f"Adult demographics — {kpis['latest_date']}")

        col_gender, col_age = st.columns(2)
        with col_gender:
            gender = dem[dem["dimension"] == "Gender"]
            fig_g = px.pie(gender, values="persons", names="category",
                           color_discrete_sequence=T.CATEGORICAL[:2],
                           hole=0.4)
            fig_g.update_traces(textposition="inside", textinfo="percent+label")
            fig_g = style(fig_g, "Gender split", 320, legend=False)
            st.plotly_chart(fig_g, use_container_width=True, key="hm_gender_pie")

        with col_age:
            age = dem[dem["dimension"] == "Age group"].sort_values("category")
            fig_a = px.bar(age, x="category", y="persons",
                           color_discrete_sequence=[T.CATEGORICAL[2]],
                           labels={"category": "Age band", "persons": "Adults"})
            fig_a = style(fig_a, "Age group breakdown", 320, legend=False)
            st.plotly_chart(fig_a, use_container_width=True, key="hm_age_bar")

        st.caption(f"Based on {kpis['adults_total']:,} adults. Children/dependants not included in age breakdown.")

    # --- tab: Families ---
    with tab_fam:
        st.subheader("Family homelessness over time")
        fig_f = go.Figure()
        fig_f.add_trace(go.Scatter(x=fam["date"], y=fam["families"],
                                   name="Total families", mode="lines",
                                   line=dict(color=T.CATEGORICAL[0], width=2.5)))
        fig_f.add_trace(go.Scatter(x=fam["date"], y=fam["single_parent_families"],
                                   name="Single-parent families", mode="lines",
                                   line=dict(color=T.CATEGORICAL[3], width=1.5, dash="dot")))
        fig_f = style(fig_f, "", 400)
        fig_f.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
        st.plotly_chart(fig_f, use_container_width=True, key="hm_fam_trend")

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Dependants per family")
            fig_dp = px.line(fam, x="date", y="dependants_per_family",
                             color_discrete_sequence=[T.CATEGORICAL[1]],
                             labels={"date": "", "dependants_per_family": "Avg dependants / family"})
            fig_dp = style(fig_dp, "", 320, legend=False)
            st.plotly_chart(fig_dp, use_container_width=True, key="hm_dep_per_fam")
        with col_b:
            st.subheader("Single-parent share")
            fig_sp = px.line(fam, x="date", y="single_parent_pct",
                             color_discrete_sequence=[T.CATEGORICAL[3]],
                             labels={"date": "", "single_parent_pct": "% of families"})
            fig_sp = style(fig_sp, "", 320, legend=False)
            st.plotly_chart(fig_sp, use_container_width=True, key="hm_sp_pct")

    # --- tab: Annual summary ---
    with tab_ann:
        st.subheader("Year-end totals and annual change")
        st.dataframe(
            ann[["year", "total_persons", "adults_total", "families", "dependants",
                 "pct_change_total_persons", "pct_change_families"]]
            .rename(columns={
                "year": "Year", "total_persons": "Total persons",
                "adults_total": "Adults", "families": "Families",
                "dependants": "Dependants",
                "pct_change_total_persons": "Change total (%)",
                "pct_change_families": "Change families (%)",
            })
            .set_index("Year"),
            use_container_width=True, key="hm_ann_table"
        )
        fig_ann = px.bar(ann, x="year", y="total_persons",
                         color_discrete_sequence=[T.CATEGORICAL[0]],
                         labels={"year": "Year", "total_persons": "Total persons (year-end)"})
        fig_ann = style(fig_ann, "", 360, legend=False)
        st.plotly_chart(fig_ann, use_container_width=True, key="hm_ann_bar")

    with st.expander("Data notes and limitations"):
        st.markdown("""
**Source:** Department of Housing, Local Government and Heritage — monthly homeless reports.
Published as CSO table HOQ01 / DHLGH series.

**Coverage:** Adults and dependants in emergency accommodation, as reported monthly to the DHLGH.
Excludes rough sleepers, people sofa-surfing, and those in domestic violence refuges.

**Regional geography:** DHLGH emergency accommodation regions — not NUTS3 or county level.
Dublin covers Dublin City and the four Dublin local authorities.

**Accommodation types:** Private emergency accommodation (B&Bs, hotels), supported temporary
accommodation (hostels with support services), temporary emergency accommodation (hubs, family
hubs), and other accommodation. These categories sum to less than total_persons in some periods
due to classification differences in the source.

**Family count:** A "family" is an adult with at least one dependent child.
Single-parent family = one adult with dependants.
""")


main()
