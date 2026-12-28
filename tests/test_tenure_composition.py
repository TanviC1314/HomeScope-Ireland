"""Tests for the Day 10 tenure composition module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import tenure_composition as tc


class TestTenureShares:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def df(self, tables):
        return tc.tenure_shares(tables)

    def test_returns_dataframe(self, df):
        assert isinstance(df, pd.DataFrame)

    def test_has_expected_columns(self, df):
        assert {"county", "tenure_type", "households", "pct_of_total"}.issubset(df.columns)

    def test_excludes_total_row(self, df):
        assert "All types of occupancy" not in df["tenure_type"].values

    def test_pct_sums_near_100_per_county(self, df):
        # Base total includes "Not stated"; sum of non-not-stated categories is ~93-97%
        totals = df.groupby("county")["pct_of_total"].sum()
        assert ((totals - 100).abs() < 10).all()

    def test_26_counties(self, df):
        assert df["county"].nunique() == 26

    def test_has_census_year_attr(self, df):
        assert df.attrs.get("census_year") == 2022


class TestTenureNational:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def nat(self, tables):
        return tc.tenure_national(tables)

    def test_returns_dataframe(self, nat):
        assert isinstance(nat, pd.DataFrame)

    def test_has_group_column(self, nat):
        assert "group" in nat.columns

    def test_groups_cover_expected_values(self, nat):
        assert set(nat["group"].unique()) <= {"Owner-occupied", "Rented", "Other"}

    def test_total_households_positive(self, nat):
        assert nat.attrs.get("total_households", 0) > 1_000_000

    def test_owner_occupied_majority(self, nat):
        owner_pct = nat.loc[nat["group"] == "Owner-occupied", "pct_of_total"].sum()
        assert owner_pct > 50


class TestStockChange:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def sc(self, tables):
        return tc.stock_change(tables)

    def test_returns_dataframe(self, sc):
        assert isinstance(sc, pd.DataFrame)

    def test_has_26_rows(self, sc):
        assert len(sc) == 26

    def test_stock_2022_gt_2016_nationally(self, sc):
        assert sc.attrs["total_stock_2022"] > sc.attrs["total_stock_2016"]

    def test_national_change_positive(self, sc):
        assert sc.attrs["national_change_pct"] > 0

    def test_vacancy_rates_in_valid_range(self, sc):
        assert (sc["vacancy_rate_2016"] >= 0).all()
        assert (sc["vacancy_rate_2022"] >= 0).all()
        assert (sc["vacancy_rate_2016"] < 50).all()


class TestRentingPressure:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def rp(self, tables):
        return tc.renting_pressure(tables)

    def test_returns_26_counties(self, rp):
        assert len(rp) == 26

    def test_dublin_highest_rented(self, rp):
        assert rp.iloc[0]["county"] == "Dublin"

    def test_pcts_in_valid_range(self, rp):
        for col in ["owner_pct", "private_rented_pct", "social_rented_pct", "total_rented_pct"]:
            assert (rp[col] >= 0).all() and (rp[col] <= 100).all()

    def test_total_rented_lt_100(self, rp):
        assert (rp["total_rented_pct"] < 100).all()


class TestNationalSummary:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_returns_dict(self, tables):
        assert isinstance(tc.national_summary(tables), dict)

    def test_has_expected_keys(self, tables):
        s = tc.national_summary(tables)
        assert {"owner_occupied_pct", "rented_pct", "stock_2022", "stock_change_pct"}.issubset(s.keys())

    def test_owner_plus_rented_near_100(self, tables):
        s = tc.national_summary(tables)
        total = s["owner_occupied_pct"] + s["rented_pct"]
        assert 90 <= total <= 102
