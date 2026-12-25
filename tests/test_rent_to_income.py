"""Tests for the Day 9 rent-to-income indicator module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import rent_to_income as rti


class TestRentBurdenTable:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def df(self, tables):
        return rti.rent_burden_table(tables)

    def test_returns_dataframe(self, df):
        assert isinstance(df, pd.DataFrame)

    def test_has_31_las(self, df):
        assert len(df) == 31

    def test_has_expected_columns(self, df):
        required = {"la_name", "county", "median_rent_pct_income",
                    "pct_tenants_40plus", "pct_tenants_50plus", "burden_tier"}
        assert required.issubset(df.columns)

    def test_no_null_median_pct(self, df):
        assert df["median_rent_pct_income"].isna().sum() == 0

    def test_pct_in_valid_range(self, df):
        assert (df["median_rent_pct_income"] >= 0).all()
        assert (df["median_rent_pct_income"] <= 100).all()

    def test_sorted_descending(self, df):
        vals = df["median_rent_pct_income"].tolist()
        assert vals == sorted(vals, reverse=True)

    def test_has_year_attr(self, df):
        assert "year" in df.attrs
        assert df.attrs["year"] >= 2020

    def test_all_las_have_tier(self, df):
        assert df["burden_tier"].isna().sum() == 0


class TestBurdenTiers:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_returns_dataframe(self, tables):
        assert isinstance(rti.burden_tiers(tables), pd.DataFrame)

    def test_has_tier_order_column(self, tables):
        df = rti.burden_tiers(tables)
        assert "tier_order" in df.columns

    def test_all_las_accounted_for(self, tables):
        df = rti.burden_tiers(tables)
        assert df["n_las"].sum() == 31


class TestCountyRollup:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def rollup(self, tables):
        return rti.county_rollup(tables)

    def test_returns_dataframe(self, rollup):
        assert isinstance(rollup, pd.DataFrame)

    def test_has_county_column(self, rollup):
        assert "county" in rollup.columns

    def test_at_least_26_counties(self, rollup):
        assert len(rollup) >= 26

    def test_no_null_values(self, rollup):
        assert rollup["median_rent_pct_income"].isna().sum() == 0

    def test_sorted_descending(self, rollup):
        vals = rollup["median_rent_pct_income"].tolist()
        assert vals == sorted(vals, reverse=True)


class TestNationalSummary:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_returns_dict(self, tables):
        assert isinstance(rti.national_summary(tables), dict)

    def test_has_expected_keys(self, tables):
        s = rti.national_summary(tables)
        assert {"year", "n_las", "national_median_pct", "highest_la", "lowest_la"}.issubset(s.keys())

    def test_national_median_in_range(self, tables):
        s = rti.national_summary(tables)
        assert 10 <= s["national_median_pct"] <= 60

    def test_highest_pct_gt_lowest(self, tables):
        s = rti.national_summary(tables)
        assert s["highest_pct"] > s["lowest_pct"]


class TestWorstBestLAs:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_worst_las_returns_n_rows(self, tables):
        df = rti.worst_las(tables, n=5)
        assert len(df) == 5

    def test_worst_las_sorted_descending(self, tables):
        df = rti.worst_las(tables, n=10)
        vals = df["median_rent_pct_income"].tolist()
        assert vals == sorted(vals, reverse=True)

    def test_best_las_returns_n_rows(self, tables):
        df = rti.best_las(tables, n=5)
        assert len(df) == 5

    def test_best_las_sorted_ascending(self, tables):
        df = rti.best_las(tables, n=10)
        vals = df["median_rent_pct_income"].tolist()
        assert vals == sorted(vals)

    def test_worst_and_best_no_overlap(self, tables):
        worst = set(rti.worst_las(tables, n=5)["la_name"])
        best = set(rti.best_las(tables, n=5)["la_name"])
        assert len(worst & best) == 0
