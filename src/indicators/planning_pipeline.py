"""Planning Permission Pipeline — Phase 2 Day 14.

Analyses residential planning permissions granted across Ireland's 8 NUTS3
regions (2018-2025) and the long-run national series back to 1975 to show
how the planning pipeline feeds the construction pipeline.

Key outputs:
  national_long_run(t)       → national units permitted annually 1975-latest
  regional_annual(t)         → 8 regions × years, units approved by type
  type_mix(t)                → national type split (apartments vs houses) over time
  region_comparison(t)       → latest-year region ranking
  pipeline_to_completion(t)  → permissions vs completions ratio, 2018-latest
  national_summary(t)        → dict with headline KPIs

Design notes:
  - planning_permissions: 8 NUTS2/planning regions, 2018-2025, 3 dwelling types
  - planning_permissions_national: 1975-latest, 2 types (Houses / Apartments)
  - completions_quarterly used for permissions→completions ratio
  - 'units' is total residential units approved; 'permissions' is grant count
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2025
BASE_YEAR = 2018


def national_long_run(t: Tables) -> pd.DataFrame:
    """National residential planning permissions (units) 1975-latest.

    Returns: year, houses, apartments, total, apartment_share_pct.
    Attrs: latest_year, latest_total, peak_year, peak_total.
    """
    df = t["planning_permissions_national"].copy()
    pivot = df.pivot_table(index="year", columns="dwelling_type", values="units", aggfunc="sum")
    pivot.columns.name = None
    pivot = pivot.reset_index()
    pivot = pivot.rename(columns={"Houses": "houses", "Apartments": "apartments"})
    for col in ["houses", "apartments"]:
        if col not in pivot.columns:
            pivot[col] = 0
    pivot["total"] = pivot["houses"].fillna(0) + pivot["apartments"].fillna(0)
    pivot["apartment_share_pct"] = 100 * pivot["apartments"].fillna(0) / pivot["total"]
    pivot = pivot.sort_values("year").reset_index(drop=True)
    latest = pivot.iloc[-1]
    peak_idx = pivot["total"].idxmax()
    pivot.attrs["latest_year"] = int(latest["year"])
    pivot.attrs["latest_total"] = int(latest["total"])
    pivot.attrs["peak_year"] = int(pivot.loc[peak_idx, "year"])
    pivot.attrs["peak_total"] = int(pivot.loc[peak_idx, "total"])
    return pivot


def regional_annual(t: Tables) -> pd.DataFrame:
    """Regional units approved per year, 2018-latest.

    Returns: region, year, apartments, houses, total_units.
    Attrs: latest_year, regions.
    """
    df = t["planning_permissions"].copy()
    type_map = {"Apartments": "apartments", "Multi development houses": "houses", "One off houses": "one_off"}
    df["type_key"] = df["dwelling_type"].map(type_map)
    pivot = df.pivot_table(index=["region", "year"], columns="type_key", values="units", aggfunc="sum")
    pivot.columns.name = None
    pivot = pivot.reset_index()
    for col in ["apartments", "houses", "one_off"]:
        if col not in pivot.columns:
            pivot[col] = 0
    pivot["total_units"] = pivot["apartments"].fillna(0) + pivot["houses"].fillna(0) + pivot["one_off"].fillna(0)
    pivot = pivot.sort_values(["region", "year"]).reset_index(drop=True)
    pivot.attrs["latest_year"] = int(pivot["year"].max())
    pivot.attrs["regions"] = sorted(pivot["region"].unique().tolist())
    return pivot


def type_mix(t: Tables) -> pd.DataFrame:
    """National annual type split (apartments vs houses) 2018-latest.

    Returns: year, apartments, houses_scheme, houses_one_off,
             total_units, apartment_share_pct.
    """
    df = t["planning_permissions"].copy()
    agg = df.groupby(["year", "dwelling_type"])["units"].sum().unstack(fill_value=0).reset_index()
    agg.columns.name = None
    agg = agg.rename(columns={
        "Apartments": "apartments",
        "Multi development houses": "houses_scheme",
        "One off houses": "houses_one_off",
    })
    agg["total_units"] = agg.get("apartments", 0) + agg.get("houses_scheme", 0) + agg.get("houses_one_off", 0)
    agg["apartment_share_pct"] = 100 * agg.get("apartments", 0) / agg["total_units"]
    return agg.sort_values("year").reset_index(drop=True)


def region_comparison(t: Tables) -> pd.DataFrame:
    """Latest-year region ranking by total units approved.

    Returns: region, total_units, apartments, houses, apartment_share_pct, rank.
    Attrs: year.
    """
    ra = regional_annual(t)
    latest_yr = ra["year"].max()
    df = ra[ra["year"] == latest_yr].copy()
    df["apartment_share_pct"] = 100 * df["apartments"].fillna(0) / df["total_units"]
    df["rank"] = df["total_units"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values("total_units", ascending=False).reset_index(drop=True)
    df.attrs["year"] = int(latest_yr)
    return df


def pipeline_to_completion(t: Tables) -> pd.DataFrame:
    """National permissions vs completions ratio, 2018-latest.

    A ratio > 1 means more units were approved than finished.
    Returns: year, permissions_units, completions, ratio.
    """
    perm = t["planning_permissions"].groupby("year")["units"].sum().reset_index()
    perm = perm.rename(columns={"units": "permissions_units"})
    comp = t["completions_quarterly"].groupby("year")["completions"].sum().reset_index()
    df = perm.merge(comp, on="year", how="inner")
    df = df[df["year"] >= BASE_YEAR]
    df["ratio"] = df["permissions_units"] / df["completions"]
    return df.sort_values("year").reset_index(drop=True)


def national_summary(t: Tables) -> dict:
    """Headline planning pipeline KPIs."""
    nlr = national_long_run(t)
    tm = type_mix(t)
    ptc = pipeline_to_completion(t)
    latest_tm = tm.iloc[-1]
    latest_ptc = ptc.iloc[-1] if not ptc.empty else {}
    return {
        "latest_year": nlr.attrs["latest_year"],
        "latest_units_permitted": nlr.attrs["latest_total"],
        "peak_year": nlr.attrs["peak_year"],
        "peak_units": nlr.attrs["peak_total"],
        "apartment_share_latest_pct": round(float(latest_tm["apartment_share_pct"]), 1),
        "permissions_to_completions_ratio": round(float(latest_ptc.get("ratio", 0)), 2),
    }
