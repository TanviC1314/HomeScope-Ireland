"""Page - Housing Price & Rent Forecasting (Phase 2 Day 4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard.components import data as D  # noqa: E402
from dashboard.components import theme as T  # noqa: E402
from src.indicators import forecasting as fc  # noqa: E402

T.page_header("Housing Price & Rent Forecasting",
              "Walk-forward backtesting of three time-series models on CSO/RTB rent and property price data. "
              "These are exploratory models — not official forecasts.")
tables, backend = D.get_tables()
T.sidebar_brand(backend)

T.note("<b>Methodology note.</b> Three model families are compared: "
       "<b>Naive</b> (last observed value carried forward), "
       "<b>Seasonal naive</b> (same period one year ago), and "
       "<b>Holt-Winters ETS</b> (additive trend and seasonality, fit by maximum likelihood). "
       "Walk-forward backtesting re-fits each model on a growing window and records the h-step-ahead error — "
       "reported as MAE and MAPE. <b>These are illustrative models, not official forecasts.</b> "
       "Prediction intervals are empirical error quantiles (naive/seasonal naive) or ±z×σ√h (ETS).")

# ---------------------------------------------------------------------------- cached data
RENT_H = 8    # 8 quarters ahead (2 years)
PPI_H = 12   # 12 months ahead (1 year)


@st.cache_data(show_spinner=False)
def _rent_results():
    return fc.rent_forecasts(tables, h=RENT_H)


@st.cache_data(show_spinner=False)
def _ppi_results():
    return fc.ppi_forecasts(tables, h=PPI_H)


rent_results = _rent_results()
ppi_results = _ppi_results()

# ---------------------------------------------------------------------------- tabs
tab_rent, tab_ppi = st.tabs(["RTB Rents", "Property Price Index"])

# ============================================================================ RTB RENTS TAB
with tab_rent:
    st.subheader("National Average RTB Rent")
    st.caption(
        "Quarterly weighted-average RTB rent (all bedrooms, all property types), derived as a "
        "weighted mean of 26 county rents (Census 2022 private-rented household weights). "
        "Source: CSO RIQ02."
    )

    # -- model selector
    rent_model_names = [r.model for r in rent_results]
    sel_rent = st.selectbox("Show forecast for model", rent_model_names,
                            index=rent_model_names.index("Holt-Winters ETS"),
                            key="fc_rent_model")
    r_rent = next(r for r in rent_results if r.model == sel_rent)

    # -- history + forecast chart
    fig_rent = go.Figure()

    # history line
    fig_rent.add_trace(go.Scatter(
        x=r_rent.history.index, y=r_rent.history.values,
        name="History", mode="lines",
        line=dict(color=T.CATEGORICAL[0], width=2.5),
    ))

    # 95 % PI shading
    if not r_rent.lower_95.isna().all():
        fig_rent.add_trace(go.Scatter(
            x=list(r_rent.upper_95.index) + list(r_rent.lower_95.index[::-1]),
            y=list(r_rent.upper_95.values) + list(r_rent.lower_95.values[::-1]),
            fill="toself", fillcolor="rgba(42,120,214,0.10)",
            line=dict(color="rgba(0,0,0,0)"), name="95 % PI", showlegend=True,
        ))

    # 80 % PI shading
    if not r_rent.lower_80.isna().all():
        fig_rent.add_trace(go.Scatter(
            x=list(r_rent.upper_80.index) + list(r_rent.lower_80.index[::-1]),
            y=list(r_rent.upper_80.values) + list(r_rent.lower_80.values[::-1]),
            fill="toself", fillcolor="rgba(42,120,214,0.18)",
            line=dict(color="rgba(0,0,0,0)"), name="80 % PI", showlegend=True,
        ))

    # forecast line
    fig_rent.add_trace(go.Scatter(
        x=r_rent.point.index, y=r_rent.point.values,
        name=f"{sel_rent} forecast", mode="lines+markers",
        line=dict(color=T.CATEGORICAL[1], width=2.5, dash="dash"),
        marker=dict(size=7),
    ))

    # vertical divider at forecast start
    fig_rent.add_vline(x=r_rent.history.index[-1], line_dash="dot",
                       line_color=T.MUTED, line_width=1.5)

    fig_rent.update_layout(
        height=400, margin=dict(t=10, b=10, l=0, r=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        yaxis_title="Avg monthly rent (EUR)",
        xaxis=dict(title=None, gridcolor=T.GRID),
        yaxis=dict(gridcolor=T.GRID),
        plot_bgcolor=T.SURFACE, paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_rent, use_container_width=True, key="fc_rent_chart")

    # -- model comparison table
    st.subheader("Model comparison — Rents")
    summary_rent = fc.model_summary_df(rent_results)
    st.dataframe(summary_rent, use_container_width=True, hide_index=True, key="fc_rent_summary")
    st.caption(
        f"Walk-forward {RENT_H}-step-ahead backtest (each step re-fits on a growing window). "
        "MAE = mean absolute error (EUR/month). MAPE = mean absolute percentage error."
    )

    # -- model assumptions expander
    with st.expander("Model assumptions & limitations"):
        for r in rent_results:
            st.markdown(f"**{r.model}**")
            st.markdown(r.assumptions)
        st.markdown("**Shared limitations**")
        st.markdown(rent_results[0].limitations)


# ============================================================================ PPI TAB
with tab_ppi:
    st.subheader("National Residential Property Price Index")
    st.caption(
        "Monthly national RPPI for houses (base January 2015 = 100). "
        "Source: CSO HPM09."
    )

    # -- dwelling-type selector (houses only: CSO national series)
    ppi_model_names = [r.model for r in ppi_results]
    sel_ppi = st.selectbox("Show forecast for model", ppi_model_names,
                           index=ppi_model_names.index("Holt-Winters ETS"),
                           key="fc_ppi_model")
    r_ppi = next(r for r in ppi_results if r.model == sel_ppi)

    fig_ppi = go.Figure()

    # history
    fig_ppi.add_trace(go.Scatter(
        x=r_ppi.history.index, y=r_ppi.history.values,
        name="History", mode="lines",
        line=dict(color=T.CATEGORICAL[2], width=2.5),
    ))

    # 95 % PI
    if not r_ppi.lower_95.isna().all():
        fig_ppi.add_trace(go.Scatter(
            x=list(r_ppi.upper_95.index) + list(r_ppi.lower_95.index[::-1]),
            y=list(r_ppi.upper_95.values) + list(r_ppi.lower_95.values[::-1]),
            fill="toself", fillcolor="rgba(27,175,122,0.10)",
            line=dict(color="rgba(0,0,0,0)"), name="95 % PI", showlegend=True,
        ))

    # 80 % PI
    if not r_ppi.lower_80.isna().all():
        fig_ppi.add_trace(go.Scatter(
            x=list(r_ppi.upper_80.index) + list(r_ppi.lower_80.index[::-1]),
            y=list(r_ppi.upper_80.values) + list(r_ppi.lower_80.values[::-1]),
            fill="toself", fillcolor="rgba(27,175,122,0.18)",
            line=dict(color="rgba(0,0,0,0)"), name="80 % PI", showlegend=True,
        ))

    # forecast
    fig_ppi.add_trace(go.Scatter(
        x=r_ppi.point.index, y=r_ppi.point.values,
        name=f"{sel_ppi} forecast", mode="lines+markers",
        line=dict(color=T.CATEGORICAL[3], width=2.5, dash="dash"),
        marker=dict(size=7),
    ))
    fig_ppi.add_vline(x=r_ppi.history.index[-1], line_dash="dot",
                      line_color=T.MUTED, line_width=1.5)

    fig_ppi.update_layout(
        height=400, margin=dict(t=10, b=10, l=0, r=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        yaxis_title="RPPI (2015 = 100)",
        xaxis=dict(title=None, gridcolor=T.GRID),
        yaxis=dict(gridcolor=T.GRID),
        plot_bgcolor=T.SURFACE, paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_ppi, use_container_width=True, key="fc_ppi_chart")

    # -- comparison table
    st.subheader("Model comparison — Property Price Index")
    summary_ppi = fc.model_summary_df(ppi_results)
    st.dataframe(summary_ppi, use_container_width=True, hide_index=True, key="fc_ppi_summary")
    st.caption(
        f"Walk-forward {PPI_H}-step-ahead backtest. "
        "MAE is in index points (not EUR). MAPE = mean absolute percentage error."
    )

    with st.expander("Model assumptions & limitations"):
        for r in ppi_results:
            st.markdown(f"**{r.model}**")
            st.markdown(r.assumptions)
        st.markdown("**Shared limitations**")
        st.markdown(ppi_results[0].limitations)
