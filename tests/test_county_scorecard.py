"""Tests for the Day 16 county housing scorecard module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import county_scorecard as cs


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestScorecard:
    @pytest.fixture(scope="class")
    def sc(self, tables):
        return cs.scorecard(tables)

    def test_returns_dataframe(self, sc):
        assert isinstance(sc, pd.DataFrame)

    def test_has_26_rows(self, sc):
        assert len(sc) == 26

    def test_has_expected_columns(self, sc):
        expected = {"county", "supply_score", "affordability_score",
                    "vacancy_score", "social_need_score", "growth_score",
                    "overall_score", "rank"}
        assert expected.issubset(sc.columns)

    def test_scores_in_valid_range(self, sc):
        for col in cs.DIMENSIONS + ["overall_score"]:
            assert (sc[col] >= 0).all(), f"{col} has negative values"
            assert (sc[col] <= 10).all(), f"{col} exceeds 10"

    def test_ranks_unique(self, sc):
        # Ranks should cover 1..26 (min-max)
        assert sc["rank"].min() == 1
        assert sc["rank"].max() == 26

    def test_sorted_descending_by_score(self, sc):
        assert sc["overall_score"].is_monotonic_decreasing

    def test_has_data_notes_attr(self, sc):
        assert sc.attrs.get("data_notes")


class TestDimensionSummary:
    def test_returns_5_rows(self, tables):
        df = cs.dimension_summary(tables)
        assert len(df) == 5

    def test_all_scores_in_range(self, tables):
        df = cs.dimension_summary(tables)
        assert (df["national_avg_score"] >= 0).all()
        assert (df["national_avg_score"] <= 10).all()

    def test_has_expected_columns(self, tables):
        df = cs.dimension_summary(tables)
        assert {"dimension", "label", "national_avg_score"}.issubset(df.columns)
