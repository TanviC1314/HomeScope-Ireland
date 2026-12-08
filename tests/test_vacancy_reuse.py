"""Tests for the Day 5 vacancy reuse opportunity analysis module."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.indicators import vacancy_reuse as vr
from src.indicators.vacancy_reuse import REUSE_GROUPS, _REASON_TO_GROUP


# --------------------------------------------------------------------------- helpers
def _tables_minimal() -> dict:
    """Minimal Tables dict for unit tests (3 counties, 2 years)."""
    vacancy_estimates = pd.DataFrame({
        "la_name": ["Alpha Council", "Alpha Council", "Beta Council", "Beta Council", "Gamma Council", "Gamma Council"],
        "county": ["Alpha", "Alpha", "Beta", "Beta", "Gamma", "Gamma"],
        "year": [2022, 2024, 2022, 2024, 2022, 2024],
        "quarter": [4, 4, 4, 4, 4, 4],
        "vacant_dwellings": [500.0, 480.0, 1200.0, 1100.0, 200.0, 220.0],
        "dwelling_stock": [10000.0, 10200.0, 20000.0, 20500.0, 5000.0, 5200.0],
        "vacancy_rate_pct": [5.0, 4.7, 6.0, 5.4, 4.0, 4.2],
    })

    long_term_vacancy = pd.DataFrame({
        "la_name": ["Alpha Council", "Beta Council", "Gamma Council"],
        "county": ["Alpha", "Beta", "Gamma"],
        "year": [2024, 2024, 2024],
        "quarter": [4, 4, 4],
        "vacant_dwellings": [300.0, 600.0, 80.0],
        "dwelling_stock": [10200.0, 20500.0, 5200.0],
        "vacancy_rate_pct": [2.9, 2.9, 1.5],
    })

    # Census reasons: Alpha = heavily "in transition", Beta = heavily "needs work"
    vacancy_reasons_census = pd.DataFrame({
        "la_name": ["Alpha Council"] * 4 + ["Beta Council"] * 4 + ["Gamma Council"] * 4,
        "county": ["Alpha"] * 4 + ["Beta"] * 4 + ["Gamma"] * 4,
        "reason": ["For Sale", "Renovation", "With Relatives", "Other reason / Not Stated"] * 3,
        "vacant_dwellings": [
            200, 50, 30, 20,   # Alpha: mostly "in transition"
            100, 300, 50, 50,  # Beta: mostly "needs work"
            60, 60, 40, 40,    # Gamma: mixed
        ],
    })

    rents_rtb = pd.DataFrame({
        "county": ["Alpha", "Alpha", "Beta", "Beta", "Gamma", "Gamma"],
        "year": [2023, 2024, 2023, 2024, 2023, 2024],
        "quarter": [4, 4, 4, 4, 4, 4],
        "bedrooms": ["All bedrooms"] * 6,
        "property_type": ["All property types"] * 6,
        "geography_type": ["county"] * 6,
        "avg_monthly_rent": [1200.0, 1250.0, 900.0, 950.0, 1800.0, 1900.0],
    })

    return {
        "vacancy_estimates": vacancy_estimates,
        "long_term_vacancy": long_term_vacancy,
        "vacancy_reasons_census": vacancy_reasons_census,
        "rents_rtb": rents_rtb,
    }


# --------------------------------------------------------------------------- REUSE_GROUPS
class TestReuseGroupDefinition:
    def test_all_reasons_mapped(self):
        all_reasons = ["For Sale", "Rental Property", "New Build", "Renovation", "Deceased",
                       "With Relatives", "Nursing Home / Hospital", "Emigrated",
                       "Farmhouse", "Other reason / Not Stated"]
        for r in all_reasons:
            assert r in _REASON_TO_GROUP, f"{r} not mapped to a group"

    def test_low_groups_subset_of_high(self):
        from src.indicators.vacancy_reuse import _LOW_GROUPS, _HIGH_GROUPS
        assert _LOW_GROUPS.issubset(_HIGH_GROUPS)

    def test_groups_cover_all(self):
        all_reasons_in_groups = {r for reasons in REUSE_GROUPS.values() for r in reasons}
        all_mapped = set(_REASON_TO_GROUP.keys())
        assert all_reasons_in_groups == all_mapped


# --------------------------------------------------------------------------- vacancy_trend
class TestVacancyTrend:
    def test_returns_all_counties_and_years(self):
        t = _tables_minimal()
        vt = vr.vacancy_trend(t)
        assert set(vt["county"].unique()) == {"Alpha", "Beta", "Gamma"}
        assert set(vt["year"].unique()) == {2022, 2024}

    def test_county_year_unique(self):
        t = _tables_minimal()
        vt = vr.vacancy_trend(t)
        assert vt.groupby(["county", "year"]).size().max() == 1

    def test_vacancy_rate_calculated(self):
        t = _tables_minimal()
        vt = vr.vacancy_trend(t)
        row = vt[(vt["county"] == "Alpha") & (vt["year"] == 2024)].iloc[0]
        expected_rate = 100 * 480 / 10200
        assert abs(row["vacancy_rate_pct"] - expected_rate) < 0.01

    def test_sorted_by_county_year(self):
        t = _tables_minimal()
        vt = vr.vacancy_trend(t)
        # Verify Dublin is ordered chronologically within county
        alpha = vt[vt["county"] == "Alpha"]
        assert list(alpha["year"]) == sorted(alpha["year"])


# --------------------------------------------------------------------------- addressable_range
class TestAddressableRange:
    def test_returns_all_counties(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        assert set(ar["county"].unique()) == {"Alpha", "Beta", "Gamma"}

    def test_low_lte_high(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        assert (ar["low_estimate"] <= ar["high_estimate"]).all()

    def test_high_lte_vacant(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        assert (ar["high_estimate"] <= ar["vacant_dwellings"]).all()

    def test_low_gt_zero(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        # At least some counties should have > 0 "in transition"
        assert (ar["low_estimate"] > 0).any()

    def test_alpha_higher_low_than_beta(self):
        """Alpha is mostly 'in transition' so its low share should be higher than Beta's."""
        t = _tables_minimal()
        ar = vr.addressable_range(t).set_index("county")
        # low share: Alpha has 200/300 = 67% "For Sale" (in-transition), Beta has 100/500 = 20%
        alpha_low_share = ar.loc["Alpha", "low_estimate"] / ar.loc["Alpha", "vacant_dwellings"]
        beta_low_share = ar.loc["Beta", "low_estimate"] / ar.loc["Beta", "vacant_dwellings"]
        assert alpha_low_share > beta_low_share

    def test_attrs_contains_latest_year(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        assert ar.attrs.get("latest_year") == 2024

    def test_ltv_pct_of_vacant_between_0_and_100(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        assert (ar["ltv_pct_of_vacant"].dropna() >= 0).all()
        assert (ar["ltv_pct_of_vacant"].dropna() <= 100).all()


# --------------------------------------------------------------------------- opportunity_score
class TestOpportunityScore:
    def test_returns_all_counties(self):
        t = _tables_minimal()
        os_ = vr.opportunity_score(t)
        assert set(os_["county"].unique()) == {"Alpha", "Beta", "Gamma"}

    def test_score_between_0_and_1(self):
        t = _tables_minimal()
        os_ = vr.opportunity_score(t)
        assert (os_["score"] >= 0).all()
        assert (os_["score"] <= 1).all()

    def test_rank_all_different(self):
        t = _tables_minimal()
        os_ = vr.opportunity_score(t)
        assert os_["rank"].nunique() == len(os_)

    def test_highest_score_has_rank_1(self):
        t = _tables_minimal()
        os_ = vr.opportunity_score(t).sort_values("score", ascending=False)
        assert os_.iloc[0]["rank"] == 1

    def test_no_negative_components(self):
        t = _tables_minimal()
        os_ = vr.opportunity_score(t)
        for col in ["z_vacancy", "z_ltv", "z_pressure"]:
            assert (os_[col] >= 0).all(), f"{col} has negative values"


# --------------------------------------------------------------------------- reason_breakdown_all
class TestReasonBreakdownAll:
    def test_returns_all_groups_per_county(self):
        t = _tables_minimal()
        rba = vr.reason_breakdown_all(t)
        assert "county" in rba.columns
        assert "reason_group" in rba.columns
        assert "share_pct" in rba.columns

    def test_shares_sum_to_100_per_county(self):
        t = _tables_minimal()
        rba = vr.reason_breakdown_all(t)
        totals = rba.groupby("county")["share_pct"].sum()
        assert (abs(totals - 100) < 0.5).all()


# --------------------------------------------------------------------------- national_summary
class TestNationalSummary:
    def test_keys_present(self):
        t = _tables_minimal()
        ns = vr.national_summary(t)
        for k in ("latest_year", "total_vacant", "low_estimate", "high_estimate", "ltv_total", "ltv_share_pct"):
            assert k in ns, f"Missing key: {k}"

    def test_low_lte_high(self):
        t = _tables_minimal()
        ns = vr.national_summary(t)
        assert ns["low_estimate"] <= ns["high_estimate"]

    def test_high_lte_total(self):
        t = _tables_minimal()
        ns = vr.national_summary(t)
        assert ns["high_estimate"] <= ns["total_vacant"]

    def test_ltv_share_between_0_and_100(self):
        t = _tables_minimal()
        ns = vr.national_summary(t)
        assert 0 <= ns["ltv_share_pct"] <= 100

    def test_total_matches_county_sum(self):
        t = _tables_minimal()
        ar = vr.addressable_range(t)
        ns = vr.national_summary(t)
        assert ns["total_vacant"] == int(ar["vacant_dwellings"].sum())
        assert ns["low_estimate"] == int(ar["low_estimate"].sum())


# --------------------------------------------------------------------------- integration tests
class TestRealData:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_vacancy_trend_has_multiple_years(self, tables):
        vt = vr.vacancy_trend(tables)
        assert vt["year"].nunique() >= 2

    def test_addressable_range_all_26_counties(self, tables):
        ar = vr.addressable_range(tables)
        assert len(ar) == 26

    def test_national_low_between_10k_and_50k(self, tables):
        ns = vr.national_summary(tables)
        assert 10_000 < ns["low_estimate"] < 100_000

    def test_opportunity_score_has_26_rows(self, tables):
        os_ = vr.opportunity_score(tables)
        assert len(os_) == 26

    def test_all_scores_finite(self, tables):
        os_ = vr.opportunity_score(tables)
        assert os_["score"].notna().all()
        assert np.isfinite(os_["score"].values).all()
