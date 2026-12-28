"""Tenure & Housing Stock Composition — Phase 2 Day 10.

Analyses the split of households by tenure type (owner-occupied, private
rented, LA/council rented, voluntary body rented) and the change in housing
stock between Census 2016 and Census 2022.

Key outputs:
  tenure_shares(t)         → county-level tenure percentages (Census 2022)
  tenure_national(t)       → national aggregate tenure breakdown
  stock_change(t)          → county housing stock 2016→2022 (absolute + %)
  vacancy_by_stock(t)      → census vacancy rate per county, both years
  renting_pressure(t)      → renting vs owner-occupied change, 2016→2022
  national_summary(t)      → headline national figures dict

Design notes:
  - tenure_census has one year (2022); 8 tenure categories per county
  - 'All types of occupancy' row is the total — excluded from share calcs
  - housing_stock_census has 2016 and 2022, one row per LA/county
  - Rented from private landlord is the main private-rent category
  - Rented from a local authority = council/social rented
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

Tables = Dict[str, pd.DataFrame]

TENURE_DISPLAY = {
    "Owner occupied with loan or mortgage": "Owner (mortgaged)",
    "Owner occupied without loan or mortgage": "Owner (outright)",
    "Rented from private landlord": "Private rented",
    "Rented from a local authority": "Local authority rented",
    "Rented from a voluntary body": "Voluntary body rented",
    "Occupied free of rent": "Free of rent",
    "Not stated": "Not stated",
}

OWNER_TYPES = {"Owner occupied with loan or mortgage", "Owner occupied without loan or mortgage"}
RENTED_TYPES = {"Rented from private landlord", "Rented from a local authority", "Rented from a voluntary body"}
SOCIAL_TYPES = {"Rented from a local authority", "Rented from a voluntary body"}


def tenure_shares(t: Tables) -> pd.DataFrame:
    """County-level tenure breakdown as shares, Census 2022.

    Returns: county, tenure_type (display label), households, pct_of_total.
    Excludes 'All types of occupancy' (totals) and 'Not stated'.
    Attrs: census_year.
    """
    df = t["tenure_census"].copy()
    df = df[~df["tenure"].isin(["All types of occupancy", "Not stated"])]
    totals = (t["tenure_census"]
              .query("tenure == 'All types of occupancy'")
              .set_index("county")["households"])
    df = df.merge(totals.rename("total"), left_on="county", right_index=True)
    df["pct_of_total"] = 100 * df["households"] / df["total"]
    df["tenure_type"] = df["tenure"].map(TENURE_DISPLAY)
    df = df[["county", "tenure_type", "households", "pct_of_total"]].copy()
    df.attrs["census_year"] = 2022
    return df


def tenure_national(t: Tables) -> pd.DataFrame:
    """National aggregate tenure breakdown as absolute households and shares.

    Returns: tenure_type, households, pct_of_total, group (Owner/Rented/Other).
    Attrs: census_year, total_households.
    """
    df = t["tenure_census"].query("tenure != 'All types of occupancy'").copy()
    agg = df.groupby("tenure")["households"].sum().reset_index()
    total = agg.loc[agg["tenure"] != "Not stated", "households"].sum()
    agg = agg[agg["tenure"] != "Not stated"]
    agg["pct_of_total"] = 100 * agg["households"] / total
    agg["tenure_type"] = agg["tenure"].map(TENURE_DISPLAY)
    agg["group"] = agg["tenure"].apply(
        lambda t: "Owner-occupied" if t in OWNER_TYPES
        else ("Rented" if t in RENTED_TYPES else "Other")
    )
    agg = agg.sort_values("households", ascending=False).reset_index(drop=True)
    agg.attrs["census_year"] = 2022
    agg.attrs["total_households"] = int(total)
    return agg


def stock_change(t: Tables) -> pd.DataFrame:
    """Housing stock change per county, Census 2016 to 2022.

    Returns: county, stock_2016, stock_2022, change_abs, change_pct,
             occupied_2016, occupied_2022, occupied_change_pct,
             vacancy_rate_2016, vacancy_rate_2022, vacancy_change_pp.
    Attrs: total_stock_2016, total_stock_2022, national_change_pct.
    """
    hs = t["housing_stock_census"].copy()
    # Aggregate to county level (Dublin has 4 LAs, Galway has 2)
    agg_cols = ["total_stock", "occupied", "temporarily_absent", "vacant", "holiday_home"]
    s16 = hs[hs["census_year"] == 2016].groupby("county")[agg_cols].sum()
    s22 = hs[hs["census_year"] == 2022].groupby("county")[agg_cols].sum()
    # Recompute vacancy rate from aggregated values
    s16["vacancy_rate_pct"] = 100 * s16["vacant"] / s16["total_stock"]
    s22["vacancy_rate_pct"] = 100 * s22["vacant"] / s22["total_stock"]
    counties = s16.index.intersection(s22.index)
    df = pd.DataFrame({"county": counties}, index=counties)
    df["stock_2016"] = s16.loc[counties, "total_stock"]
    df["stock_2022"] = s22.loc[counties, "total_stock"]
    df["change_abs"] = df["stock_2022"] - df["stock_2016"]
    df["change_pct"] = 100 * df["change_abs"] / df["stock_2016"]
    df["occupied_2016"] = s16.loc[counties, "occupied"]
    df["occupied_2022"] = s22.loc[counties, "occupied"]
    df["occupied_change_pct"] = 100 * (df["occupied_2022"] - df["occupied_2016"]) / df["occupied_2016"]
    df["vacancy_rate_2016"] = s16.loc[counties, "vacancy_rate_pct"]
    df["vacancy_rate_2022"] = s22.loc[counties, "vacancy_rate_pct"]
    df["vacancy_change_pp"] = df["vacancy_rate_2022"] - df["vacancy_rate_2016"]
    df = df.reset_index(drop=True).sort_values("change_pct", ascending=False)
    df.attrs["total_stock_2016"] = int(df["stock_2016"].sum())
    df.attrs["total_stock_2022"] = int(df["stock_2022"].sum())
    df.attrs["national_change_pct"] = round(
        100 * (df["stock_2022"].sum() - df["stock_2016"].sum()) / df["stock_2016"].sum(), 1
    )
    return df


def renting_pressure(t: Tables) -> pd.DataFrame:
    """County-level owner vs rented shares from Census 2022.

    Returns: county, owner_pct, private_rented_pct, social_rented_pct,
             total_rented_pct, rented_rank.
    Attrs: census_year.
    """
    shares = tenure_shares(t)

    def _pct(county_df: pd.DataFrame, tenure_set: set) -> float:
        return county_df.loc[county_df["tenure_type"].isin(
            {TENURE_DISPLAY[k] for k in tenure_set if k in TENURE_DISPLAY}
        ), "pct_of_total"].sum()

    result = []
    for county, grp in shares.groupby("county"):
        result.append({
            "county": county,
            "owner_pct": _pct(grp, OWNER_TYPES),
            "private_rented_pct": float(
                grp.loc[grp["tenure_type"] == "Private rented", "pct_of_total"].sum()),
            "social_rented_pct": _pct(grp, SOCIAL_TYPES),
        })
    df = pd.DataFrame(result)
    df["total_rented_pct"] = df["private_rented_pct"] + df["social_rented_pct"]
    df["rented_rank"] = df["total_rented_pct"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values("total_rented_pct", ascending=False).reset_index(drop=True)
    df.attrs["census_year"] = 2022
    return df


def national_summary(t: Tables) -> dict:
    """Headline national housing composition figures."""
    nat = tenure_national(t)
    sc = stock_change(t)
    owner_pct = nat.loc[nat["group"] == "Owner-occupied", "pct_of_total"].sum()
    rented_pct = nat.loc[nat["group"] == "Rented", "pct_of_total"].sum()
    social_pct = nat.loc[
        nat["tenure"].isin(SOCIAL_TYPES) if "tenure" in nat.columns
        else nat["tenure_type"].isin({TENURE_DISPLAY[k] for k in SOCIAL_TYPES}),
        "pct_of_total"
    ].sum() if "tenure" in nat.columns else nat.loc[
        nat["tenure_type"].isin({TENURE_DISPLAY[k] for k in SOCIAL_TYPES}), "pct_of_total"
    ].sum()
    return {
        "census_year": 2022,
        "total_households": nat.attrs.get("total_households", 0),
        "owner_occupied_pct": round(float(owner_pct), 1),
        "rented_pct": round(float(rented_pct), 1),
        "social_rented_pct": round(float(social_pct), 1),
        "stock_2016": sc.attrs["total_stock_2016"],
        "stock_2022": sc.attrs["total_stock_2022"],
        "stock_change_pct": sc.attrs["national_change_pct"],
        "highest_rented_county": (renting_pressure(t).iloc[0]["county"]),
        "lowest_rented_county": (renting_pressure(t).iloc[-1]["county"]),
    }
