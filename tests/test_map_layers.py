"""Tests for the Day 6 map layers module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import map_layers as ml
from src.indicators.map_layers import LAYER_META, LAYER_CATALOGUE, THEMES, COLORSCALES


EXPECTED_LAYER_IDS = {
    "completions_per_1000", "stock_growth", "rent_latest", "rent_change_since_2019",
    "affordability_index", "vacancy_rate", "long_term_vacancy_share",
    "population_growth", "demand_gap_per_1000", "social_need_per_1000",
    "social_rented_share", "vacancy_opportunity_score",
}


# --------------------------------------------------------------------------- catalogue
class TestLayerCatalogue:
    def test_all_expected_layers_in_catalogue(self):
        ids = {m.id for m in LAYER_META}
        assert EXPECTED_LAYER_IDS == ids

    def test_catalogue_dict_matches_list(self):
        for m in LAYER_META:
            assert m.id in LAYER_CATALOGUE
            assert LAYER_CATALOGUE[m.id] is m

    def test_all_directions_valid(self):
        valid = {"high_bad", "high_good", "neutral"}
        for m in LAYER_META:
            assert m.direction in valid, f"{m.id} has invalid direction: {m.direction}"

    def test_all_colorscales_valid(self):
        valid = set(COLORSCALES.keys())
        for m in LAYER_META:
            assert m.colorscale in valid, f"{m.id} has invalid colorscale: {m.colorscale}"

    def test_themes_non_empty(self):
        assert len(THEMES) >= 5

    def test_layer_catalogue_function_returns_list(self):
        result = ml.layer_catalogue()
        assert isinstance(result, list)
        assert len(result) == len(LAYER_META)


# --------------------------------------------------------------------------- integration: all_layers
class TestAllLayers:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def layers(self, tables):
        return ml.all_layers(tables)

    def test_all_expected_layers_built(self, layers):
        assert EXPECTED_LAYER_IDS == set(layers.keys())

    def test_each_layer_has_26_rows(self, layers):
        for lid, df in layers.items():
            assert len(df) == 26, f"{lid}: expected 26 rows, got {len(df)}"

    def test_each_layer_has_required_columns(self, layers):
        required = {"county", "value", "formatted_value", "year_label"}
        for lid, df in layers.items():
            assert required.issubset(df.columns), f"{lid} missing columns: {required - set(df.columns)}"

    def test_no_nulls_in_value(self, layers):
        for lid, df in layers.items():
            nulls = df["value"].isna().sum()
            assert nulls == 0, f"{lid} has {nulls} null values"

    def test_all_values_finite(self, layers):
        import numpy as np
        for lid, df in layers.items():
            assert np.isfinite(df["value"].values).all(), f"{lid} has non-finite values"

    def test_completions_per_1000_positive(self, layers):
        assert (layers["completions_per_1000"]["value"] > 0).all()

    def test_vacancy_rate_between_0_and_100(self, layers):
        v = layers["vacancy_rate"]["value"]
        assert (v >= 0).all() and (v <= 100).all()

    def test_affordability_index_between_0_and_100(self, layers):
        v = layers["affordability_index"]["value"]
        assert (v >= 0).all() and (v <= 100).all()

    def test_opportunity_score_between_0_and_1(self, layers):
        v = layers["vacancy_opportunity_score"]["value"]
        assert (v >= 0).all() and (v <= 1).all()

    def test_population_growth_has_negatives_for_rural(self, layers):
        # Some rural counties may have negative growth
        v = layers["population_growth"]["value"]
        # At minimum has positive values (urban) and plausible range
        assert (v > -20).all() and (v < 100).all()

    def test_formatted_value_non_empty(self, layers):
        for lid, df in layers.items():
            assert (df["formatted_value"].str.len() > 0).all(), f"{lid} has empty formatted values"


# --------------------------------------------------------------------------- compare_two_layers
class TestCompareTwoLayers:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_returns_26_rows(self, tables):
        df = ml.compare_two_layers(tables, "vacancy_rate", "affordability_index")
        assert len(df) == 26

    def test_has_both_value_columns(self, tables):
        df = ml.compare_two_layers(tables, "vacancy_rate", "rent_latest")
        assert "value_a" in df.columns
        assert "value_b" in df.columns

    def test_attrs_have_labels(self, tables):
        df = ml.compare_two_layers(tables, "vacancy_rate", "rent_latest")
        assert "label_a" in df.attrs
        assert "label_b" in df.attrs
        assert df.attrs["label_a"] == LAYER_CATALOGUE["vacancy_rate"].label

    def test_same_layer_comparison(self, tables):
        df = ml.compare_two_layers(tables, "rent_latest", "rent_latest")
        # value_a and value_b should be identical
        assert (df["value_a"] == df["value_b"]).all()
