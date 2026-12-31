"""Household Formation & Size Trends — Phase 2 Day 19.

Analyses the long-run decline in average household size and the growth in
household numbers relative to population (Census 1971-2022).

Smaller households mean more dwellings are needed to house the same population,
driving structural demand independent of population growth.

Key outputs:
  national_hh_trend(t)      → national households, avg size, 1971-2022
  county_hh_size(t)         → county average household size over time
  size_decline_rate(t)      → county rate of decline in avg household size
  hh_vs_population(t)       → households grew faster than population?
  implied_demand(t)         → dwellings needed if 1971 household size still held
  national_summary(t)       → dict with headline KPIs

Design notes:
  - households_census: 26 counties × 8 census years = 208 rows
  - population_census: 26 counties × multiple census years; we match to
    household years for ratio analysis
  - Implied demand: if avg HH size were still 4.0 (approx 1971 national avg),
    today's population would need fewer dwellings. The gap = additional demand
    created purely by household size decline.
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

CENSUS_YEARS = [1971, 1981, 1991, 2002, 2006, 2011, 2016, 2022]
BASE_YEAR = 1971


def national_hh_trend(t: Tables) -> pd.DataFrame:
    """National households and avg household size, 1971-2022.

    Returns: census_year, households, persons_in_households, avg_household_size,
             hh_growth_pct, size_change_pp.
    Attrs: latest_avg_size, size_decline_since_1971, latest_households.
    """
    df = t["households_census"].groupby("census_year").agg(
        households=("households", "sum"),
        persons_in_households=("persons_in_households", "sum"),
    ).reset_index()
    df["avg_household_size"] = df["persons_in_households"] / df["households"]
    df = df.sort_values("census_year").reset_index(drop=True)
    df["hh_growth_pct"] = 100 * df["households"].pct_change()
    df["size_change_pp"] = df["avg_household_size"].diff()
    base_size = float(df.loc[df["census_year"] == BASE_YEAR, "avg_household_size"].squeeze())
    latest_size = float(df.iloc[-1]["avg_household_size"])
    df.attrs["latest_avg_size"] = round(latest_size, 3)
    df.attrs["size_decline_since_1971"] = round(base_size - latest_size, 3)
    df.attrs["latest_households"] = int(df.iloc[-1]["households"])
    return df


def county_hh_size(t: Tables) -> pd.DataFrame:
    """County average household size, 1971-2022.

    Returns: county, census_year, avg_household_size.
    """
    df = t["households_census"].copy()
    return df[["county", "census_year", "avg_household_size"]].sort_values(
        ["county", "census_year"]
    ).reset_index(drop=True)


def size_decline_rate(t: Tables) -> pd.DataFrame:
    """County household size change between 1971 and 2022.

    Returns: county, size_1971, size_2022, decline_abs, decline_pct,
             fastest_decline (bool: top-10 counties by decline).
    """
    df = t["households_census"].copy()
    s71 = df[df["census_year"] == 1971].set_index("county")["avg_household_size"]
    s22 = df[df["census_year"] == 2022].set_index("county")["avg_household_size"]
    counties = s71.index.intersection(s22.index)
    result = pd.DataFrame(index=counties)
    result["county"] = counties
    result["size_1971"] = s71.reindex(counties)
    result["size_2022"] = s22.reindex(counties)
    result["decline_abs"] = result["size_1971"] - result["size_2022"]
    result["decline_pct"] = 100 * result["decline_abs"] / result["size_1971"]
    result["fastest_decline"] = result["decline_abs"].rank(ascending=False) <= 10
    return result.sort_values("decline_abs", ascending=False).reset_index(drop=True)


def hh_vs_population(t: Tables) -> pd.DataFrame:
    """National households vs population growth indexed to 1971=100.

    Returns: census_year, hh_index, population_index.
    Attrs: hh_growth_vs_pop_2022.
    """
    hh = t["households_census"].groupby("census_year")["households"].sum().reset_index()
    pop = t["population_census"].groupby("census_year")["population"].sum().reset_index()
    df = hh.merge(pop, on="census_year", how="inner")
    base_hh = float(df.loc[df["census_year"] == BASE_YEAR, "households"].squeeze())
    base_pop = float(df.loc[df["census_year"] == BASE_YEAR, "population"].squeeze())
    df["hh_index"] = 100 * df["households"] / base_hh
    df["population_index"] = 100 * df["population"] / base_pop
    df.attrs["hh_growth_vs_pop_2022"] = round(
        float(df.iloc[-1]["hh_index"]) - float(df.iloc[-1]["population_index"]), 1
    )
    return df.sort_values("census_year").reset_index(drop=True)


def implied_demand(t: Tables) -> pd.DataFrame:
    """Dwellings needed in each census year if avg HH size stayed at 1971 level.

    Returns: census_year, actual_hh, population, hh_at_1971_size,
             additional_hh_vs_1971_size.
    Attrs: additional_hh_2022.
    """
    hh = national_hh_trend(t)
    base_size = float(hh.loc[hh["census_year"] == BASE_YEAR, "avg_household_size"].squeeze())
    df = hh[["census_year", "households", "persons_in_households"]].copy()
    df = df.rename(columns={"households": "actual_hh", "persons_in_households": "population"})
    df["hh_at_1971_size"] = df["population"] / base_size
    df["additional_hh_vs_1971_size"] = df["actual_hh"] - df["hh_at_1971_size"]
    df.attrs["additional_hh_2022"] = int(df.iloc[-1]["additional_hh_vs_1971_size"])
    return df.sort_values("census_year").reset_index(drop=True)


def national_summary(t: Tables) -> dict:
    """Headline household formation KPIs."""
    nat = national_hh_trend(t)
    hvp = hh_vs_population(t)
    imp = implied_demand(t)
    return {
        "latest_avg_household_size": nat.attrs["latest_avg_size"],
        "avg_size_1971": round(float(nat.loc[nat["census_year"] == BASE_YEAR, "avg_household_size"].squeeze()), 2),
        "size_decline_since_1971": nat.attrs["size_decline_since_1971"],
        "total_households_2022": nat.attrs["latest_households"],
        "hh_growth_outpaced_pop_by_pp": hvp.attrs["hh_growth_vs_pop_2022"],
        "additional_hh_due_to_size_decline": imp.attrs["additional_hh_2022"],
    }
