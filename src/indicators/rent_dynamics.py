"""Rent Dynamics Analysis — Phase 2 Day 18.

Analyses RTB rent data by bedroom count, property type and city/county
geography to show how rents differ across the market.

Key outputs:
  bedroom_comparison(t)   → county annual rents by bedroom size (1-bed to 4+)
  property_type_mix(t)    → national rent by property type over time
  city_vs_county(t)       → city-level rents vs county average
  rent_growth_by_size(t)  → % rent change since 2016 by bedroom count
  national_summary(t)     → dict with headline KPIs

Design notes:
  - rents_rtb has county (26) and city (5) geography types
  - Bedroom categories: 'One bed', 'Two bed', 'Three bed', 'Four plus bed',
    'All bedrooms' (the aggregate)
  - 'All property types' is the aggregate across detached/semi/terrace/apartment
  - Quarterly data; annual average = mean of available quarters
  - Base year for growth calculations: 2016
"""
from __future__ import annotations

from typing import Dict

import pandas as pd

Tables = Dict[str, pd.DataFrame]

LATEST_YEAR = 2024
BASE_YEAR = 2016
BEDROOM_ORDER = ["One bed", "Two bed", "Three bed", "Four plus bed"]


def _county_all_types(t: Tables) -> pd.DataFrame:
    """County × year × bedrooms, all property types combined."""
    rents = t["rents_rtb"]
    return rents[
        (rents["geography_type"] == "county")
        & (rents["property_type"] == "All property types")
        & (rents["bedrooms"].isin(["All bedrooms"] + BEDROOM_ORDER))
    ].copy()


def bedroom_comparison(t: Tables) -> pd.DataFrame:
    """County annual average rent by bedroom count.

    Returns: county, year, bedrooms, avg_monthly_rent.
    Attrs: latest_year.
    """
    df = _county_all_types(t)
    ann = df.groupby(["county", "year", "bedrooms"])["avg_monthly_rent"].mean().reset_index()
    ann = ann.sort_values(["county", "year", "bedrooms"]).reset_index(drop=True)
    ann.attrs["latest_year"] = LATEST_YEAR
    return ann


def property_type_mix(t: Tables) -> pd.DataFrame:
    """National annual average rent by property type (all bedrooms).

    Returns: year, property_type, avg_monthly_rent.
    Excludes 'Other flats' and 'All property types'.
    """
    rents = t["rents_rtb"]
    sub = rents[
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (~rents["property_type"].isin(["All property types", "Other flats"]))
    ]
    ann = sub.groupby(["year", "property_type"])["avg_monthly_rent"].mean().reset_index()
    return ann.sort_values(["year", "property_type"]).reset_index(drop=True)


def city_vs_county(t: Tables) -> pd.DataFrame:
    """City rents vs their host county, latest year.

    Returns: location, geography_type, county, year, avg_monthly_rent,
             vs_county_pct (% premium over county average).
    """
    rents = t["rents_rtb"]
    # City: all bedrooms, all types, latest year
    city = rents[
        (rents["geography_type"] == "city")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
        & (rents["year"] == LATEST_YEAR)
    ].groupby(["location", "county"])["avg_monthly_rent"].mean().reset_index()
    # County: all bedrooms, all types, latest year
    county = rents[
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
        & (rents["year"] == LATEST_YEAR)
    ].groupby("county")["avg_monthly_rent"].mean().reset_index()
    county_map = county.set_index("county")["avg_monthly_rent"]
    city["county_avg"] = city["county"].map(county_map)
    city["vs_county_pct"] = 100 * (city["avg_monthly_rent"] - city["county_avg"]) / city["county_avg"]
    city["year"] = LATEST_YEAR
    return city.sort_values("avg_monthly_rent", ascending=False).reset_index(drop=True)


def rent_growth_by_size(t: Tables) -> pd.DataFrame:
    """National % rent change from 2016 to 2024 by bedroom count.

    Returns: bedrooms, rent_2016, rent_2024, change_pct.
    """
    rents = t["rents_rtb"]
    sub = rents[
        (rents["geography_type"] == "county")
        & (rents["property_type"] == "All property types")
        & (rents["bedrooms"].isin(BEDROOM_ORDER))
    ]
    ann = sub.groupby(["year", "bedrooms"])["avg_monthly_rent"].mean().reset_index()
    base = ann[ann["year"] == BASE_YEAR].set_index("bedrooms")["avg_monthly_rent"].rename("rent_2016")
    latest = ann[ann["year"] == LATEST_YEAR].set_index("bedrooms")["avg_monthly_rent"].rename("rent_2024")
    df = pd.concat([base, latest], axis=1).dropna()
    df["change_pct"] = 100 * (df["rent_2024"] - df["rent_2016"]) / df["rent_2016"]
    df = df.reset_index().rename(columns={"bedrooms": "bedrooms"})
    # Sort by BEDROOM_ORDER
    order = {b: i for i, b in enumerate(BEDROOM_ORDER)}
    df["_order"] = df["bedrooms"].map(order)
    return df.sort_values("_order").drop(columns="_order").reset_index(drop=True)


def national_summary(t: Tables) -> dict:
    """Headline rent dynamics KPIs."""
    rents = t["rents_rtb"]
    nat_latest = rents[
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
        & (rents["year"] == LATEST_YEAR)
    ]["avg_monthly_rent"].mean()
    nat_base = rents[
        (rents["geography_type"] == "county")
        & (rents["bedrooms"] == "All bedrooms")
        & (rents["property_type"] == "All property types")
        & (rents["year"] == BASE_YEAR)
    ]["avg_monthly_rent"].mean()
    gb = rent_growth_by_size(t)
    highest_growth_row = gb.loc[gb["change_pct"].idxmax()] if not gb.empty else {}
    cc = city_vs_county(t)
    return {
        "avg_national_rent_2024": round(float(nat_latest), 0),
        "avg_national_rent_2016": round(float(nat_base), 0),
        "national_rent_change_pct": round(100 * (float(nat_latest) - float(nat_base)) / float(nat_base), 1),
        "highest_growth_bedroom": highest_growth_row.get("bedrooms", ""),
        "highest_growth_pct": round(float(highest_growth_row.get("change_pct", 0)), 1),
        "city_with_highest_premium": cc.iloc[0]["location"] if not cc.empty else "",
    }
