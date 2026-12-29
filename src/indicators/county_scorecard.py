"""County Housing Scorecard — Phase 2 Day 16.

Aggregates key indicators from multiple modules into a single county-level
league table, giving policymakers a quick composite view of each county's
housing situation across five dimensions.

Dimensions (each scored 0-10, equal weight):
  1. Supply adequacy      — completions per 1,000 residents (higher = better)
  2. Affordability        — inverse of rent-to-income ratio (lower rent burden = better)
  3. Vacancy utilisation  — inverse of vacancy rate (lower vacancy = better use of stock)
  4. Social housing need  — inverse of need per 1,000 HH (lower need = better)
  5. Population growth    — population growth rate (higher growth = more demand pressure)

Overall score = simple average of 5 dimension scores.
Higher = better performing county (more supply, more affordable, etc.).

Design notes:
  - Each dimension is min-max normalised to 0-10 across the 26 counties.
  - Dimensions 1-2 and 5: higher raw value → higher score.
  - Dimensions 3-4: lower raw value → higher score (inverted).
  - Data sources: completions_quarterly (latest year), rents_rtb + household_income
    (latest), housing_stock_census (2022), social_housing_need (2024),
    population_county_estimates (latest).
"""
from __future__ import annotations

from typing import Dict, Tuple

import pandas as pd
import numpy as np

Tables = Dict[str, pd.DataFrame]

DIMENSIONS = [
    "supply_score",
    "affordability_score",
    "vacancy_score",
    "social_need_score",
    "growth_score",
]

PERSONS_PER_HH = 2.5


def _minmax(series: pd.Series, invert: bool = False) -> pd.Series:
    lo, hi = series.min(), series.max()
    if hi == lo:
        return pd.Series(5.0, index=series.index)
    normalised = (series - lo) / (hi - lo)
    return 10 * (1 - normalised if invert else normalised)


def _supply_raw(t: Tables) -> pd.Series:
    comp = t["completions_quarterly"].groupby(["county", "year"])["completions"].sum().reset_index()
    latest_yr = comp["year"].max()
    comp_latest = comp[comp["year"] == latest_yr].set_index("county")["completions"]
    pop = t["population_county_estimates"]
    pop_latest = pop[pop["year"] == pop["year"].max()].set_index("county")["population"]
    return (1000 * comp_latest / pop_latest).dropna()


def _affordability_raw(t: Tables) -> pd.Series:
    rents = t["rents_rtb"]
    mask = (
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
    )
    sub = rents[mask]
    latest_yr = sub["year"].max()
    avg_rent = sub[sub["year"] == latest_yr].groupby("county")["avg_monthly_rent"].mean()
    income = t["household_income_county"]
    income_latest = income[income["year"] == income["year"].max()].set_index("county")["disposable_income_per_person"]
    annual_income_hh = income_latest * PERSONS_PER_HH
    ratio = (avg_rent * 12) / annual_income_hh
    return ratio.dropna()


def _vacancy_raw(t: Tables) -> pd.Series:
    hs = t["housing_stock_census"]
    latest = hs[hs["census_year"] == 2022].groupby("county")["vacancy_rate_pct"].mean()
    return latest.dropna()


def _social_need_raw(t: Tables) -> pd.Series:
    shn = t["social_housing_need"]
    latest_yr = shn["year"].max()
    need = shn[shn["year"] == latest_yr].set_index("county")["households_with_children_in_need"]
    hh = t["households_census"]
    hh22 = hh[hh["census_year"] == 2022].set_index("county")["households"]
    return (1000 * need / hh22).dropna()


def _growth_raw(t: Tables) -> pd.Series:
    pop = t["population_county_estimates"].copy()
    pop = pop.sort_values(["county", "year"])
    pop["change_pct"] = 100 * pop.groupby("county")["population"].pct_change()
    latest_yr = pop["year"].max()
    return pop[pop["year"] == latest_yr].set_index("county")["change_pct"].dropna()


def scorecard(t: Tables) -> pd.DataFrame:
    """Full county housing scorecard with 5 dimension scores and overall.

    Returns: county, supply_score, affordability_score, vacancy_score,
             social_need_score, growth_score, overall_score, rank.
    Attrs: data_notes.
    """
    supply = _supply_raw(t)
    afford = _affordability_raw(t)
    vacancy = _vacancy_raw(t)
    need = _social_need_raw(t)
    growth = _growth_raw(t)

    counties = sorted(
        set(supply.index) & set(afford.index) & set(vacancy.index) & set(need.index) & set(growth.index)
    )

    df = pd.DataFrame(index=counties)
    df["county"] = counties
    # Supply: higher is better
    df["supply_score"] = _minmax(supply.reindex(counties))
    # Affordability: lower ratio is better (invert)
    df["affordability_score"] = _minmax(afford.reindex(counties), invert=True)
    # Vacancy: lower vacancy rate = more occupied stock (invert)
    df["vacancy_score"] = _minmax(vacancy.reindex(counties), invert=True)
    # Social need per 1000 HH: lower is better (invert)
    df["social_need_score"] = _minmax(need.reindex(counties), invert=True)
    # Population growth: higher growth = more demand pressure (invert — lower growth = less stress)
    df["growth_score"] = _minmax(growth.reindex(counties), invert=True)

    df["overall_score"] = df[DIMENSIONS].mean(axis=1).round(2)
    df["rank"] = df["overall_score"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values("overall_score", ascending=False).reset_index(drop=True)
    df.attrs["data_notes"] = (
        "Supply: completions/1000 pop; Affordability: inverse rent-to-income ratio; "
        "Vacancy: inverse vacancy rate (Census 2022); Social need: inverse need/1000 HH; "
        "Growth: inverse pop growth rate (lower growth = less demand pressure)."
    )
    return df


def dimension_summary(t: Tables) -> pd.DataFrame:
    """National averages per dimension.

    Returns: dimension, label, national_avg_score.
    """
    sc = scorecard(t)
    rows = [
        ("supply_score", "Supply adequacy"),
        ("affordability_score", "Affordability"),
        ("vacancy_score", "Vacancy utilisation"),
        ("social_need_score", "Social housing need"),
        ("growth_score", "Population pressure"),
    ]
    result = pd.DataFrame(
        [{"dimension": d, "label": l, "national_avg_score": round(sc[d].mean(), 2)} for d, l in rows]
    )
    return result
