"""Vacancy Reuse Opportunity Analysis (Phase 2 Day 5).

Analyses the overlap between:
  - vacancy (ESB-based estimates + Census 2022 reasons)
  - long-term vacancy (vacant for 6+ consecutive years, CSO VAC23)
  - housing demand pressure (rents, supply gap)

to produce county-level 'opportunity range' estimates for bringing vacant homes
back into use.

Key design decisions
--------------------
1.  Addressable range, NOT a point estimate.
    The Census 2022 vacancy-reason shares are applied to the latest ESB vacancy count
    to give a range:
      low   = "In market transition" fraction (For Sale, Rental, New Build)
              These homes may re-enter the market without targeted intervention.
      high  = "In market transition" + "Needs work / probate" fraction (Renovation, Deceased)
              These homes could potentially be brought back — with renovation support or
              probate resolution — but may require capital and time.
    The range does NOT establish that these dwellings are habitable, available, or economic
    to restore.  It is an analytical screening tool only.

2.  Opportunity priority score.
    A county's reuse opportunity is greatest where:
      (a) vacancy is high,
      (b) a large share has been vacant for 6+ years (persistent problem), and
      (c) housing demand pressure is high (high rents vs income).
    Score = z_vacancy + z_ltv_share + z_pressure (all standardised to [0, 1] min-max).
    It is a relative screening score only — not a threshold or a promise.

3.  Multi-year trend.
    ESB-based vacancy exists for Q4 2022, Q4 2023, Q4 2024.  The change in vacant dwellings
    and in the vacancy rate over that window is computed per county.

All limitations are documented in this module and in docs/VACANCY_REUSE.md.
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

Tables = Dict[str, pd.DataFrame]

REUSE_GROUPS = {
    "In market transition": ["For Sale", "Rental Property", "New Build"],
    "Needs work / probate": ["Renovation", "Deceased"],
    "Personal circumstances": ["With Relatives", "Nursing Home / Hospital", "Emigrated"],
    "Other / farmhouse": ["Farmhouse", "Other reason / Not Stated"],
}

_REASON_TO_GROUP = {r: g for g, reasons in REUSE_GROUPS.items() for r in reasons}

# Groups counted towards the addressable range
_LOW_GROUPS = {"In market transition"}
_HIGH_GROUPS = {"In market transition", "Needs work / probate"}


# ---------------------------------------------------------------------------- helpers
def _esb_county(t: Tables, year: int) -> pd.DataFrame:
    """Aggregate ESB-based vacancy estimates to county level for one Q4 year."""
    v = t["vacancy_estimates"]
    d = v[(v["year"] == year) & (v["quarter"] == 4)]
    return d.groupby("county").agg(
        vacant_dwellings=("vacant_dwellings", "sum"),
        dwelling_stock=("dwelling_stock", "sum"),
    ).reset_index().assign(
        vacancy_rate_pct=lambda x: 100 * x["vacant_dwellings"] / x["dwelling_stock"]
    )


def _ltv_county(t: Tables) -> pd.DataFrame:
    """Long-term vacancy (6+ consecutive years) aggregated to county level (latest year)."""
    lt = t["long_term_vacancy"]
    latest_year = int(lt["year"].max())
    lt = lt[lt["year"] == latest_year]
    return lt.groupby("county").agg(
        ltv_dwellings=("vacant_dwellings", "sum"),
        ltv_stock=("dwelling_stock", "sum"),
    ).reset_index().assign(
        ltv_rate_pct=lambda x: 100 * x["ltv_dwellings"] / x["ltv_stock"]
    )


def _reason_shares(t: Tables) -> pd.DataFrame:
    """Census 2022 vacancy reason shares per county (group-level aggregation)."""
    r = t["vacancy_reasons_census"].copy()
    r["group"] = r["reason"].map(_REASON_TO_GROUP)
    grp = r.groupby(["county", "group"], as_index=False)["vacant_dwellings"].sum()
    total = grp.groupby("county")["vacant_dwellings"].transform("sum")
    grp["share"] = grp["vacant_dwellings"] / total
    return grp


def _minmax(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s - lo) / (hi - lo)


# ---------------------------------------------------------------------------- public functions
def vacancy_trend(t: Tables) -> pd.DataFrame:
    """Multi-year vacancy change by county (all available ESB Q4 years).

    Returns: county, year, vacant_dwellings, dwelling_stock, vacancy_rate_pct
    """
    v = t["vacancy_estimates"]
    q4 = v[v["quarter"] == 4]
    out = q4.groupby(["county", "year"]).agg(
        vacant_dwellings=("vacant_dwellings", "sum"),
        dwelling_stock=("dwelling_stock", "sum"),
    ).reset_index()
    out["vacancy_rate_pct"] = 100 * out["vacant_dwellings"] / out["dwelling_stock"]
    return out.sort_values(["county", "year"]).reset_index(drop=True)


def addressable_range(t: Tables) -> pd.DataFrame:
    """County-level addressable range: low (market transition) and high (+needs work/probate).

    The Census 2022 reason shares are applied to the latest ESB vacancy count.
    This gives a range of dwellings that *might* be reusable — it does NOT mean
    they are habitable, available or economic to restore.

    Columns:
      county, vacant_latest, ltv_dwellings, ltv_pct_of_vacant,
      census_total_vacant, low_estimate, high_estimate,
      low_pct, high_pct, low_ratio_applied_to, vacancy_rate_pct
    """
    v_years = sorted(t["vacancy_estimates"]["year"].unique())
    latest_year = int(max(v_years))
    esb = _esb_county(t, latest_year)
    ltv = _ltv_county(t)

    shares = _reason_shares(t)
    low_shares = (shares[shares["group"].isin(_LOW_GROUPS)]
                  .groupby("county")["share"].sum()
                  .rename("share_low").reset_index())
    high_shares = (shares[shares["group"].isin(_HIGH_GROUPS)]
                   .groupby("county")["share"].sum()
                   .rename("share_high").reset_index())

    # Census 2022 total vacant per county (sum of reason counts)
    census_total = (t["vacancy_reasons_census"]
                    .groupby("county")["vacant_dwellings"].sum()
                    .rename("census_total_vacant").reset_index())

    out = (esb
           .merge(ltv[["county", "ltv_dwellings", "ltv_rate_pct"]], on="county", how="left")
           .merge(census_total, on="county", how="left")
           .merge(low_shares, on="county", how="left")
           .merge(high_shares, on="county", how="left"))

    out["share_low"] = out["share_low"].fillna(0)
    out["share_high"] = out["share_high"].fillna(0)

    # Apply Census reason shares to the latest ESB vacancy count
    out["low_estimate"] = (out["vacant_dwellings"] * out["share_low"]).round(0).astype(int)
    out["high_estimate"] = (out["vacant_dwellings"] * out["share_high"]).round(0).astype(int)
    out["ltv_pct_of_vacant"] = 100 * out["ltv_dwellings"] / out["vacant_dwellings"]

    out.attrs["latest_year"] = latest_year
    return out.sort_values("high_estimate", ascending=False).reset_index(drop=True)


def opportunity_score(t: Tables) -> pd.DataFrame:
    """County opportunity priority score: relative screening index (0-1).

    Score = mean of three min-max-normalised components:
      1. Vacancy rate (Q4 latest) — higher = more opportunity
      2. Long-term vacancy share of all vacant (%) — higher = more persistent problem
      3. Rent-to-income pressure — higher = more urgent reuse need
         (proxy: average monthly rent as % of avg disposable income per person)

    Returns county, score (0-1), rank, and all three component values.
    """
    v_years = sorted(t["vacancy_estimates"]["year"].unique())
    latest_year = int(max(v_years))
    esb = _esb_county(t, latest_year)
    ltv = _ltv_county(t)

    # Rent proxy: latest quarter avg rent from rents_rtb
    rents = t["rents_rtb"]
    r_latest = rents[(rents["bedrooms"] == "All bedrooms") &
                     (rents["property_type"] == "All property types") &
                     (rents["geography_type"] == "county")]
    r_latest = r_latest.sort_values("year").groupby("county").last().reset_index()
    r_latest = r_latest[["county", "avg_monthly_rent"]]

    # Income: disposable income per person from rent_to_income table if available,
    # else fallback to raw rents only as proxy
    if "rent_to_income" in t:
        inc = t["rent_to_income"][["county", "disposable_income_per_person"]].dropna()
        r_latest = r_latest.merge(inc, on="county", how="left")
        r_latest["rent_to_income_pct"] = 100 * 12 * r_latest["avg_monthly_rent"] / r_latest["disposable_income_per_person"]
    else:
        # Fallback: use rent level itself (higher rent = more pressure)
        r_latest["rent_to_income_pct"] = r_latest["avg_monthly_rent"]

    out = (esb[["county", "vacancy_rate_pct"]]
           .merge(ltv[["county", "ltv_dwellings", "ltv_rate_pct"]], on="county", how="left")
           .merge(r_latest[["county", "rent_to_income_pct", "avg_monthly_rent"]], on="county", how="left"))

    # Long-term vacancy as % of all vacant (the persistent-problem signal)
    esb_full = esb.merge(ltv[["county", "ltv_dwellings"]], on="county", how="left")
    out = out.merge(
        (esb_full.assign(ltv_share_pct=lambda x: 100 * x["ltv_dwellings"] / x["vacant_dwellings"])
         [["county", "ltv_share_pct"]]),
        on="county", how="left",
    )

    # Min-max normalise each component
    out["z_vacancy"] = _minmax(out["vacancy_rate_pct"].fillna(0))
    out["z_ltv"] = _minmax(out["ltv_share_pct"].fillna(0))
    out["z_pressure"] = _minmax(out["rent_to_income_pct"].fillna(out["avg_monthly_rent"]))

    out["score"] = (out["z_vacancy"] + out["z_ltv"] + out["z_pressure"]) / 3
    out["rank"] = out["score"].rank(ascending=False, method="min").astype(int)

    return out.sort_values("score", ascending=False).reset_index(drop=True)


def reason_breakdown_all(t: Tables) -> pd.DataFrame:
    """Reason breakdown for all counties: county × group → dwellings + share."""
    shares = _reason_shares(t)
    return shares.rename(columns={"group": "reason_group", "vacant_dwellings": "dwellings",
                                   "share": "share_pct"}).assign(
        share_pct=lambda x: (x["share_pct"] * 100).round(1)
    )


def national_summary(t: Tables) -> dict:
    """National headline numbers for the KPI strip."""
    ar = addressable_range(t)
    year = ar.attrs.get("latest_year", "latest")
    total_vacant = int(ar["vacant_dwellings"].sum())
    low_total = int(ar["low_estimate"].sum())
    high_total = int(ar["high_estimate"].sum())
    ltv_total = int(ar["ltv_dwellings"].sum())
    return {
        "latest_year": year,
        "total_vacant": total_vacant,
        "low_estimate": low_total,
        "high_estimate": high_total,
        "ltv_total": ltv_total,
        "ltv_share_pct": round(100 * ltv_total / total_vacant, 1) if total_vacant else 0,
    }
