"""Construction Activity Tracker — Phase 2 Day 13.

Combines monthly commencement notices (BCMS) with quarterly new dwelling
completions (DEHLG) to track the pipeline from planning to delivery.

Key outputs:
  national_commencements(t)   → monthly national units, 12-month rolling sum
  county_commencements(t)     → county annual totals, 2014-latest
  national_completions(t)     → quarterly national completions by type
  completions_by_type(t)      → annual houses vs apartments nationally
  commencement_completion_gap(t) → county annual gap between starts and finishes
  national_summary(t)         → dict with headline KPIs

Design notes:
  - commencements_monthly has: la_name, county, period, year, month, notices, units, one_off_units
  - completions_quarterly has: la_name, county, year, quarter, dwelling_type, completions
  - Both tables have county (26) and LA granularity; we aggregate to county/national
  - 'units' in commencements is total units started (notices × avg size)
  - completions dwelling_type: 'Single house', 'Scheme house', 'Apartment'
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2025


def national_commencements(t: Tables) -> pd.DataFrame:
    """Monthly national commencement units with 12-month rolling sum.

    Returns: period, year, month, units, rolling_12m.
    Attrs: latest_12m, latest_period, change_vs_prev_12m_pct.
    """
    df = t["commencements_monthly"].copy()
    df["period"] = pd.to_datetime(df["period"])
    nat = df.groupby("period")[["units", "notices"]].sum().reset_index()
    nat = nat.sort_values("period").reset_index(drop=True)
    nat["year"] = nat["period"].dt.year
    nat["month"] = nat["period"].dt.month
    nat["rolling_12m"] = nat["units"].rolling(12).sum()
    latest_12m = nat["rolling_12m"].dropna().iloc[-1]
    prev_12m = nat["rolling_12m"].dropna().iloc[-13] if len(nat["rolling_12m"].dropna()) > 13 else None
    nat.attrs["latest_12m"] = int(latest_12m)
    nat.attrs["latest_period"] = str(nat["period"].iloc[-1].date())
    nat.attrs["change_vs_prev_12m_pct"] = (
        round(100 * (latest_12m - prev_12m) / prev_12m, 1) if prev_12m else None
    )
    return nat


def county_commencements(t: Tables) -> pd.DataFrame:
    """County annual commencement units, 2014-latest.

    Returns: county, year, units, units_per_1000_pop.
    Attrs: latest_year.
    """
    df = t["commencements_monthly"].copy()
    agg = df.groupby(["county", "year"])["units"].sum().reset_index()
    # Join population estimates for per-1000 rate
    pop = t["population_county_estimates"][["county", "year", "population"]].copy()
    agg = agg.merge(pop, on=["county", "year"], how="left")
    agg["units_per_1000_pop"] = 1000 * agg["units"] / agg["population"]
    agg = agg.sort_values(["county", "year"]).reset_index(drop=True)
    latest = agg["year"].max()
    agg.attrs["latest_year"] = int(latest)
    return agg


def national_completions(t: Tables) -> pd.DataFrame:
    """Quarterly national completions, 2011-latest.

    Returns: year, quarter, period_label, total_completions, single_house,
             scheme_house, apartment.
    Attrs: latest_annual_total, latest_year.
    """
    df = t["completions_quarterly"].copy()
    pivot = df.groupby(["year", "quarter", "dwelling_type"])["completions"].sum().unstack(fill_value=0).reset_index()
    pivot.columns.name = None
    type_map = {"Single house": "single_house", "Scheme house": "scheme_house", "Apartment": "apartment"}
    pivot = pivot.rename(columns=type_map)
    for col in ["single_house", "scheme_house", "apartment"]:
        if col not in pivot.columns:
            pivot[col] = 0
    pivot["total_completions"] = pivot["single_house"] + pivot["scheme_house"] + pivot["apartment"]
    pivot["period_label"] = pivot["year"].astype(str) + " Q" + pivot["quarter"].astype(str)
    pivot = pivot.sort_values(["year", "quarter"]).reset_index(drop=True)
    latest_yr = int(pivot["year"].max())
    latest_total = int(pivot[pivot["year"] == latest_yr]["total_completions"].sum())
    pivot.attrs["latest_year"] = latest_yr
    pivot.attrs["latest_annual_total"] = latest_total
    return pivot


def completions_by_type(t: Tables) -> pd.DataFrame:
    """Annual completions by dwelling type nationally.

    Returns: year, single_house, scheme_house, apartment, total,
             apartment_share_pct.
    """
    nc = national_completions(t)
    ann = nc.groupby("year")[["single_house", "scheme_house", "apartment", "total_completions"]].sum().reset_index()
    ann = ann.rename(columns={"total_completions": "total"})
    ann["apartment_share_pct"] = 100 * ann["apartment"] / ann["total"]
    return ann.sort_values("year").reset_index(drop=True)


def commencement_completion_gap(t: Tables) -> pd.DataFrame:
    """County-level annual gap between commencement units and completions.

    A positive gap means more units started than finished — growing pipeline.
    Returns: county, year, commencements, completions, gap, cumulative_gap.
    Attrs: latest_year.
    """
    comm = t["commencements_monthly"].groupby(["county", "year"])["units"].sum().reset_index()
    comm = comm.rename(columns={"units": "commencements"})
    comp = t["completions_quarterly"].groupby(["county", "year"])["completions"].sum().reset_index()
    comp = comp.rename(columns={"completions": "completions"})
    df = comm.merge(comp, on=["county", "year"], how="outer").fillna(0)
    df["gap"] = df["commencements"] - df["completions"]
    df = df.sort_values(["county", "year"])
    df["cumulative_gap"] = df.groupby("county")["gap"].cumsum()
    df = df.reset_index(drop=True)
    df.attrs["latest_year"] = int(df["year"].max())
    return df


def national_summary(t: Tables) -> dict:
    """Headline construction activity KPIs."""
    nc = national_commencements(t)
    ncomp = national_completions(t)
    cbt = completions_by_type(t)
    latest_yr = cbt["year"].max()
    latest_row = cbt[cbt["year"] == latest_yr].iloc[0]
    return {
        "latest_12m_commencements": nc.attrs["latest_12m"],
        "commencements_latest_period": nc.attrs["latest_period"],
        "commencement_change_vs_prev_year_pct": nc.attrs["change_vs_prev_12m_pct"],
        "latest_annual_completions": ncomp.attrs["latest_annual_total"],
        "completions_year": ncomp.attrs["latest_year"],
        "apartment_share_pct": round(float(latest_row["apartment_share_pct"]), 1),
        "total_completions_latest": int(latest_row["total"]),
    }
