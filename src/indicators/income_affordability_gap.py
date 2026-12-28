"""Income & Affordability Gap — Phase 2 Day 12.

Combines disposable household income (CSO) with RTB rents and the RTB
Residential Property Price Index to build rent-to-income and price-to-income
ratios at national and county level.

Key outputs:
  income_trend(t)              → national disposable income time series
  rent_income_ratio(t)         → county annual rent-to-income ratio
  price_income_index(t)        → national RPPI index vs income, 2010-latest
  county_affordability_gap(t)  → latest county: rent burden and income level
  national_summary(t)          → dict with headline KPIs

Design notes:
  - Household income is *per person* (not per household); we use
    disposable_income_per_person as the denominator for rent burden.
  - RTB rents: annual mean of quarterly 'All bedrooms / All property types'
    rows at county geography level.
  - RPPI: national index (geography='State', dwelling_type='all dwellings')
    normalised to 2016=100 to show real-terms price change alongside income.
  - Rent-to-income ratio = annual rent (12 × monthly) / (annual income per
    person × 2.5) where 2.5 approximates persons per household nationally.
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

PERSONS_PER_HH = 2.5
LATEST_INCOME_YEAR = 2024
BASE_YEAR = 2016


def income_trend(t: Tables) -> pd.DataFrame:
    """National disposable income per person, 2000-2024.

    Returns: year, disposable_income_per_person, total_income_per_person,
             income_change_pct.
    Attrs: latest_year, latest_income, change_since_2016_pct.
    """
    df = t["household_income_national"].copy()
    df = df[["year", "disposable_income_per_person", "total_income_per_person"]].copy()
    df = df.sort_values("year").reset_index(drop=True)
    df["income_change_pct"] = 100 * df["disposable_income_per_person"].pct_change()
    latest = df.loc[df["year"] == LATEST_INCOME_YEAR, "disposable_income_per_person"].squeeze()
    base = df.loc[df["year"] == BASE_YEAR, "disposable_income_per_person"].squeeze()
    df.attrs["latest_year"] = LATEST_INCOME_YEAR
    df.attrs["latest_income"] = round(float(latest), 0)
    df.attrs["change_since_2016_pct"] = round(100 * (float(latest) - float(base)) / float(base), 1)
    return df


def _county_annual_rents(t: Tables) -> pd.DataFrame:
    """Annual average monthly rent per county (all bedrooms, all property types)."""
    rents = t["rents_rtb"]
    mask = (
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
    )
    sub = rents[mask].copy()
    return (
        sub.groupby(["county", "year"])["avg_monthly_rent"]
        .mean()
        .reset_index()
        .rename(columns={"avg_monthly_rent": "avg_monthly_rent"})
    )


def rent_income_ratio(t: Tables) -> pd.DataFrame:
    """County annual rent-to-income ratio, 2016-2024.

    Ratio = (avg_monthly_rent × 12) / (disposable_income_per_person × PERSONS_PER_HH)
    Returns: county, year, avg_monthly_rent, annual_income_hh, rent_income_ratio.
    Attrs: latest_year.
    """
    rents = _county_annual_rents(t)
    income = t["household_income_county"][["county", "year", "disposable_income_per_person"]].copy()
    merged = rents.merge(income, on=["county", "year"], how="inner")
    merged = merged[merged["year"] >= BASE_YEAR]
    merged["annual_income_hh"] = merged["disposable_income_per_person"] * PERSONS_PER_HH
    merged["rent_income_ratio"] = (merged["avg_monthly_rent"] * 12) / merged["annual_income_hh"]
    merged = merged.sort_values(["county", "year"]).reset_index(drop=True)
    merged.attrs["latest_year"] = int(merged["year"].max())
    return merged


def price_income_index(t: Tables) -> pd.DataFrame:
    """National RPPI (all dwellings, national) vs disposable income, 2016-latest.

    Returns: year, rppi_index, income_index (2016=100), rppi_vs_income_ratio.
    Attrs: base_year, latest_year.
    """
    ppi = t["property_price_index"].copy()
    ppi["year"] = pd.to_datetime(ppi["period"]).dt.year
    # national 'all dwellings' or closest available
    national = ppi[ppi["geography"].str.contains("State|National|Ireland", case=False, na=False)]
    if national.empty:
        national = ppi  # fallback if geography labels differ
    national = national.groupby("year")["rppi_index"].mean().reset_index()
    national = national[national["year"] >= BASE_YEAR].sort_values("year")

    income = t["household_income_national"][["year", "disposable_income_per_person"]]
    income = income[income["year"] >= BASE_YEAR].copy()

    base_rppi = national.loc[national["year"] == BASE_YEAR, "rppi_index"].squeeze()
    base_income = income.loc[income["year"] == BASE_YEAR, "disposable_income_per_person"].squeeze()

    merged = national.merge(income, on="year", how="inner")
    merged["rppi_index_2016"] = 100 * merged["rppi_index"] / float(base_rppi)
    merged["income_index_2016"] = 100 * merged["disposable_income_per_person"] / float(base_income)
    merged["rppi_vs_income_ratio"] = merged["rppi_index_2016"] / merged["income_index_2016"]
    merged = merged[["year", "rppi_index_2016", "income_index_2016", "rppi_vs_income_ratio"]].copy()
    merged.attrs["base_year"] = BASE_YEAR
    merged.attrs["latest_year"] = int(merged["year"].max())
    return merged


def county_affordability_gap(t: Tables) -> pd.DataFrame:
    """Latest-year county affordability snapshot.

    Returns: county, avg_monthly_rent, disposable_income_per_person,
             annual_income_hh, rent_income_ratio, income_rank, rent_rank.
    Attrs: year.
    """
    rir = rent_income_ratio(t)
    latest_year = int(rir["year"].max())
    df = rir[rir["year"] == latest_year].copy()
    df["income_rank"] = df["disposable_income_per_person"].rank(ascending=False, method="min").astype(int)
    df["rent_rank"] = df["avg_monthly_rent"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values("rent_income_ratio", ascending=False).reset_index(drop=True)
    df.attrs["year"] = latest_year
    return df


def national_summary(t: Tables) -> dict:
    """Headline income and affordability gap KPIs."""
    inc = income_trend(t)
    rir = rent_income_ratio(t)
    gap = county_affordability_gap(t)
    pii = price_income_index(t)

    latest_rir = rir[rir["year"] == rir["year"].max()]
    latest_pii = pii.iloc[-1] if not pii.empty else {}

    return {
        "latest_income_year": LATEST_INCOME_YEAR,
        "national_disposable_income_per_person": inc.attrs["latest_income"],
        "income_change_since_2016_pct": inc.attrs["change_since_2016_pct"],
        "highest_rent_county": gap.iloc[0]["county"],
        "highest_rent_income_ratio": round(float(gap.iloc[0]["rent_income_ratio"]), 3),
        "lowest_rent_county": gap.iloc[-1]["county"],
        "avg_national_rent_income_ratio": round(float(latest_rir["rent_income_ratio"].mean()), 3),
        "rppi_vs_income_ratio_latest": round(float(latest_pii.get("rppi_vs_income_ratio", 0)), 2),
    }
