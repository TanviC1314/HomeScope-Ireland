"""Vacancy Deep-Dive — Phase 2 Day 17.

Combines three vacancy data sources to give a layered picture:
  1. vacancy_estimates (Q4 2022-2024): LA-level vacancy rate trend
  2. long_term_vacancy (Q4 2024): current long-term vacant dwellings
  3. vacancy_reasons_census: Census 2022 breakdown by reason (10 categories)

Key outputs:
  vacancy_trend(t)        → county Q4 vacancy rate 2022-2024
  county_comparison(t)    → latest county ranking: overall vs long-term vacancy
  vacancy_reasons(t)      → county reason breakdown as shares
  national_reasons(t)     → aggregated national reason shares
  county_snapshot(t)      → merged latest overview per county
  national_summary(t)     → dict with headline KPIs

Design notes:
  - vacancy_estimates rows: 31 LAs × 3 years (Q4 only); aggregated to 26 counties
  - long_term_vacancy rows: 31 LAs × 1 year (Q4 2024); aggregated to 26 counties
  - vacancy_reasons_census: 26 counties × 10 reasons = 260 rows
  - Long-term vacancy is a subset of total vacancy (only dwellings vacant > 12 months)
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2024


def _agg_to_county(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate LA-level vacancy to county, recomputing rate from components."""
    agg = df.groupby(["county", "year"]).agg(
        vacant_dwellings=("vacant_dwellings", "sum"),
        dwelling_stock=("dwelling_stock", "sum"),
    ).reset_index()
    agg["vacancy_rate_pct"] = 100 * agg["vacant_dwellings"] / agg["dwelling_stock"]
    return agg


def vacancy_trend(t: Tables) -> pd.DataFrame:
    """County vacancy rate Q4 2022, 2023, 2024.

    Returns: county, year, vacant_dwellings, dwelling_stock, vacancy_rate_pct,
             rate_change_pp (year-on-year change in percentage points).
    Attrs: latest_year.
    """
    df = _agg_to_county(t["vacancy_estimates"])
    df = df.sort_values(["county", "year"]).reset_index(drop=True)
    df["rate_change_pp"] = df.groupby("county")["vacancy_rate_pct"].diff()
    df.attrs["latest_year"] = LATEST_YEAR
    return df


def county_comparison(t: Tables) -> pd.DataFrame:
    """Latest county ranking: overall vacancy vs long-term vacancy.

    Returns: county, vacancy_rate_pct, long_term_vacant, dwelling_stock,
             long_term_rate_pct, long_term_share_of_vacant_pct.
    Attrs: year.
    """
    ve = _agg_to_county(t["vacancy_estimates"])
    overall = ve[ve["year"] == LATEST_YEAR].set_index("county")

    ltv_agg = t["long_term_vacancy"].groupby("county").agg(
        vacant_dwellings=("vacant_dwellings", "sum"),
        dwelling_stock=("dwelling_stock", "sum"),
    ).reset_index()
    ltv_agg["long_term_rate_pct"] = 100 * ltv_agg["vacant_dwellings"] / ltv_agg["dwelling_stock"]
    ltv = ltv_agg.set_index("county")

    result = pd.DataFrame(index=overall.index)
    result["county"] = overall.index
    result["vacancy_rate_pct"] = overall["vacancy_rate_pct"]
    result["long_term_vacant"] = ltv.reindex(overall.index)["vacant_dwellings"]
    result["dwelling_stock"] = overall["dwelling_stock"]
    result["long_term_rate_pct"] = ltv.reindex(overall.index)["long_term_rate_pct"]
    result["long_term_share_of_vacant_pct"] = (
        100 * result["long_term_vacant"] / (result["vacancy_rate_pct"] / 100 * result["dwelling_stock"])
    )
    result = result.sort_values("vacancy_rate_pct", ascending=False).reset_index(drop=True)
    result.attrs["year"] = LATEST_YEAR
    return result


def vacancy_reasons(t: Tables) -> pd.DataFrame:
    """County vacancy reason breakdown as share of total vacant.

    Returns: county, reason, vacant_dwellings, share_pct.
    Aggregates multiple LAs per county (Dublin=4, Galway=2) before computing shares.
    """
    df = t["vacancy_reasons_census"].copy()
    # Aggregate to county level (multiple LAs per county for Dublin/Galway)
    df = df.groupby(["county", "reason"])["vacant_dwellings"].sum().reset_index()
    totals = df.groupby("county")["vacant_dwellings"].transform("sum")
    df["share_pct"] = 100 * df["vacant_dwellings"] / totals
    return df.sort_values(["county", "vacant_dwellings"], ascending=[True, False]).reset_index(drop=True)


def national_reasons(t: Tables) -> pd.DataFrame:
    """National vacancy reason aggregation (Census 2022).

    Returns: reason, vacant_dwellings, share_pct (sorted descending).
    """
    df = t["vacancy_reasons_census"].copy()
    agg = df.groupby("reason")["vacant_dwellings"].sum().reset_index()
    total = agg["vacant_dwellings"].sum()
    agg["share_pct"] = 100 * agg["vacant_dwellings"] / total
    return agg.sort_values("share_pct", ascending=False).reset_index(drop=True)


def county_snapshot(t: Tables) -> pd.DataFrame:
    """Single-year county overview merging overall and long-term vacancy.

    Returns: county, vacancy_rate_pct, long_term_rate_pct,
             long_term_share_of_vacant_pct, top_reason, top_reason_pct.
    """
    cc = county_comparison(t).set_index("county")
    # top reason per county from Census
    reasons = vacancy_reasons(t)
    top = (
        reasons.sort_values("share_pct", ascending=False)
        .groupby("county")
        .first()
        .reset_index()[["county", "reason", "share_pct"]]
        .set_index("county")
    )
    df = pd.DataFrame(index=cc.index)
    df["county"] = cc.index
    df["vacancy_rate_pct"] = cc["vacancy_rate_pct"]
    df["long_term_rate_pct"] = cc["long_term_rate_pct"]
    df["long_term_share_of_vacant_pct"] = cc["long_term_share_of_vacant_pct"]
    df["top_reason"] = top.reindex(cc.index)["reason"]
    df["top_reason_pct"] = top.reindex(cc.index)["share_pct"].round(1)
    return df.reset_index(drop=True)


def national_summary(t: Tables) -> dict:
    """Headline vacancy KPIs."""
    ve = _agg_to_county(t["vacancy_estimates"])
    latest = ve[ve["year"] == LATEST_YEAR]
    nat_vacant = int(latest["vacant_dwellings"].sum())
    nat_stock = int(latest["dwelling_stock"].sum())
    nat_rate = round(100 * nat_vacant / nat_stock, 2)
    nr = national_reasons(t)
    top_reason = nr.iloc[0]["reason"]
    cc = county_comparison(t)
    ltv_total = int(t["long_term_vacancy"].groupby("county")["vacant_dwellings"].sum().sum())
    return {
        "year": LATEST_YEAR,
        "national_vacant_dwellings": nat_vacant,
        "national_vacancy_rate_pct": nat_rate,
        "long_term_vacant_total": ltv_total,
        "top_vacancy_reason": top_reason,
        "highest_vacancy_county": cc.iloc[0]["county"],
        "lowest_vacancy_county": cc.iloc[-1]["county"],
    }
