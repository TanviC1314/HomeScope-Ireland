"""Tests for the Day 18 rent dynamics module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import rent_dynamics as rd


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestBedroomComparison:
    def test_returns_dataframe(self, tables):
        assert isinstance(rd.bedroom_comparison(tables), pd.DataFrame)

    def test_has_expected_columns(self, tables):
        df = rd.bedroom_comparison(tables)
        assert {"county", "year", "bedrooms", "avg_monthly_rent"}.issubset(df.columns)

    def test_26_counties(self, tables):
        df = rd.bedroom_comparison(tables)
        assert df["county"].nunique() == 26

    def test_latest_year_attr(self, tables):
        df = rd.bedroom_comparison(tables)
        assert df.attrs["latest_year"] == 2024


class TestPropertyTypeMix:
    def test_returns_dataframe(self, tables):
        assert isinstance(rd.property_type_mix(tables), pd.DataFrame)

    def test_has_expected_columns(self, tables):
        df = rd.property_type_mix(tables)
        assert {"year", "property_type", "avg_monthly_rent"}.issubset(df.columns)

    def test_excludes_all_property_types(self, tables):
        df = rd.property_type_mix(tables)
        assert "All property types" not in df["property_type"].values

    def test_all_rents_positive(self, tables):
        df = rd.property_type_mix(tables)
        assert (df["avg_monthly_rent"] > 0).all()


class TestCityVsCounty:
    def test_returns_dataframe(self, tables):
        assert isinstance(rd.city_vs_county(tables), pd.DataFrame)

    def test_has_premium_column(self, tables):
        df = rd.city_vs_county(tables)
        assert "vs_county_pct" in df.columns

    def test_galway_city_highest(self, tables):
        df = rd.city_vs_county(tables)
        assert df.iloc[0]["location"] == "Galway City"

    def test_premiums_positive(self, tables):
        df = rd.city_vs_county(tables)
        assert (df["vs_county_pct"] > 0).all()


class TestRentGrowthBySize:
    def test_has_4_rows(self, tables):
        df = rd.rent_growth_by_size(tables)
        assert len(df) == 4

    def test_all_growth_positive(self, tables):
        df = rd.rent_growth_by_size(tables)
        assert (df["change_pct"] > 0).all()

    def test_larger_homes_higher_absolute_rent(self, tables):
        df = rd.rent_growth_by_size(tables)
        rents = df["rent_2024"].tolist()
        assert rents[0] < rents[1] < rents[2] < rents[3]


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(rd.national_summary(tables), dict)

    def test_rent_grew_since_2016(self, tables):
        s = rd.national_summary(tables)
        assert s["national_rent_change_pct"] > 0

    def test_has_expected_keys(self, tables):
        s = rd.national_summary(tables)
        assert {"avg_national_rent_2024", "national_rent_change_pct", "highest_growth_bedroom"}.issubset(s)
