"""Tests for the Day 17 vacancy analysis module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import vacancy_analysis as va


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestVacancyTrend:
    def test_returns_dataframe(self, tables):
        assert isinstance(va.vacancy_trend(tables), pd.DataFrame)

    def test_has_26_counties(self, tables):
        df = va.vacancy_trend(tables)
        assert df["county"].nunique() == 26

    def test_latest_year_attr(self, tables):
        df = va.vacancy_trend(tables)
        assert df.attrs["latest_year"] == 2024

    def test_rates_in_valid_range(self, tables):
        df = va.vacancy_trend(tables)
        assert (df["vacancy_rate_pct"] >= 0).all()
        assert (df["vacancy_rate_pct"] < 30).all()


class TestCountyComparison:
    def test_returns_26_rows(self, tables):
        df = va.county_comparison(tables)
        assert len(df) == 26

    def test_has_expected_columns(self, tables):
        df = va.county_comparison(tables)
        assert {"county", "vacancy_rate_pct", "long_term_rate_pct"}.issubset(df.columns)

    def test_leitrim_highest(self, tables):
        df = va.county_comparison(tables)
        assert df.iloc[0]["county"] == "Leitrim"

    def test_long_term_lt_overall(self, tables):
        df = va.county_comparison(tables)
        assert (df["long_term_rate_pct"] <= df["vacancy_rate_pct"] + 0.5).all()

    def test_year_attr(self, tables):
        df = va.county_comparison(tables)
        assert df.attrs["year"] == 2024


class TestVacancyReasons:
    def test_has_26_counties(self, tables):
        df = va.vacancy_reasons(tables)
        assert df["county"].nunique() == 26

    def test_share_sums_near_100_per_county(self, tables):
        df = va.vacancy_reasons(tables)
        totals = df.groupby("county")["share_pct"].sum()
        assert ((totals - 100).abs() < 1).all()


class TestNationalReasons:
    def test_has_10_reasons(self, tables):
        df = va.national_reasons(tables)
        assert len(df) == 10

    def test_shares_sum_to_100(self, tables):
        df = va.national_reasons(tables)
        assert abs(df["share_pct"].sum() - 100) < 1

    def test_rental_property_top_reason(self, tables):
        df = va.national_reasons(tables)
        assert df.iloc[0]["reason"] == "Rental Property"


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(va.national_summary(tables), dict)

    def test_national_rate_in_range(self, tables):
        s = va.national_summary(tables)
        assert 0 < s["national_vacancy_rate_pct"] < 20

    def test_long_term_lt_total_vacant(self, tables):
        s = va.national_summary(tables)
        assert s["long_term_vacant_total"] <= s["national_vacant_dwellings"]
