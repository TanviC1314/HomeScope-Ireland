"""Tests for the Day 13 construction activity module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import construction_activity as ca


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestNationalCommencements:
    def test_returns_dataframe(self, tables):
        assert isinstance(ca.national_commencements(tables), pd.DataFrame)

    def test_has_rolling_12m_column(self, tables):
        df = ca.national_commencements(tables)
        assert "rolling_12m" in df.columns

    def test_latest_12m_positive(self, tables):
        df = ca.national_commencements(tables)
        assert df.attrs["latest_12m"] > 0

    def test_all_units_non_negative(self, tables):
        df = ca.national_commencements(tables)
        assert (df["units"] >= 0).all()


class TestCountyCommencements:
    def test_returns_dataframe(self, tables):
        assert isinstance(ca.county_commencements(tables), pd.DataFrame)

    def test_26_counties(self, tables):
        df = ca.county_commencements(tables)
        assert df["county"].nunique() == 26

    def test_has_expected_columns(self, tables):
        df = ca.county_commencements(tables)
        assert {"county", "year", "units"}.issubset(df.columns)

    def test_latest_year_attr(self, tables):
        df = ca.county_commencements(tables)
        assert df.attrs["latest_year"] >= 2024


class TestNationalCompletions:
    def test_returns_dataframe(self, tables):
        assert isinstance(ca.national_completions(tables), pd.DataFrame)

    def test_has_total_column(self, tables):
        df = ca.national_completions(tables)
        assert "total_completions" in df.columns

    def test_all_completions_non_negative(self, tables):
        df = ca.national_completions(tables)
        assert (df["total_completions"] >= 0).all()

    def test_has_latest_annual_attr(self, tables):
        df = ca.national_completions(tables)
        assert df.attrs["latest_annual_total"] > 0


class TestCompletionsByType:
    def test_apartment_share_in_range(self, tables):
        df = ca.completions_by_type(tables)
        assert (df["apartment_share_pct"] >= 0).all()
        assert (df["apartment_share_pct"] <= 100).all()

    def test_total_equals_sum_of_types(self, tables):
        df = ca.completions_by_type(tables)
        calculated = df["single_house"] + df["scheme_house"] + df["apartment"]
        assert (abs(calculated - df["total"]) < 1).all()


class TestCommencementCompletionGap:
    def test_returns_dataframe(self, tables):
        assert isinstance(ca.commencement_completion_gap(tables), pd.DataFrame)

    def test_has_gap_column(self, tables):
        df = ca.commencement_completion_gap(tables)
        assert "gap" in df.columns

    def test_26_counties(self, tables):
        df = ca.commencement_completion_gap(tables)
        assert df["county"].nunique() == 26


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(ca.national_summary(tables), dict)

    def test_has_expected_keys(self, tables):
        s = ca.national_summary(tables)
        assert {"latest_12m_commencements", "latest_annual_completions", "apartment_share_pct"}.issubset(s)

    def test_apartment_share_positive(self, tables):
        s = ca.national_summary(tables)
        assert s["apartment_share_pct"] > 0
