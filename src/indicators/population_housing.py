"""Population vs Housing Supply — Phase 2 Day 15.

Compares county population growth rates (CSO estimates 2017-2026) with
housing completions to identify counties where supply is falling behind
demographic demand.

Key outputs:
  population_trend(t)        → county population 2017-2026 with annual change
  supply_vs_demand(t)        → county completions per 1,000 new residents
  housing_stress_index(t)    → county composite: low supply vs high growth
  national_population(t)     → national long-run population (Census) since 1971
  national_summary(t)        → dict with headline KPIs

Design notes:
  - population_county_estimates: 26 counties × 2017-2026, annual estimates
  - completions_quarterly: aggregated to annual county completions
  - housing_stress_index: low completions per 1000 residents + high pop growth
    → higher stress score (0-100 relative scale)
  - population_census: decadal census series for long-run comparison
"""
from __future__ import annotations

from typing import Dict

import pandas as pd
import numpy as np

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2026


def population_trend(t: Tables) -> pd.DataFrame:
    """County annual population with absolute and % change, 2017-2026.

    Returns: county, year, population, change_abs, change_pct.
    Attrs: latest_year, national_population.
    """
    df = t["population_county_estimates"].copy()
    df = df.sort_values(["county", "year"]).reset_index(drop=True)
    df["change_abs"] = df.groupby("county")["population"].diff()
    df["change_pct"] = 100 * df.groupby("county")["population"].pct_change()
    national = df[df["year"] == LATEST_YEAR]["population"].sum()
    df.attrs["latest_year"] = LATEST_YEAR
    df.attrs["national_population"] = int(national)
    return df


def supply_vs_demand(t: Tables) -> pd.DataFrame:
    """County completions per 1,000 new residents, 2018-latest.

    A higher ratio = supply keeping pace with growth.
    Returns: county, year, completions, pop_growth, completions_per_1000_new.
    Attrs: latest_year.
    """
    comp = t["completions_quarterly"].groupby(["county", "year"])["completions"].sum().reset_index()
    pop = t["population_county_estimates"].copy()
    pop["pop_growth"] = pop.groupby("county")["population"].diff()
    merged = comp.merge(pop[["county", "year", "pop_growth"]], on=["county", "year"], how="inner")
    merged = merged[merged["year"] >= 2018]
    merged["completions_per_1000_new"] = np.where(
        merged["pop_growth"] > 0,
        1000 * merged["completions"] / merged["pop_growth"],
        np.nan,
    )
    merged = merged.sort_values(["county", "year"]).reset_index(drop=True)
    merged.attrs["latest_year"] = int(merged["year"].max())
    return merged


def housing_stress_index(t: Tables) -> pd.DataFrame:
    """County housing stress index (latest available year).

    Stress = high population growth + low completions per 1,000 residents.
    Returns: county, population_growth_pct, completions_per_1000_pop,
             stress_score (0-100, 100 = highest stress), stress_rank.
    Attrs: year.
    """
    pop = t["population_county_estimates"].copy()
    pop = pop.sort_values(["county", "year"])
    # Use last 3 years of growth rate average for stability
    pop["change_pct"] = 100 * pop.groupby("county")["population"].pct_change()
    latest_pop = pop[pop["year"] == LATEST_YEAR].set_index("county")
    avg_growth = pop[pop["year"] >= 2023].groupby("county")["change_pct"].mean()

    comp = t["completions_quarterly"].groupby(["county", "year"])["completions"].sum().reset_index()
    latest_comp_yr = int(comp["year"].max())
    latest_comp = comp[comp["year"] == latest_comp_yr].set_index("county")

    result = pd.DataFrame(index=avg_growth.index)
    result["county"] = avg_growth.index
    result["population_growth_pct"] = avg_growth.round(2)
    result["completions"] = latest_comp.reindex(avg_growth.index)["completions"].fillna(0)
    result["population"] = latest_pop.reindex(avg_growth.index)["population"]
    result["completions_per_1000_pop"] = 1000 * result["completions"] / result["population"]

    # Stress = normalised (growth - supply); higher = more stress
    g = result["population_growth_pct"]
    s = result["completions_per_1000_pop"]
    result["stress_raw"] = (g - g.min()) / (g.max() - g.min()) - (s - s.min()) / (s.max() - s.min())
    result["stress_score"] = 100 * (result["stress_raw"] - result["stress_raw"].min()) / (
        result["stress_raw"].max() - result["stress_raw"].min()
    )
    result["stress_rank"] = result["stress_score"].rank(ascending=False, method="min").astype(int)
    result = result.drop(columns=["stress_raw"])
    result = result.sort_values("stress_score", ascending=False).reset_index(drop=True)
    result.attrs["year"] = int(LATEST_YEAR)
    return result


def national_population(t: Tables) -> pd.DataFrame:
    """National population by Census year, 1971-2022.

    Returns: census_year, population, pct_change.
    """
    df = t["population_census"].copy()
    nat = df.groupby("census_year")["population"].sum().reset_index()
    nat = nat.rename(columns={"census_year": "year"})
    nat = nat.sort_values("year").reset_index(drop=True)
    nat["pct_change"] = 100 * nat["population"].pct_change()
    return nat


def national_summary(t: Tables) -> dict:
    """Headline population vs housing supply KPIs."""
    pt = population_trend(t)
    svd = supply_vs_demand(t)
    hsi = housing_stress_index(t)
    latest_svd = svd[svd["year"] == svd["year"].max()]
    return {
        "national_population": pt.attrs["national_population"],
        "latest_population_year": LATEST_YEAR,
        "fastest_growing_county": (
            pt[pt["year"] == LATEST_YEAR].sort_values("change_pct", ascending=False).iloc[0]["county"]
        ),
        "highest_stress_county": hsi.iloc[0]["county"],
        "avg_completions_per_1000_new": round(
            float(latest_svd["completions_per_1000_new"].dropna().mean()), 1
        ),
    }
