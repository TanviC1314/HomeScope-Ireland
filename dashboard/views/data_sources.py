"""Day 20 dashboard: Data Sources & Coverage."""
import streamlit as st
import plotly.express as px

from src.database.repository import load_tables

st.set_page_config(page_title="Data Sources", page_icon="📂", layout="wide")
st.title("📂 Data Sources & Coverage")
st.caption("All 20 CSO datasets used in this project · Creative Commons licensed · CC BY 4.0")

@st.cache_data(ttl=3600)
def _load():
    t, _ = load_tables("csv")
    return t

tables = _load()
ds = tables["data_sources"].copy()

# --- KPIs ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Datasets", len(ds))
c2.metric("All downloaded", f"{(ds['status']=='downloaded').sum()}/{len(ds)}")
c3.metric("Themes covered", ds["theme"].nunique())
c4.metric("Total raw rows", f"{int(ds['raw_rows'].sum()):,}")

st.divider()

# --- theme breakdown chart ---
theme_counts = ds.groupby("theme").size().reset_index(name="datasets").sort_values("datasets")
fig = px.bar(
    theme_counts,
    x="datasets", y="theme", orientation="h",
    color="theme",
    title="Datasets by theme",
    labels={"datasets": "Number of datasets", "theme": ""},
)
fig.update_layout(height=300, showlegend=False, coloraxis_showscale=False)
st.plotly_chart(fig, use_container_width=True)

st.divider()

# --- filterable table ---
theme_opts = ["All"] + sorted(ds["theme"].unique())
sel_theme = st.selectbox("Filter by theme", theme_opts)
view = ds if sel_theme == "All" else ds[ds["theme"] == sel_theme]

st.dataframe(
    view[["source_key", "title", "provider", "theme", "granularity",
          "reference_period", "raw_rows", "use_in_project", "notes"]]
    .rename(columns={
        "source_key": "Key",
        "title": "Dataset title",
        "provider": "Provider",
        "theme": "Theme",
        "granularity": "Granularity",
        "reference_period": "Period",
        "raw_rows": "Raw rows",
        "use_in_project": "Used for",
        "notes": "Notes",
    }),
    use_container_width=True,
    hide_index=True,
    height=500,
)

st.caption(
    "All datasets sourced from the Central Statistics Office (CSO) under a "
    "[CC BY 4.0 licence](https://creativecommons.org/licenses/by/4.0/). "
    "Retrieved between November 2026 and December 2026."
)
