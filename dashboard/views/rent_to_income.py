"""Rent-to-Income by Local Authority dashboard page (Phase 2 Day 9)."""
from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components import data as D
from dashboard.components.charts import T, style
from src.indicators import rent_to_income as rti

st.set_page_config(page_title="Rent-to-Income", layout="wide")


@st.cache_data(show_spinner=False)
def _load():
    t = D.get_tables()[0]
    return (
        rti.rent_burden_table(t),
        rti.burden_tiers(t),
        rti.county_rollup(t),
        rti.national_summary(t),
    )


def main():
    df, tiers, county, ns = _load()
    year = ns["year"]

    st.title("💸 Rent-to-Income by Local Authority")
    st.caption(
        f"RTB affordability survey (TRS39/RAA02), {year}. "
        f"Shows median rent as a share of household income across {ns['n_las']} local authorities."
    )

    # ---- KPI cards ----
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("National median rent burden", f"{ns['national_median_pct']}%",
              help="Median rent as % of household income, avg across all LAs")
    c2.metric("Highest burden LA", ns["highest_la"].replace(" County Council", "").replace(" City Council", ""),
              f"{ns['highest_pct']}%")
    c3.metric("Lowest burden LA", ns["lowest_la"].replace(" County Council", "").replace(" City Council", ""),
              f"{ns['lowest_pct']}%")
    c4.metric("Avg tenants paying 50%+ of income", f"{ns['avg_pct_tenants_50plus']}%")

    # ---- Tabs ----
    tab_rank, tab_county, tab_burden, tab_detail = st.tabs([
        "LA ranking", "County map", "Burden thresholds", "Detail table"
    ])

    # --- LA ranking ---
    with tab_rank:
        st.subheader(f"All {ns['n_las']} local authorities — median rent as % of income")
        # Short name for display
        df_disp = df.copy()
        df_disp["la_short"] = (df_disp["la_name"]
                               .str.replace(" County Council", "", regex=False)
                               .str.replace(" City Council", "", regex=False)
                               .str.replace(" City and County Council", "", regex=False))

        fig = px.bar(df_disp.sort_values("median_rent_pct_income"),
                     x="median_rent_pct_income", y="la_short",
                     orientation="h", color="median_rent_pct_income",
                     color_continuous_scale=["#2a78d6", "#fbd070", "#e34948"],
                     labels={"median_rent_pct_income": "Median rent % of income", "la_short": ""},
                     hover_data={"county": True, "pct_tenants_50plus": True, "la_short": False})
        fig.update_coloraxes(showscale=False)
        fig = style(fig, "", 650, legend=False)
        fig.add_vline(x=30, line_dash="dot", line_color="#aaa",
                      annotation_text="30% threshold", annotation_position="top right")
        st.plotly_chart(fig, use_container_width=True, key="rti_la_rank")

        # Secondary chart: share of tenants above 50%
        st.subheader("Share of tenants paying 50%+ of income on rent")
        fig2 = px.bar(df_disp.sort_values("pct_tenants_50plus"),
                      x="pct_tenants_50plus", y="la_short",
                      orientation="h", color_discrete_sequence=[T.CATEGORICAL[3]],
                      labels={"pct_tenants_50plus": "% tenants paying 50%+ of income", "la_short": ""})
        fig2 = style(fig2, "", 650, legend=False)
        st.plotly_chart(fig2, use_container_width=True, key="rti_50plus_rank")

    # --- County map ---
    with tab_county:
        geojson = D.counties_geojson()
        st.subheader("County average rent burden (mean across LAs)")
        metric = st.selectbox(
            "Metric", ["median_rent_pct_income", "pct_tenants_40plus", "pct_tenants_50plus"],
            format_func=lambda c: {
                "median_rent_pct_income": "Median rent % of income",
                "pct_tenants_40plus": "% tenants paying 40%+",
                "pct_tenants_50plus": "% tenants paying 50%+",
            }[c],
            key="rti_county_metric"
        )
        from dashboard.components.charts import county_map
        label_map = {
            "median_rent_pct_income": "Median rent % of income",
            "pct_tenants_40plus": "% paying 40%+ of income",
            "pct_tenants_50plus": "% paying 50%+ of income",
        }
        fig3 = county_map(county, geojson, value=metric,
                          label=label_map[metric], fmt=",.1f")
        st.plotly_chart(fig3, use_container_width=True, key="rti_county_map")

        st.caption(
            "County values are averages across local authorities within each county. "
            "Counties with multiple LAs (e.g. Dublin has 4 LAs) have more robust estimates."
        )

    # --- Burden thresholds ---
    with tab_burden:
        st.subheader("40%+ and 50%+ rent burden thresholds by local authority")
        st.markdown(
            "Housing experts and the UN consider **30%** of income on rent to be the affordability boundary. "
            "Paying **40%+** is a significant affordability crisis; **50%+** is severe cost burden."
        )

        # Scatter: median vs % above 50%
        df_disp2 = df.copy()
        df_disp2["la_short"] = (df_disp2["la_name"]
                                .str.replace(" County Council", "", regex=False)
                                .str.replace(" City Council", "", regex=False)
                                .str.replace(" City and County Council", "", regex=False))
        fig4 = px.scatter(df_disp2, x="median_rent_pct_income", y="pct_tenants_50plus",
                          color="county", size="pct_tenants_40plus",
                          hover_name="la_short",
                          labels={
                              "median_rent_pct_income": "Median rent % of income",
                              "pct_tenants_50plus": "% tenants at 50%+",
                              "county": "County",
                              "pct_tenants_40plus": "% at 40%+",
                          },
                          color_discrete_sequence=T.CATEGORICAL)
        fig4 = style(fig4, "Median rent burden vs. share in severe cost burden", 460)
        st.plotly_chart(fig4, use_container_width=True, key="rti_scatter")

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Top 10: share of tenants paying 40%+")
            top40 = df[["la_name", "pct_tenants_40plus"]].head(10).copy()
            top40.index += 1
            top40.columns = ["Local authority", "% paying 40%+"]
            st.dataframe(top40, use_container_width=True, key="rti_top40")
        with col_b:
            st.subheader("Top 10: share of tenants paying 50%+")
            top50 = df.sort_values("pct_tenants_50plus", ascending=False)[["la_name", "pct_tenants_50plus"]].head(10).copy()
            top50.index = range(1, 11)
            top50.columns = ["Local authority", "% paying 50%+"]
            st.dataframe(top50, use_container_width=True, key="rti_top50")

    # --- Detail table ---
    with tab_detail:
        disp = df.rename(columns={
            "la_name": "Local authority",
            "county": "County",
            "year": "Year",
            "median_rent_pct_income": "Median rent % income",
            "pct_tenants_40plus": "% paying 40%+",
            "pct_tenants_45plus": "% paying 45%+",
            "pct_tenants_50plus": "% paying 50%+",
            "burden_tier": "Tier",
            "burden_tier_rank": "Rank",
        })
        st.dataframe(disp.set_index("Rank"), use_container_width=True, key="rti_full_table")

    with st.expander("Data notes and limitations"):
        st.markdown(f"""
**Source:** RTB Rent Affordability and Arrears (TRS39/RAA02) series, {year} data.

**Coverage:** {ns['n_las']} local authorities. Some very small LAs may have fewer than 50 survey respondents — estimates are less reliable for small LAs such as Leitrim and Longford.

**Income measure:** Household income from the Survey on Affordability in the Rental Property sector (SARP). This may differ from Census household income used elsewhere in HomeScope.

**Limitation:** Only one cross-sectional year is available; no time-series comparisons are possible. The national median across LAs ({ns['national_median_pct']}%) is not weighted by number of tenancies.
""")


main()
