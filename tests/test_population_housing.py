"""Tests for the Day 15 population vs housing supply module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import population_housing as ph


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestPopulationTrend:
    def test_returns_dataframe(self, tables):
        assert isinstance(ph.population_trend(tables), pd.DataFrame)

    def test_26_counties(self, tables):
        df = ph.population_trend(tables)
        assert df["county"].nunique() == 26

    def test_national_population_positive(self, tables):
        df = ph.population_trend(tables)
        assert df.attrs["national_population"] > 5_000_000

    def test_latest_year_attr(self, tables):
        df = ph.population_trend(tables)
        assert df.attrs["latest_year"] == 2026


class TestSupplyVsDemand:
    def test_returns_dataframe(self, tables):
        assert isinstance(ph.supply_vs_demand(tables), pd.DataFrame)

    def test_has_expected_columns(self, tables):
        df = ph.supply_vs_demand(tables)
        assert {"county", "year", "completions", "pop_growth"}.issubset(df.columns)

    def test_26_counties_in_latest(self, tables):
        df = ph.supply_vs_demand(tables)
        latest = df[df["year"] == df["year"].max()]
        assert latest["county"].nunique() == 26


class TestHousingStressIndex:
    def test_returns_26_rows(self, tables):
        df = ph.housing_stress_index(tables)
        assert len(df) == 26

    def test_stress_score_in_range(self, tables):
        df = ph.housing_stress_index(tables)
        assert (df["stress_score"] >= 0).all()
        assert (df["stress_score"] <= 100).all()

    def test_has_stress_rank(self, tables):
        df = ph.housing_stress_index(tables)
        assert "stress_rank" in df.columns

    def test_completions_per_1000_non_negative(self, tables):
        df = ph.housing_stress_index(tables)
        assert (df["completions_per_1000_pop"] >= 0).all()


class TestNationalPopulation:
    def test_returns_dataframe(self, tables):
        assert isinstance(ph.national_population(tables), pd.DataFrame)

    def test_has_1971(self, tables):
        df = ph.national_population(tables)
        assert 1971 in df["year"].values

    def test_population_growing(self, tables):
        df = ph.national_population(tables)
        assert df.iloc[-1]["population"] > df.iloc[0]["population"]


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(ph.national_summary(tables), dict)

    def test_national_population_gt_5m(self, tables):
        s = ph.national_summary(tables)
        assert s["national_population"] > 5_000_000

    def test_has_expected_keys(self, tables):
        s = ph.national_summary(tables)
        assert {"highest_stress_county", "fastest_growing_county"}.issubset(s)
