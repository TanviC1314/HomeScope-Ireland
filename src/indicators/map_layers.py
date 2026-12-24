"""Advanced Housing Map — unified county-level layer catalogue (Phase 2 Day 6).

Assembles all county-level indicators into a consistent, switchable layer catalogue
for the multi-layer choropleth dashboard page.

Each layer is a pd.DataFrame with columns:
  county, value (numeric), formatted_value (display string), year_label (reference period)

Layer catalogue (12 layers across 5 themes):
  Supply:
    completions_per_1000      - avg annual completions per 1,000 residents (last 3 full years)
    stock_growth              - housing stock % change, Census 2016-2022
  Affordability:
    rent_latest               - latest quarter avg monthly RTB rent (EUR)
    rent_change_since_2019    - % change in avg rent since Q4 2019
    affordability_index       - county affordability pressure index (0-100, 100 = most pressured)
  Vacancy:
    vacancy_rate              - ESB-estimated vacancy rate, Q4 latest
    long_term_vacancy_share   - long-term vacant as % of all vacant, Q4 2024
  Demand / population:
    population_growth         - population % change 2016-2022 (Census)
    demand_gap_per_1000       - latest annual demand gap per 1,000 residents (national model)
  Social / need:
    social_need_per_1000      - families with children in need of social housing per 1,000 HH
    social_rented_share       - share of households in social rented tenure, Census 2022
  Opportunity:
    vacancy_opportunity_score - composite reuse opportunity score (0-1, 1 = highest priority)

Usage:
    layers = all_layers(tables)       → dict[layer_id, pd.DataFrame]
    meta   = layer_catalogue()        → list[LayerMeta]
    df     = layers["rent_latest"]    → county, value, formatted_value, year_label
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from src.indicators import calculations as calc
from src.indicators import affordability_index as ai
from src.indicators import vacancy_reuse as vr
from src.indicators import demand_gap as dg

Tables = Dict[str, pd.DataFrame]


@dataclass(frozen=True)
class LayerMeta:
    id: str
    label: str
    theme: str
    unit: str
    fmt: str            # Python format spec, e.g. ",.1f"
    reading: str        # "higher = more X"
    period: str
    source: str
    direction: str      # "high_bad" | "high_good" | "neutral"
    colorscale: str     # "sequential_blue" | "sequential_red" | "diverging" | "sequential_green"


LAYER_META: List[LayerMeta] = [
    LayerMeta("completions_per_1000", "Completions per 1,000 residents", "Supply",
              "per 1,000", ",.1f", "Higher = more new supply per person",
              "Avg of last 3 full years", "CSO NDQ06, CSO F1003",
              "high_good", "sequential_green"),
    LayerMeta("stock_growth", "Housing stock growth 2016-2022", "Supply",
              "%", ",.1f", "Higher = faster stock growth",
              "Census 2016 to 2022", "CSO F2020",
              "high_good", "sequential_green"),
    LayerMeta("rent_latest", "Average monthly rent (latest)", "Affordability",
              "EUR / month", ",.0f", "Higher = more expensive for renters",
              "Latest available quarter (RTB)", "CSO RIQ02",
              "high_bad", "sequential_red"),
    LayerMeta("rent_change_since_2019", "Rent change since Q4 2019", "Affordability",
              "%", ",.1f", "Higher = rents have risen more",
              "Q4 2019 to latest quarter", "CSO RIQ02",
              "high_bad", "sequential_red"),
    LayerMeta("affordability_index", "Affordability pressure index", "Affordability",
              "score (0-100)", ",.0f", "Higher = more affordability pressure",
              "Components: 2019-latest", "CSO TRS38, RIQ02, RAA02, HPM09",
              "high_bad", "sequential_red"),
    LayerMeta("vacancy_rate", "Estimated vacancy rate", "Vacancy",
              "%", ",.1f", "Higher = more vacant homes",
              "Q4 latest (ESB-based)", "CSO VAC14",
              "neutral", "sequential_blue"),
    LayerMeta("long_term_vacancy_share", "Long-term vacant share", "Vacancy",
              "% of vacant", ",.1f", "Higher = more persistently vacant homes",
              "Q4 2024", "CSO VAC23",
              "high_bad", "sequential_red"),
    LayerMeta("population_growth", "Population growth 2016-2022", "Demand",
              "%", ",.1f", "Higher = faster growing county",
              "Census 2016 to 2022", "CSO F1003",
              "neutral", "sequential_blue"),
    LayerMeta("demand_gap_per_1000", "Demand-supply gap per 1,000 residents", "Demand",
              "per 1,000", ",.1f", "Positive = estimated shortfall per 1,000 people",
              "Latest year (national model, central scenario)", "CSO PEA08, NDQ06",
              "high_bad", "diverging"),
    LayerMeta("social_need_per_1000", "Social housing need per 1,000 households", "Social need",
              "per 1,000", ",.1f", "Higher = more families with children in need",
              "Latest year in SCA10", "CSO SCA10, F2001",
              "high_bad", "sequential_red"),
    LayerMeta("social_rented_share", "Social rented share of households", "Social need",
              "%", ",.1f", "Higher = more existing social stock",
              "Census 2022", "CSO F2004",
              "neutral", "sequential_blue"),
    LayerMeta("vacancy_opportunity_score", "Vacancy reuse opportunity score", "Opportunity",
              "score (0-1)", ",.3f", "Higher = greater priority for bringing vacants back into use",
              "Q4 2024 vacancy + 2024 rents", "CSO VAC14, VAC23, RIQ02",
              "neutral", "sequential_green"),
]

LAYER_CATALOGUE: Dict[str, LayerMeta] = {m.id: m for m in LAYER_META}
THEMES = list(dict.fromkeys(m.theme for m in LAYER_META))
COLORSCALES = {
    "sequential_blue": ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
    "sequential_red": ["#fee5d9", "#fcbba1", "#fc9272", "#fb6a4a", "#ef3b2c", "#cb181d", "#99000d"],
    "sequential_green": ["#edf8e9", "#c7e9c0", "#a1d99b", "#74c476", "#41ab5d", "#238b45", "#005a32"],
    "diverging": ["#2a78d6", "#f0efec", "#e34948"],
}


# ---------------------------------------------------------------------------- layer builders
def _fmt(series: pd.Series, fmt_spec: str) -> pd.Series:
    return series.apply(lambda v: f"{v:{fmt_spec}}" if pd.notna(v) else "N/A")


def _layer(county_series: pd.Series, meta: LayerMeta, year_label: str = "") -> pd.DataFrame:
    df = county_series.reset_index()
    df.columns = ["county", "value"]
    df["formatted_value"] = _fmt(df["value"], meta.fmt)
    df["year_label"] = year_label
    return df.sort_values("county").reset_index(drop=True)


def all_layers(t: Tables) -> Dict[str, pd.DataFrame]:
    """Return all 12 map layers as a dict of DataFrames (county, value, formatted_value, year_label)."""
    layers: Dict[str, pd.DataFrame] = {}

    # --- completions per 1,000 ---
    cp = calc.completions_per_1000(t).set_index("county")
    layers["completions_per_1000"] = _layer(
        cp["completions_per_1000"],
        LAYER_CATALOGUE["completions_per_1000"], "Avg last 3 full years"
    )

    # --- stock growth ---
    cg = calc.census_growth(t).set_index("county")
    layers["stock_growth"] = _layer(
        cg["stock_growth_pct"],
        LAYER_CATALOGUE["stock_growth"], "Census 2016-2022"
    )

    # --- rent latest ---
    rc = calc.rent_change(t).set_index("county")
    layers["rent_latest"] = _layer(
        rc["rent_latest"],
        LAYER_CATALOGUE["rent_latest"], "Latest quarter"
    )

    # --- rent change since 2019 (change_since_base_pct) ---
    layers["rent_change_since_2019"] = _layer(
        rc["change_since_base_pct"],
        LAYER_CATALOGUE["rent_change_since_2019"], "Base (Q4 2019) → latest"
    )

    # --- affordability index ---
    ai_df = ai.ranked_table(t).set_index("county")
    layers["affordability_index"] = _layer(
        ai_df["index"],  # 0-100 composite score (100 = highest pressure)
        LAYER_CATALOGUE["affordability_index"], "Components: 2019-latest"
    )

    # --- vacancy rate ---
    vc = calc.vacancy_by_county(t).set_index("county")
    layers["vacancy_rate"] = _layer(
        vc["vacancy_rate_pct"],
        LAYER_CATALOGUE["vacancy_rate"], f"Q4 {vc.attrs.get('year', 'latest')}"
    )

    # --- long-term vacancy share ---
    layers["long_term_vacancy_share"] = _layer(
        vc["long_term_share_pct"],
        LAYER_CATALOGUE["long_term_vacancy_share"], "Q4 2024"
    )

    # --- population growth ---
    layers["population_growth"] = _layer(
        cg["population_growth_pct"],
        LAYER_CATALOGUE["population_growth"], "Census 2016-2022"
    )

    # --- demand gap per 1,000 ---
    cg_df = dg.county_gap(t)
    latest_gap_year = int(cg_df["year"].max())
    gap_latest = cg_df[cg_df["year"] == latest_gap_year].set_index("county")
    pop_latest = (t["population_county_estimates"]
                  .query("year == @latest_gap_year")
                  .set_index("county")["population"])
    gap_per_1000 = 1000 * gap_latest["gap"] / pop_latest
    gap_per_1000.name = "gap_per_1000"
    layers["demand_gap_per_1000"] = _layer(
        gap_per_1000,
        LAYER_CATALOGUE["demand_gap_per_1000"], f"Central scenario, {latest_gap_year}"
    )

    # --- social need per 1,000 ---
    sn = calc.social_need(t).set_index("county")
    layers["social_need_per_1000"] = _layer(
        sn["need_per_1000_households"],
        LAYER_CATALOGUE["social_need_per_1000"], f"SCA10 latest year"
    )

    # --- social rented share ---
    ts = calc.tenure_shares(t).set_index("county")
    layers["social_rented_share"] = _layer(
        ts["social_rented_pct"],
        LAYER_CATALOGUE["social_rented_share"], "Census 2022"
    )

    # --- vacancy opportunity score ---
    opp = vr.opportunity_score(t).set_index("county")
    layers["vacancy_opportunity_score"] = _layer(
        opp["score"],
        LAYER_CATALOGUE["vacancy_opportunity_score"], "Q4 2024 + rents latest"
    )

    return layers


def compare_two_layers(t: Tables, layer_a: str, layer_b: str) -> pd.DataFrame:
    """Return a merged county DataFrame for side-by-side comparison of two layers."""
    layers = all_layers(t)
    la = layers[layer_a].rename(columns={"value": "value_a", "formatted_value": "fmt_a"})
    lb = layers[layer_b].rename(columns={"value": "value_b", "formatted_value": "fmt_b"})
    merged = la[["county", "value_a", "fmt_a"]].merge(lb[["county", "value_b", "fmt_b"]], on="county")
    meta_a = LAYER_CATALOGUE[layer_a]
    meta_b = LAYER_CATALOGUE[layer_b]
    merged.attrs["label_a"] = meta_a.label
    merged.attrs["label_b"] = meta_b.label
    merged.attrs["unit_a"] = meta_a.unit
    merged.attrs["unit_b"] = meta_b.unit
    return merged


def layer_catalogue() -> List[LayerMeta]:
    return LAYER_META


# ---------------------------------------------------------------------------- helper (scorecard fallback)
def _build_scorecard(t: Tables) -> pd.DataFrame:
    """Minimal scorecard with completions_per_1000, used if calc.scorecard_county doesn't exist."""
    comp = (t["completions_quarterly"]
            .query("year >= year.max() - 2 and year <= year.max()")
            .groupby("county")["completions"].sum()
            / 3)  # avg annual
    pop = (t["population_census"].query("census_year == 2022")
           .set_index("county")["population"])
    cper = (1000 * comp / pop).rename("completions_per_1000").reset_index()
    cper.columns = ["county", "completions_per_1000"]
    return cper
