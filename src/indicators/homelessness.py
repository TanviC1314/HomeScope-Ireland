"""Homelessness Trend Analysis — Phase 2 Day 8.

Provides regional and national homelessness time-series analysis using
the monthly Department of Housing homeless reports (CSO HOQ01 / DOHLGH).

Key outputs:
  national_trend(t)       → monthly national time series (total + components)
  regional_trend(t)       → monthly by DOHLGH region
  demographic_breakdown(t)→ latest month age/gender breakdown
  accommodation_mix(t)    → latest month accommodation type shares
  annual_summary(t)       → year-end totals and % changes
  family_analysis(t)      → families, dependants and single-parent series

Design notes:
  - 'total_persons' = adults + dependants; 'adults_total' excludes children
  - Regions are DOHLGH emergency accommodation regions, not NUTS3
  - Dublin consistently accounts for ~60-65% of national total
  - Data runs monthly from January 2019 to latest available month
"""
from __future__ import annotations

from typing import Dict

import pandas as pd
import numpy as np

Tables = Dict[str, pd.DataFrame]

# Accommodation type columns and their display labels
ACCOMMODATION_COLS = {
    "private_emergency": "Private emergency accommodation",
    "supported_temporary": "Supported temporary accommodation",
    "temporary_emergency": "Temporary emergency accommodation",
    "other_accommodation": "Other accommodation",
}

# Age band columns within adults
AGE_BAND_COLS = {
    "adults_18_24": "18-24",
    "adults_25_44": "25-44",
    "adults_45_64": "45-64",
    "adults_65_plus": "65+",
}


def _prep(t: Tables) -> pd.DataFrame:
    """Return homelessness_monthly with parsed date index and year column."""
    df = t["homelessness_monthly"].copy()
    df["date"] = pd.to_datetime(df["report_month"])
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    return df


def national_trend(t: Tables) -> pd.DataFrame:
    """Monthly national totals (sum across all regions).

    Columns: date, total_persons, adults_total, families, dependants,
             adults_male, adults_female, private_emergency,
             supported_temporary, temporary_emergency, other_accommodation.
    Attrs: latest_date, latest_total, change_since_2019.
    """
    df = _prep(t)
    agg = {
        "total_persons": "sum",
        "adults_total": "sum",
        "families": "sum",
        "dependants": "sum",
        "adults_male": "sum",
        "adults_female": "sum",
        "private_emergency": "sum",
        "supported_temporary": "sum",
        "temporary_emergency": "sum",
        "other_accommodation": "sum",
    }
    nat = df.groupby("date").agg(agg).reset_index().sort_values("date")
    nat.attrs["latest_date"] = nat["date"].max()
    nat.attrs["latest_total"] = int(nat.loc[nat["date"] == nat["date"].max(), "total_persons"].iloc[0])
    earliest = nat.loc[nat["date"] == nat["date"].min(), "total_persons"].iloc[0]
    latest = nat.attrs["latest_total"]
    nat.attrs["change_since_2019"] = round(100 * (latest - earliest) / earliest, 1)
    return nat


def regional_trend(t: Tables) -> pd.DataFrame:
    """Monthly total_persons per DOHLGH region.

    Returns: date, region, total_persons, adults_total, families, dependants.
    Attrs: regions (sorted list), latest_date.
    """
    df = _prep(t)
    reg = df.groupby(["date", "region"]).agg(
        total_persons=("total_persons", "sum"),
        adults_total=("adults_total", "sum"),
        families=("families", "sum"),
        dependants=("dependants", "sum"),
    ).reset_index().sort_values(["date", "region"])
    reg.attrs["regions"] = sorted(reg["region"].unique().tolist())
    reg.attrs["latest_date"] = reg["date"].max()
    return reg


def demographic_breakdown(t: Tables) -> pd.DataFrame:
    """National demographic breakdown for the latest available month.

    Returns a tidy DataFrame: dimension, category, persons, pct_of_adults.
    Attrs: latest_date.
    """
    nat = national_trend(t)
    latest = nat[nat["date"] == nat["date"].max()].iloc[0]
    total_adults = int(latest["adults_total"])

    rows = []
    # Gender
    rows.append({"dimension": "Gender", "category": "Male",
                 "persons": int(latest["adults_male"]),
                 "pct_of_adults": 100 * latest["adults_male"] / total_adults if total_adults else 0})
    rows.append({"dimension": "Gender", "category": "Female",
                 "persons": int(latest["adults_female"]),
                 "pct_of_adults": 100 * latest["adults_female"] / total_adults if total_adults else 0})

    # Age bands
    df_raw = _prep(t)
    latest_raw = df_raw[df_raw["date"] == df_raw["date"].max()]
    for col, label in AGE_BAND_COLS.items():
        n = int(latest_raw[col].sum())
        rows.append({"dimension": "Age group", "category": label,
                     "persons": n,
                     "pct_of_adults": 100 * n / total_adults if total_adults else 0})

    result = pd.DataFrame(rows)
    result.attrs["latest_date"] = nat["date"].max()
    result.attrs["total_adults"] = total_adults
    return result


