"""Rent-to-Income Analysis by Local Authority — Phase 2 Day 9.

Analyses rental affordability at the Local Authority level using the RTB
Rent Arrears and Affordability (RAA02/TRS39) series which reports:
  - Median rent as a percentage of household income
  - Share of tenants paying 40%, 45%, and 50%+ of income on rent

This provides finer geographic detail than the county-level affordability
index, and directly measures actual rent burden rather than modelling it.

Key functions:
  rent_burden_table(t)   → LA-level current rent burden summary
  burden_tiers(t)        → classify LAs into burden tiers
  county_rollup(t)       → aggregate LA values to county level
  national_summary(t)    → headline national figures
  worst_lAs(t, n)        → n most-burdened LAs
  best_lAs(t, n)         → n least-burdened LAs

Limitations:
  - Data is from a single cross-sectional year (2024); no time-series available
  - Some LAs cover very few tenancies; estimates may be noisy
  - Income data is from SARP survey; may not match Census household income
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

Tables = Dict[str, pd.DataFrame]

BURDEN_TIERS = [
    ("Extreme (≥50%)", 50.0, float("inf")),
    ("Severe (45-50%)", 45.0, 50.0),
    ("High (40-45%)", 40.0, 45.0),
    ("Moderate (30-40%)", 30.0, 40.0),
    ("Lower (<30%)",   0.0, 30.0),
]


def _prep(t: Tables) -> pd.DataFrame:
    df = t["rent_to_income_la"].copy()
    return df


def rent_burden_table(t: Tables) -> pd.DataFrame:
    """Return full LA-level rent burden table with derived columns.

    Columns:
      la_name, county, year, median_rent_pct_income,
      pct_tenants_40plus, pct_tenants_45plus, pct_tenants_50plus,
      burden_tier, burden_tier_rank
    Attrs: year, n_las.
    """
    df = _prep(t)
    df = df.copy()
    df["burden_tier"] = df["median_rent_pct_income"].apply(_classify_tier)
    df["burden_tier_rank"] = df["median_rent_pct_income"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values("median_rent_pct_income", ascending=False).reset_index(drop=True)
    df.attrs["year"] = int(df["year"].iloc[0]) if len(df) > 0 else None
    df.attrs["n_las"] = len(df)
    return df


def _classify_tier(pct: float) -> str:
    for label, low, high in BURDEN_TIERS:
        if low <= pct < high:
            return label
    return "Lower (<30%)"


def burden_tiers(t: Tables) -> pd.DataFrame:
    """Group LA count and weighted average pct by burden tier.

    Returns: tier, n_las, avg_median_pct, pct_tenants_50plus_avg, tier_order.
    """
    df = rent_burden_table(t)
    tier_order = {label: i for i, (label, _, _) in enumerate(BURDEN_TIERS)}
    agg = (df.groupby("burden_tier").agg(
        n_las=("la_name", "count"),
        avg_median_pct=("median_rent_pct_income", "mean"),
        pct_tenants_50plus_avg=("pct_tenants_50plus", "mean"),
    ).reset_index())
    agg["tier_order"] = agg["burden_tier"].map(tier_order)
    return agg.sort_values("tier_order").reset_index(drop=True)


def county_rollup(t: Tables) -> pd.DataFrame:
    """Aggregate LA values to county level (simple mean across LAs in each county).

    Returns: county, median_rent_pct_income, pct_tenants_40plus,
             pct_tenants_45plus, pct_tenants_50plus, n_las.
    Attrs: year.
    """
    df = _prep(t)
    agg = (df.groupby("county").agg(
        median_rent_pct_income=("median_rent_pct_income", "mean"),
        pct_tenants_40plus=("pct_tenants_40plus", "mean"),
        pct_tenants_45plus=("pct_tenants_45plus", "mean"),
        pct_tenants_50plus=("pct_tenants_50plus", "mean"),
        n_las=("la_name", "count"),
    ).reset_index().sort_values("median_rent_pct_income", ascending=False))
    agg.attrs["year"] = int(df["year"].iloc[0]) if len(df) > 0 else None
    return agg


def national_summary(t: Tables) -> dict:
    """Headline national figures (weighted by LA, not by tenant count)."""
    df = _prep(t)
    return {
        "year": int(df["year"].iloc[0]),
        "n_las": len(df),
        "national_median_pct": round(float(df["median_rent_pct_income"].median()), 1),
        "national_mean_pct": round(float(df["median_rent_pct_income"].mean()), 1),
        "pct_las_above_40": round(100 * (df["median_rent_pct_income"] >= 40).mean(), 1),
        "avg_pct_tenants_50plus": round(float(df["pct_tenants_50plus"].mean()), 1),
        "highest_la": df.loc[df["median_rent_pct_income"].idxmax(), "la_name"],
        "highest_pct": round(float(df["median_rent_pct_income"].max()), 1),
        "lowest_la": df.loc[df["median_rent_pct_income"].idxmin(), "la_name"],
        "lowest_pct": round(float(df["median_rent_pct_income"].min()), 1),
    }


def worst_las(t: Tables, n: int = 10) -> pd.DataFrame:
    """Return the n most rent-burdened local authorities."""
    return rent_burden_table(t).head(n)


def best_las(t: Tables, n: int = 10) -> pd.DataFrame:
    """Return the n least rent-burdened local authorities."""
    df = rent_burden_table(t)
    return df.tail(n).sort_values("median_rent_pct_income").reset_index(drop=True)
