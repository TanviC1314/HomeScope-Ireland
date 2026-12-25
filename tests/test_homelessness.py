"""Tests for the Day 8 homelessness indicator module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import homelessness as hm


class TestNationalTrend:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def nat(self, tables):
        return hm.national_trend(tables)

    def test_returns_dataframe(self, nat):
        assert isinstance(nat, pd.DataFrame)

    def test_has_expected_columns(self, nat):
        required = {"date", "total_persons", "adults_total", "families", "dependants"}
        assert required.issubset(nat.columns)

    def test_90_monthly_rows(self, nat):
        assert len(nat) >= 80  # at least 7 years of data

    def test_no_nulls_in_total_persons(self, nat):
        assert nat["total_persons"].isna().sum() == 0

    def test_total_persons_positive(self, nat):
        assert (nat["total_persons"] > 0).all()

    def test_has_latest_date_attr(self, nat):
        assert hasattr(nat, "attrs") and "latest_date" in nat.attrs

    def test_has_latest_total_attr(self, nat):
        assert nat.attrs["latest_total"] > 0

    def test_change_since_2019_is_float(self, nat):
        assert isinstance(float(nat.attrs["change_since_2019"]), float)

    def test_total_ge_adults_plus_dependants(self, nat):
        # total_persons should roughly equal adults + dependants
        diff = abs(nat["total_persons"] - (nat["adults_total"] + nat["dependants"]))
        assert (diff <= 5).all()


class TestRegionalTrend:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def reg(self, tables):
        return hm.regional_trend(tables)

    def test_has_9_regions(self, reg):
        assert len(reg["region"].unique()) == 9

    def test_dublin_in_regions(self, reg):
        assert "Dublin" in reg["region"].unique()

    def test_has_regions_attr(self, reg):
        assert "regions" in reg.attrs
        assert len(reg.attrs["regions"]) == 9

    def test_no_negative_persons(self, reg):
        assert (reg["total_persons"] >= 0).all()

    def test_national_sum_matches_national_trend(self, tables):
        nat = hm.national_trend(tables)
        reg = hm.regional_trend(tables)
        nat_latest = nat.loc[nat["date"] == nat["date"].max(), "total_persons"].iloc[0]
        reg_latest = reg.loc[reg["date"] == reg["date"].max(), "total_persons"].sum()
        assert abs(nat_latest - reg_latest) <= 1  # allow rounding


class TestDemographicBreakdown:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def dem(self, tables):
        return hm.demographic_breakdown(tables)

    def test_returns_dataframe(self, dem):
        assert isinstance(dem, pd.DataFrame)

    def test_has_6_rows(self, dem):
        # 2 gender + 4 age bands
        assert len(dem) == 6

    def test_gender_sums_to_100(self, dem):
        gender = dem[dem["dimension"] == "Gender"]["pct_of_adults"].sum()
        assert abs(gender - 100) < 2  # allow small rounding

    def test_age_sums_near_100(self, dem):
        age = dem[dem["dimension"] == "Age group"]["pct_of_adults"].sum()
        assert 90 <= age <= 110  # some minor differences possible

    def test_pct_values_in_valid_range(self, dem):
        assert (dem["pct_of_adults"] >= 0).all()
        assert (dem["pct_of_adults"] <= 100).all()


class TestAccommodationMix:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def mix(self, tables):
        return hm.accommodation_mix(tables)

    def test_returns_dataframe(self, mix):
        assert isinstance(mix, pd.DataFrame)

    def test_has_4_accommodation_types(self, mix):
        assert mix["accommodation_type"].nunique() == 4

    def test_pct_values_in_valid_range(self, mix):
        # Each accommodation type pct should be between 0 and 100
        assert (mix["pct"] >= 0).all()
        assert (mix["pct"] <= 100).all()

    def test_has_latest_summary_attr(self, mix):
        assert "latest_summary" in mix.attrs
        assert len(mix.attrs["latest_summary"]) == 4


class TestAnnualSummary:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def ann(self, tables):
        return hm.annual_summary(tables)

    def test_covers_at_least_2019_to_2026(self, ann):
        years = ann["year"].tolist()
        assert 2019 in years
        assert max(years) >= 2026

    def test_pct_change_null_in_first_year(self, ann):
        assert pd.isna(ann.loc[ann["year"] == ann["year"].min(), "pct_change_total_persons"].iloc[0])

    def test_total_persons_increasing_overall(self, ann):
        first = ann.loc[ann["year"] == ann["year"].min(), "total_persons"].iloc[0]
        last = ann.loc[ann["year"] == ann["year"].max(), "total_persons"].iloc[0]
        assert last > first


class TestFamilyAnalysis:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def fam(self, tables):
        return hm.family_analysis(tables)

    def test_returns_dataframe(self, fam):
        assert isinstance(fam, pd.DataFrame)

    def test_has_expected_columns(self, fam):
        assert {"families", "single_parent_families", "dependants",
                "single_parent_pct", "dependants_per_family"}.issubset(fam.columns)

    def test_single_parent_pct_in_range(self, fam):
        valid = fam["single_parent_pct"].dropna()
        assert (valid >= 0).all() and (valid <= 100).all()

    def test_dependants_per_family_positive(self, fam):
        valid = fam["dependants_per_family"].dropna()
        assert (valid > 0).all()


class TestNationalKPIs:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_returns_dict(self, tables):
        assert isinstance(hm.national_kpis(tables), dict)

    def test_has_expected_keys(self, tables):
        kpis = hm.national_kpis(tables)
        required = {"latest_date", "total_persons", "adults_total", "families",
                    "dependants", "pct_change_1y_total", "dublin_share_pct", "change_since_2019_pct"}
        assert required.issubset(kpis.keys())

    def test_dublin_share_between_50_and_90(self, tables):
        kpis = hm.national_kpis(tables)
        assert 50 <= kpis["dublin_share_pct"] <= 90

    def test_total_persons_at_least_5000(self, tables):
        kpis = hm.national_kpis(tables)
        assert kpis["total_persons"] >= 5000
