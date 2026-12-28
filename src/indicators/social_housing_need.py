"""Social Housing Need Tracker — Phase 2 Day 11.

Tracks the number of households with children on the social housing waiting
list by county, 2016-2024 (gap years 2018-2019 are absent in the DHPLG data).

Key outputs:
  national_trend(t)       → annual national total + change %
  county_ranking(t)       → latest-year ranking with per-1000-HH rate
  change_analysis(t)      → peak year, latest, % change from peak
  county_trend(t, county) → multi-year series for a single county
  national_summary(t)     → dict with headline KPIs

Design notes:
  - social_housing_need has 26 counties × 7 years = 182 rows
  - households_census is used to normalise by HH count (closest census year)
  - 'households_with_children_in_need' is a subset of total social housing need
    (families with children; it understates total list size)
  - Years available: 2016, 2017, 2020, 2021, 2022, 2023, 2024
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2024
HH_CENSUS_YEARS = [2016, 2022]


def _hh_lookup(t: Tables) -> dict:
    """Return {county: households} for 2022 (Census) normalisation."""
    hh = t["households_census"]
    hh22 = hh[hh["census_year"] == 2022].set_index("county")["households"]
    return hh22.to_dict()


def national_trend(t: Tables) -> pd.DataFrame:
    """National annual social housing need total (households with children).

    Returns: year, total_households, change_abs, change_pct.
    Attrs: latest_year, latest_total, change_since_2016_pct.
    """
    df = t["social_housing_need"].copy()
    agg = df.groupby("year")["households_with_children_in_need"].sum().reset_index()
    agg = agg.rename(columns={"households_with_children_in_need": "total_households"})
    agg = agg.sort_values("year").reset_index(drop=True)
    agg["change_abs"] = agg["total_households"].diff()
    agg["change_pct"] = 100 * agg["total_households"].pct_change()
    latest = agg.loc[agg["year"] == LATEST_YEAR, "total_households"].squeeze()
    base = agg.loc[agg["year"] == 2016, "total_households"].squeeze()
    agg.attrs["latest_year"] = LATEST_YEAR
    agg.attrs["latest_total"] = int(latest) if hasattr(latest, "__int__") else int(latest.iloc[0])
    agg.attrs["change_since_2016_pct"] = round(
        100 * (float(latest) - float(base)) / float(base), 1
    )
    return agg


def county_ranking(t: Tables) -> pd.DataFrame:
    """County ranking by households with children in social housing need (latest year).

    Returns: county, households_in_need, hh_total (Census 2022),
             need_per_1000_hh, rank.
    Attrs: year.
    """
    df = t["social_housing_need"]
    latest = df[df["year"] == LATEST_YEAR].copy()
    hh_map = _hh_lookup(t)
    latest["hh_total"] = latest["county"].map(hh_map)
    latest["need_per_1000_hh"] = 1000 * latest["households_with_children_in_need"] / latest["hh_total"]
    latest = latest.rename(columns={"households_with_children_in_need": "households_in_need"})
    latest = latest[["county", "households_in_need", "hh_total", "need_per_1000_hh"]]
    latest["rank"] = latest["households_in_need"].rank(ascending=False, method="min").astype(int)
    latest = latest.sort_values("households_in_need", ascending=False).reset_index(drop=True)
    latest.attrs["year"] = LATEST_YEAR
    return latest


def change_analysis(t: Tables) -> pd.DataFrame:
    """County-level need at peak year, 2016, and latest; change from peak.

    Returns: county, need_2016, need_peak, peak_year, need_latest,
             change_from_peak_pct, change_since_2016_pct.
    """
    df = t["social_housing_need"].copy()
    df = df.rename(columns={"households_with_children_in_need": "n"})

    base = df[df["year"] == 2016].set_index("county")["n"].rename("need_2016")
    peak = df.loc[df.groupby("county")["n"].idxmax(), ["county", "year", "n"]]
    peak = peak.set_index("county")
    latest = df[df["year"] == LATEST_YEAR].set_index("county")["n"].rename("need_latest")

    result = pd.DataFrame(index=base.index)
    result["county"] = base.index
    result["need_2016"] = base
    result["need_peak"] = peak["n"]
    result["peak_year"] = peak["year"].astype(int)
    result["need_latest"] = latest
    result["change_from_peak_pct"] = 100 * (result["need_latest"] - result["need_peak"]) / result["need_peak"]
    result["change_since_2016_pct"] = 100 * (result["need_latest"] - result["need_2016"]) / result["need_2016"]
    return result.reset_index(drop=True)


def county_trend(t: Tables, county: str) -> pd.DataFrame:
    """Single-county time series of social housing need.

    Returns: year, households_in_need, change_pct.
    """
    df = t["social_housing_need"]
    subset = df[df["county"] == county].copy()
    if subset.empty:
        raise ValueError(f"County not found: {county!r}")
    subset = subset.rename(columns={"households_with_children_in_need": "households_in_need"})
    subset = subset.sort_values("year").reset_index(drop=True)
    subset["change_pct"] = 100 * subset["households_in_need"].pct_change()
    return subset[["year", "households_in_need", "change_pct"]]


def national_summary(t: Tables) -> dict:
    """Headline social housing need KPIs."""
    nat = national_trend(t)
    ranking = county_ranking(t)
    ca = change_analysis(t)
    all_improvements = ca[ca["change_since_2016_pct"] < 0]
    return {
        "latest_year": LATEST_YEAR,
        "latest_national_total": nat.attrs["latest_total"],
        "change_since_2016_pct": nat.attrs["change_since_2016_pct"],
        "highest_county": ranking.iloc[0]["county"],
        "highest_county_need": int(ranking.iloc[0]["households_in_need"]),
        "highest_county_rate_per_1000": round(float(ranking.iloc[0]["need_per_1000_hh"]), 1),
        "lowest_county": ranking.iloc[-1]["county"],
        "n_counties_improved_since_2016": len(all_improvements),
    }
