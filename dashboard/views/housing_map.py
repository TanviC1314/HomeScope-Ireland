"""Advanced Ireland Housing Map — multi-layer interactive choropleth (Phase 2 Day 6)."""
from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from dashboard.components import data as D
from dashboard.components import charts as C
from src.indicators import map_layers as ml

st.set_page_config(page_title="Housing Map", layout="wide")

THEME_ICONS = {
    "Supply": "🏗️",
    "Affordability": "💰",
    "Vacancy": "🏚️",
    "Demand": "📈",
    "Social need": "🤝",
    "Opportunity": "♻️",
}


@st.cache_data(show_spinner=False)
def _load_layers() -> dict:
    return ml.all_layers(D.get_tables()[0])


@st.cache_resource(show_spinner=False)
def _geojson() -> dict:
    return D.counties_geojson()


def _colorscale_for_layer(layer_id: str):
    meta = ml.LAYER_CATALOGUE[layer_id]
    return ml.COLORSCALES.get(meta.colorscale, ml.COLORSCALES["sequential_blue"])


def _map_figure(layer_id: str, layers: dict, geojson: dict, highlight: list[str]) -> go.Figure:
    df = layers[layer_id].copy()
    meta = ml.LAYER_CATALOGUE[layer_id]
    colorscale = _colorscale_for_layer(layer_id)
    fig = C.county_map(df, geojson, value="value", label=f"{meta.label} ({meta.unit})",
                       highlight=highlight, fmt=meta.fmt)
    # Override the color scale with layer-specific one
    fig.update_traces(colorscale=colorscale, selector={"type": "choropleth"})
    fig.update_layout(coloraxis_colorbar=dict(
        title=dict(text=meta.unit, font=dict(size=11)),
        thickness=12, len=0.7, tickfont=dict(size=10)
    ))
    return fig


def _county_stats_table(county: str, layers: dict) -> pd.DataFrame:
    rows = []
    for layer_id, df in layers.items():
        meta = ml.LAYER_CATALOGUE[layer_id]
        row = df[df["county"] == county]
        if row.empty:
            continue
        rows.append({
            "Theme": f"{THEME_ICONS.get(meta.theme, '')} {meta.theme}",
            "Indicator": meta.label,
            "Value": row["formatted_value"].iloc[0],
            "Unit": meta.unit,
            "Period": row["year_label"].iloc[0],
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- page layout
def main():
    st.title("🗺️ Advanced Ireland Housing Map")
    st.caption("12 switchable county-level layers across 5 themes — supply, affordability, "
               "vacancy, demand and social need.")

    with st.spinner("Loading map data…"):
        layers = _load_layers()
        geojson = _geojson()

    all_counties = sorted(layers["rent_latest"]["county"].tolist())
    catalogue = ml.layer_catalogue()
    themes = ml.THEMES

    # ---- sidebar controls ----
    with st.sidebar:
        st.header("Map controls")

        # Layer grouper
        theme_filter = st.selectbox(
            "Theme", ["All themes"] + themes, key="hm_theme"
        )
        theme_meta = [m for m in catalogue
                      if theme_filter == "All themes" or m.theme == theme_filter]

        layer_options = {f"{THEME_ICONS.get(m.theme, '')} {m.label}": m.id for m in theme_meta}
        selected_label = st.selectbox(
            "Layer", list(layer_options.keys()), key="hm_layer"
        )
        layer_id = layer_options[selected_label]
        meta = ml.LAYER_CATALOGUE[layer_id]

        st.divider()
        highlight_counties = st.multiselect(
            "Highlight counties", all_counties, key="hm_highlight"
        )
        st.divider()
        compare_on = st.toggle("Side-by-side comparison", key="hm_compare")
        if compare_on:
            layer_b_label = st.selectbox(
                "Compare with", list(layer_options.keys()), index=min(1, len(layer_options) - 1),
                key="hm_layer_b"
            )
            layer_id_b = layer_options[layer_b_label]

        st.divider()
        county_detail = st.selectbox(
            "County detail panel", ["(none)"] + all_counties, key="hm_county"
        )

    # ---- main area ----
    if compare_on:
        col_a, col_b = st.columns(2)
        with col_a:
            meta_a = ml.LAYER_CATALOGUE[layer_id]
            st.subheader(f"{THEME_ICONS.get(meta_a.theme, '')} {meta_a.label}")
            st.caption(f"**Period:** {meta_a.period}  |  **Source:** {meta_a.source}")
            st.plotly_chart(
                _map_figure(layer_id, layers, geojson, highlight_counties),
                use_container_width=True, key="hm_map_a"
            )
        with col_b:
            meta_b = ml.LAYER_CATALOGUE[layer_id_b]
            st.subheader(f"{THEME_ICONS.get(meta_b.theme, '')} {meta_b.label}")
            st.caption(f"**Period:** {meta_b.period}  |  **Source:** {meta_b.source}")
            st.plotly_chart(
                _map_figure(layer_id_b, layers, geojson, highlight_counties),
                use_container_width=True, key="hm_map_b"
            )
    else:
        st.subheader(f"{THEME_ICONS.get(meta.theme, '')} {meta.label}")
        col_meta, _ = st.columns([3, 1])
        with col_meta:
            st.caption(
                f"**Period:** {meta.period}  |  "
                f"**Source:** {meta.source}  |  "
                f"**Reading:** {meta.reading}"
            )
        st.plotly_chart(
            _map_figure(layer_id, layers, geojson, highlight_counties),
            use_container_width=True, key="hm_main_map"
        )

        # --- summary stats row ---
        df_layer = layers[layer_id]
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("National median", f"{df_layer['value'].median():{meta.fmt}}")
        with col2:
            st.metric("National mean", f"{df_layer['value'].mean():{meta.fmt}}")
        with col3:
            top_county = df_layer.loc[df_layer["value"].idxmax(), "county"]
            top_val = df_layer["value"].max()
            st.metric("Highest", f"{top_val:{meta.fmt}}", f"{top_county}")
        with col4:
            bot_county = df_layer.loc[df_layer["value"].idxmin(), "county"]
            bot_val = df_layer["value"].min()
            st.metric("Lowest", f"{bot_val:{meta.fmt}}", f"{bot_county}")

        # --- ranked table ---
        with st.expander("All counties ranked", expanded=False):
            ranked = df_layer.copy().sort_values("value", ascending=False).reset_index(drop=True)
            ranked.index += 1
            st.dataframe(
                ranked[["county", "formatted_value", "year_label"]].rename(
                    columns={"county": "County", "formatted_value": meta.unit, "year_label": "Period"}
                ),
                use_container_width=True, key="hm_ranked_table"
            )

    # --- county detail panel ---
    if county_detail != "(none)":
        st.divider()
        st.subheader(f"County profile: {county_detail}")
        stats_df = _county_stats_table(county_detail, layers)
        st.dataframe(stats_df, use_container_width=True, hide_index=True, key="hm_county_stats")

    # --- methodology ---
    with st.expander("Layer catalogue & methodology", expanded=False):
        rows = [
            {
                "Theme": f"{THEME_ICONS.get(m.theme, '')} {m.theme}",
                "Layer": m.label,
                "Unit": m.unit,
                "Period": m.period,
                "Source": m.source,
                "Reading": m.reading,
            }
            for m in catalogue
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True,
                     hide_index=True, key="hm_catalogue_table")


main()
