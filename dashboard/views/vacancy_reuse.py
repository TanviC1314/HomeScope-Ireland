"""Page - Vacancy Reuse Opportunity Analysis (Phase 2 Day 5)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard.components import charts as ch  # noqa: E402
from dashboard.components import data as D  # noqa: E402
from dashboard.components import theme as T  # noqa: E402
from src.indicators import vacancy_reuse as vr  # noqa: E402

T.page_header("Vacancy Reuse Opportunity Analysis",
              "Screening analysis of which counties have the greatest potential to bring vacant homes back into use, "
              "and where that potential overlaps with housing demand pressure.")
tables, backend = D.get_tables()
T.sidebar_brand(backend)

T.note("<b>Vacant does not mean available.</b> These estimates apply Census 2022 vacancy-reason shares to the latest "
       "ESB-based vacancy count. They are <b>analytical screening ranges</b> — not counts of habitable, available "
       "or affordable homes. No group proves a dwelling is economic to restore. "
       "Long-term vacancy (vacant for 6+ consecutive years) is a separate measure and does not equal 'available to buy'.", "warn")


# ---------------------------------------------------------------------------- cached data
@st.cache_data(show_spinner=False)
def _ar():
    return vr.addressable_range(tables)


@st.cache_data(show_spinner=False)
def _os():
    return vr.opportunity_score(tables)


@st.cache_data(show_spinner=False)
def _trend():
    return vr.vacancy_trend(tables)


@st.cache_data(show_spinner=False)
def _ns():
    return vr.national_summary(tables)


ar = _ar()
os_ = _os()
vtrend = _trend()
ns = _ns()

counties = D.county_list()
selected = st.multiselect("Counties to highlight", counties,
                          default=["Dublin", "Cork", "Galway", "Limerick", "Waterford"],
                          max_selections=8, key="vru_highlight")

# ---------------------------------------------------------------------------- KPI strip
c1, c2, c3, c4 = st.columns(4)
with c1:
    T.kpi_card("Vacant dwellings (ESB est.)", f"{ns['total_vacant']:,}", period=f"Q4 {ns['latest_year']}", kind="published")
with c2:
    T.kpi_card("Possibly in market transition", f"{ns['low_estimate']:,}",
               delta=f"{100 * ns['low_estimate'] / ns['total_vacant']:.0f}% of vacant", kind="estimate")
with c3:
    T.kpi_card("Including needs-work / probate", f"{ns['high_estimate']:,}",
               delta=f"{100 * ns['high_estimate'] / ns['total_vacant']:.0f}% of vacant", kind="estimate")
with c4:
    T.kpi_card("Long-term vacant (6+ years)", f"{ns['ltv_total']:,}",
               delta=f"{ns['ltv_share_pct']:.1f}% of all vacant", kind="published")

st.caption(
    "Addressable range: Census 2022 reason shares applied to Q4 2024 ESB vacancy count. "
    "Low = 'In market transition' fraction only. High adds 'Needs work / probate' fraction. "
    "These are screening estimates, not habitable-home counts."
)

# ---------------------------------------------------------------------------- tabs
tab_range, tab_score, tab_trend, tab_detail = st.tabs([
    "Addressable range", "Opportunity score", "Vacancy trend", "Detail table"
])

# ============================================================================ ADDRESSABLE RANGE TAB
with tab_range:
    st.subheader("Estimated addressable range by county")
    st.caption(
        "Each bar shows the low estimate (In market transition) stacked with the additional "
        "high estimate (adds Needs work / probate). The grey extension shows all remaining vacant. "
        "These counts reflect Census 2022 reason shares applied to Q4 2024 vacancy."
    )

    fig_range = go.Figure()

    ar_sorted = ar.sort_values("high_estimate", ascending=True).copy()
    counties_ordered = ar_sorted["county"].tolist()

    # Remaining (above high estimate)
    remaining = (ar_sorted["vacant_dwellings"] - ar_sorted["high_estimate"]).clip(lower=0)
    fig_range.add_trace(go.Bar(
        y=counties_ordered, x=remaining,
        orientation="h", name="Remaining / personal circumstances",
        marker_color="#c8d4e3", base=ar_sorted["high_estimate"].tolist(),
    ))
    # Additional (high minus low)
    additional = (ar_sorted["high_estimate"] - ar_sorted["low_estimate"]).clip(lower=0)
    fig_range.add_trace(go.Bar(
        y=counties_ordered, x=additional,
        orientation="h", name="Needs work / probate (additional)",
        marker_color=T.CATEGORICAL[1], base=ar_sorted["low_estimate"].tolist(),
    ))
    # Low estimate
    fig_range.add_trace(go.Bar(
        y=counties_ordered, x=ar_sorted["low_estimate"],
        orientation="h", name="In market transition (low)",
        marker_color=T.CATEGORICAL[0],
    ))

    fig_range.update_layout(
        barmode="stack", height=640,
        margin=dict(t=10, b=10, l=0, r=0),
        xaxis_title="Dwellings",
        yaxis=dict(tickfont=dict(size=11)),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        plot_bgcolor=T.SURFACE, paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_range, use_container_width=True, key="vru_range_chart")

    # Census reason groups pie (national)
    rba = vr.reason_breakdown_all(tables)
    grp_national = (rba.groupby("reason_group")["dwellings"].sum()
                    .reset_index().sort_values("dwellings", ascending=False))
    gcol = {
        "In market transition": T.CATEGORICAL[0],
        "Needs work / probate": T.CATEGORICAL[1],
        "Personal circumstances": T.CATEGORICAL[2],
        "Other / farmhouse": "#b8c4d6",
    }
    fig_pie = go.Figure(go.Pie(
        labels=grp_national["reason_group"],
        values=grp_national["dwellings"],
        marker_colors=[gcol.get(g, "#aaa") for g in grp_national["reason_group"]],
        textinfo="label+percent", hole=0.35,
    ))
    fig_pie.update_layout(height=360, margin=dict(t=10, b=10, l=0, r=0),
                          paper_bgcolor="rgba(0,0,0,0)",
                          legend=dict(orientation="h", yanchor="top", y=-0.05))
    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown("**Census 2022 reason groups (national totals)**")
        st.plotly_chart(fig_pie, use_container_width=True, key="vru_pie")
        st.caption(
            "CSO F2014 (Census night, April 2022). Groups: 'In market transition' = For Sale + Rental + New Build; "
            "'Needs work / probate' = Renovation + Deceased; 'Personal circumstances' = With Relatives + Nursing Home + Emigrated."
        )


# ============================================================================ OPPORTUNITY SCORE TAB
with tab_score:
    st.subheader("County opportunity priority score")
    st.caption(
        "Relative composite screening score (0–1) combining: vacancy rate (Q4 2024), "
        "long-term vacancy share (% of vacant that have been empty for 6+ years), "
        "and average monthly rent (proxy for housing pressure). "
        "Equal weights. Rank 1 = county where reuse would most relieve pressure. "
        "This is a relative ranking only — not an investment priority list."
    )

    highlight_colors = {c: T.CATEGORICAL[i % len(T.CATEGORICAL)] for i, c in enumerate(selected)}

    fig_score = go.Figure()
    for _, row in os_.sort_values("score", ascending=True).iterrows():
        c = row["county"]
        color = highlight_colors.get(c, T.MUTED)
        opacity = 1.0 if c in selected else 0.55
        fig_score.add_trace(go.Bar(
            y=[c], x=[row["score"]],
            orientation="h",
            marker_color=color,
            opacity=opacity,
            showlegend=False,
            hovertemplate=(
                f"<b>{c}</b><br>"
                f"Score: {row['score']:.3f} (rank #{int(row['rank'])})<br>"
                f"Vacancy rate: {row['vacancy_rate_pct']:.1f}%<br>"
                f"Long-term vacant share: {row.get('ltv_share_pct', float('nan')):.1f}%<br>"
                f"Rent: €{row.get('avg_monthly_rent', float('nan')):.0f}/mo<extra></extra>"
            ),
        ))
    fig_score.update_layout(
        height=640, margin=dict(t=10, b=10, l=0, r=0),
        xaxis=dict(title="Opportunity score (0 = lowest, 1 = highest)", gridcolor=T.GRID),
        yaxis=dict(tickfont=dict(size=11)),
        plot_bgcolor=T.SURFACE, paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_score, use_container_width=True, key="vru_score_chart")

    # Component breakdown table for selected counties
    if selected:
        show_cols = ["county", "score", "rank", "vacancy_rate_pct", "ltv_share_pct", "avg_monthly_rent"]
        show_cols = [c for c in show_cols if c in os_.columns]
        sc_tbl = os_[os_["county"].isin(selected)][show_cols].rename(columns={
            "vacancy_rate_pct": "Vacancy rate (%)",
            "ltv_share_pct": "LTV share (%)",
            "avg_monthly_rent": "Avg rent (€/mo)",
            "score": "Score",
            "rank": "Rank",
        }).round(2)
        st.markdown("**Selected counties — component breakdown**")
        ch.show_df(sc_tbl.reset_index(drop=True))

    with st.expander("Score methodology and limitations"):
        st.markdown(
            "**Score = mean(z_vacancy, z_ltv_share, z_pressure)** "
            "where each component is min-max normalised (0 = lowest county, 1 = highest county) "
            "across the 26 counties. z_vacancy = vacancy rate; z_ltv_share = % of vacant dwellings "
            "that have been empty for 6+ consecutive years; z_pressure = average monthly RTB rent "
            "(proxy for demand-side pressure — counties where available units would be most needed).\n\n"
            "**Limitations:** Equal weights are a documented analytical choice; changing them would "
            "alter the ranking. The score is relative — a county can rank high even if conditions are "
            "good in absolute terms. Dwelling condition, land ownership, planning constraints, "
            "and renovation feasibility are not modelled."
        )


# ============================================================================ VACANCY TREND TAB
with tab_trend:
    st.subheader("Vacancy trend by county, Q4 2022–2024")
    st.caption("Change in ESB-estimated vacant dwellings and vacancy rate across all available Q4 snapshots.")

    counties_to_show = selected if selected else counties[:8]

    fig_trend = go.Figure()
    colors = ch.entity_colors(counties_to_show)
    for c in counties_to_show:
        sub = vtrend[vtrend["county"] == c].sort_values("year")
        if sub.empty:
            continue
        fig_trend.add_trace(go.Scatter(
            x=sub["year"], y=sub["vacancy_rate_pct"],
            name=c, mode="lines+markers",
            line=dict(color=colors.get(c, T.MUTED), width=2),
            marker=dict(size=8),
            hovertemplate=f"<b>{c}</b> %{{x}}: %{{y:.2f}}%<extra></extra>",
        ))

    fig_trend.update_layout(
        height=420, margin=dict(t=10, b=10, l=0, r=0),
        xaxis=dict(title=None, tickvals=sorted(vtrend["year"].unique()), gridcolor=T.GRID),
        yaxis=dict(title="Vacancy rate (%)", gridcolor=T.GRID),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        plot_bgcolor=T.SURFACE, paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_trend, use_container_width=True, key="vru_trend_chart")

    # Change table
    earliest = int(vtrend["year"].min())
    latest = int(vtrend["year"].max())
    pivot_latest = vtrend[vtrend["year"] == latest].set_index("county")[["vacant_dwellings", "vacancy_rate_pct"]]
    pivot_earliest = vtrend[vtrend["year"] == earliest].set_index("county")[["vacant_dwellings", "vacancy_rate_pct"]]
    chg = pivot_latest.merge(pivot_earliest, left_index=True, right_index=True, suffixes=(f"_{latest}", f"_{earliest}"))
    chg[f"change_{earliest}_to_{latest}"] = chg[f"vacant_dwellings_{latest}"] - chg[f"vacant_dwellings_{earliest}"]
    chg[f"rate_change_ppts"] = chg[f"vacancy_rate_pct_{latest}"] - chg[f"vacancy_rate_pct_{earliest}"]
    st.markdown(f"**Change in vacant dwellings, Q4 {earliest} → Q4 {latest}**")
    ch.show_df(chg[[f"vacant_dwellings_{latest}", f"change_{earliest}_to_{latest}", f"rate_change_ppts"]]
               .rename(columns={
                   f"vacant_dwellings_{latest}": f"Vacant ({latest})",
                   f"change_{earliest}_to_{latest}": f"Change ({earliest}→{latest})",
                   f"rate_change_ppts": "Rate change (ppts)",
               }).round(1).sort_values(f"Change ({earliest}→{latest})", ascending=False).reset_index())


# ============================================================================ DETAIL TABLE TAB
with tab_detail:
    st.subheader("Full county detail")
    full = ar[["county", "vacant_dwellings", "low_estimate", "high_estimate",
               "ltv_dwellings", "ltv_pct_of_vacant", "vacancy_rate_pct"]].merge(
        os_[["county", "score", "rank"]], on="county"
    ).rename(columns={
        "vacant_dwellings": "Vacant (est., Q4 2024)",
        "low_estimate": "Low estimate",
        "high_estimate": "High estimate",
        "ltv_dwellings": "Long-term vacant",
        "ltv_pct_of_vacant": "LTV share (%)",
        "vacancy_rate_pct": "Vacancy rate (%)",
        "score": "Opportunity score",
        "rank": "Rank",
    }).sort_values("Rank")
    ch.show_df(full.round(1).reset_index(drop=True))
    T.caption(
        "Vacant = ESB-based Q4 2024 estimate. Low/high estimates apply Census 2022 reason shares. "
        "Long-term vacant = 6+ consecutive years vacant (CSO VAC23, Q4 2024). "
        "Opportunity score = relative screening index; see 'Opportunity score' tab for methodology."
    )