def accommodation_mix(t: Tables) -> pd.DataFrame:
    """National accommodation type mix over time and for the latest month.

    Returns monthly DataFrame: date, accommodation_type, persons, pct.
    Attrs: latest_date, latest_summary (dict).
    """
    nat = national_trend(t)
    rows = []
    for col, label in ACCOMMODATION_COLS.items():
        for _, row in nat.iterrows():
            total = row["total_persons"]
            persons = row[col]
            rows.append({
                "date": row["date"],
                "accommodation_type": label,
                "persons": int(persons),
                "pct": 100 * persons / total if total else 0,
            })
    result = pd.DataFrame(rows).sort_values(["date", "accommodation_type"])
    result.attrs["latest_date"] = nat["date"].max()
    latest_row = nat[nat["date"] == nat["date"].max()].iloc[0]
    result.attrs["latest_summary"] = {
        label: int(latest_row[col]) for col, label in ACCOMMODATION_COLS.items()
    }
    return result


def annual_summary(t: Tables) -> pd.DataFrame:
    """Year-end totals (December values, or latest available month of the year).

    Returns: year, total_persons, adults_total, families, dependants,
             pct_change_total_persons, pct_change_families.
    Attrs: latest_year.
    """
    nat = national_trend(t)
    # Pick December if available, else last month of year
    nat["year"] = nat["date"].dt.year
    nat["month"] = nat["date"].dt.month
    # For each year pick the latest available month
    year_end = (nat.sort_values("date")
                   .groupby("year")
                   .last()
                   .reset_index())
    year_end = year_end[["year", "total_persons", "adults_total", "families", "dependants"]]
    year_end["pct_change_total_persons"] = year_end["total_persons"].pct_change() * 100
    year_end["pct_change_families"] = year_end["families"].pct_change() * 100
    year_end.attrs["latest_year"] = int(year_end["year"].max())
    return year_end


def family_analysis(t: Tables) -> pd.DataFrame:
    """Monthly national family homelessness series: families, single_parent_families, dependants.

    Returns: date, families, single_parent_families, single_parent_pct, dependants,
             dependants_per_family.
    Attrs: latest_date, latest_families.
    """
    df = _prep(t)
    fam = df.groupby("date").agg(
        families=("families", "sum"),
        single_parent_families=("single_parent_families", "sum"),
        dependants=("dependants", "sum"),
    ).reset_index().sort_values("date")
    fam["single_parent_pct"] = np.where(
        fam["families"] > 0,
        100 * fam["single_parent_families"] / fam["families"],
        np.nan,
    )
    fam["dependants_per_family"] = np.where(
        fam["families"] > 0,
        fam["dependants"] / fam["families"],
        np.nan,
    )
    fam.attrs["latest_date"] = fam["date"].max()
    fam.attrs["latest_families"] = int(fam.loc[fam["date"] == fam["date"].max(), "families"].iloc[0])
    return fam


def national_kpis(t: Tables) -> dict:
    """Return a dict of headline KPIs for display on the overview cards."""
    nat = national_trend(t)
    latest = nat[nat["date"] == nat["date"].max()].iloc[0]
    prev_year_date = nat["date"].max() - pd.DateOffset(years=1)
    prev_rows = nat[nat["date"] <= prev_year_date].sort_values("date")
    prev = prev_rows.iloc[-1] if len(prev_rows) > 0 else latest

    return {
        "latest_date": nat.attrs["latest_date"].strftime("%b %Y"),
        "total_persons": int(latest["total_persons"]),
        "adults_total": int(latest["adults_total"]),
        "families": int(latest["families"]),
        "dependants": int(latest["dependants"]),
        "pct_change_1y_total": round(100 * (latest["total_persons"] - prev["total_persons"]) / prev["total_persons"], 1),
        "pct_change_1y_families": round(100 * (latest["families"] - prev["families"]) / prev["families"], 1),
        "change_since_2019_pct": nat.attrs["change_since_2019"],
        "dublin_share_pct": _dublin_share(t),
    }


def _dublin_share(t: Tables) -> float:
    reg = regional_trend(t)
    latest = reg[reg["date"] == reg["date"].max()]
    total = latest["total_persons"].sum()
    dublin = latest.loc[latest["region"] == "Dublin", "total_persons"].sum()
    return round(100 * dublin / total, 1) if total > 0 else 0.0
