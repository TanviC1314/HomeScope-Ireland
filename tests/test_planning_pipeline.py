"""Tests for the Day 14 planning pipeline module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import planning_pipeline as pp


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestNationalLongRun:
    def test_returns_dataframe(self, tables):
        assert isinstance(pp.national_long_run(tables), pd.DataFrame)

    def test_has_expected_columns(self, tables):
        df = pp.national_long_run(tables)
        assert {"year", "total", "apartment_share_pct"}.issubset(df.columns)

    def test_latest_total_positive(self, tables):
        df = pp.national_long_run(tables)
        assert df.attrs["latest_total"] > 0

    def test_peak_before_2010(self, tables):
        df = pp.national_long_run(tables)
        assert df.attrs["peak_year"] <= 2010

    def test_apartment_share_in_range(self, tables):
        df = pp.national_long_run(tables)
        valid = df["apartment_share_pct"].dropna()
        assert (valid >= 0).all() and (valid <= 100).all()


class TestRegionalAnnual:
    def test_has_8_regions(self, tables):
        df = pp.regional_annual(tables)
        assert df["region"].nunique() == 8

    def test_latest_year_is_2025(self, tables):
        df = pp.regional_annual(tables)
        assert df.attrs["latest_year"] == 2025

    def test_total_units_non_negative(self, tables):
        df = pp.regional_annual(tables)
        assert (df["total_units"] >= 0).all()


class TestTypeMix:
    def test_apartment_share_in_range(self, tables):
        df = pp.type_mix(tables)
        assert (df["apartment_share_pct"] >= 0).all()
        assert (df["apartment_share_pct"] <= 100).all()

    def test_has_8_rows(self, tables):
        df = pp.type_mix(tables)
        assert len(df) == 8  # 2018-2025


class TestRegionComparison:
    def test_has_8_rows(self, tables):
        df = pp.region_comparison(tables)
        assert len(df) == 8

    def test_dublin_highest(self, tables):
        df = pp.region_comparison(tables)
        assert df.iloc[0]["region"] == "Dublin"

    def test_has_year_attr(self, tables):
        df = pp.region_comparison(tables)
        assert df.attrs["year"] == 2025


class TestPipelineToCompletion:
    def test_returns_dataframe(self, tables):
        assert isinstance(pp.pipeline_to_completion(tables), pd.DataFrame)

    def test_ratio_positive(self, tables):
        df = pp.pipeline_to_completion(tables)
        assert (df["ratio"] > 0).all()


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(pp.national_summary(tables), dict)

    def test_has_expected_keys(self, tables):
        s = pp.national_summary(tables)
        assert {"latest_units_permitted", "peak_year", "apartment_share_latest_pct"}.issubset(s)

    def test_peak_gt_latest(self, tables):
        s = pp.national_summary(tables)
        assert s["peak_units"] > s["latest_units_permitted"]
