"""HomeScope Ireland - Housing Crisis Intelligence Platform (Streamlit entry point).

Run from the repository root:   streamlit run dashboard/app.py

Page scripts live in ``dashboard/views/``. The folder is deliberately not called ``pages/``: Streamlit
auto-discovers a ``pages/`` directory and would bypass the grouped navigation defined below.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="HomeScope Ireland | Housing Crisis Intelligence Platform", page_icon="🏠", layout="wide",
                   initial_sidebar_state="expanded")

PAGES = {
    "Overview": [
        st.Page("views/national_overview.py", title="National Housing Overview", icon="🇮🇪", default=True),
        st.Page("views/county_comparison.py", title="County Comparison", icon="🗺️"),
    ],
    "Analysis": [
        st.Page("views/affordability.py", title="Housing Affordability", icon="💶"),
        st.Page("views/affordability_index.py", title="Affordability Index", icon="📊"),
        st.Page("views/housing_map.py", title="Advanced Housing Map", icon="🗺️"),
        st.Page("views/supply.py", title="Housing Supply", icon="🏗️"),
        st.Page("views/demand_gap.py", title="Supply-Demand Gap", icon="📉"),
        st.Page("views/forecasting.py", title="Price & Rent Forecasting", icon="📈"),
        st.Page("views/vacancy_reuse.py", title="Vacancy Reuse Opportunities", icon="♻️"),
        st.Page("views/vacancy_needs.py", title="Vacancy and Housing Needs", icon="🔑"),
        st.Page("views/homelessness.py", title="Homelessness Trends", icon="🏠"),
        st.Page("views/rent_to_income.py", title="Rent-to-Income by LA", icon="💸"),
        st.Page("views/tenure_composition.py", title="Tenure & Stock Composition", icon="🏘️"),
        st.Page("views/social_housing_need.py", title="Social Housing Need", icon="🏠"),
        st.Page("views/income_affordability_gap.py", title="Income & Affordability Gap", icon="💶"),
        st.Page("views/construction_activity.py", title="Construction Activity", icon="🏗️"),
        st.Page("views/planning_pipeline.py", title="Planning Pipeline", icon="📋"),
        st.Page("views/population_housing.py", title="Population vs Housing Supply", icon="👥"),
        st.Page("views/county_scorecard.py", title="County Housing Scorecard", icon="🏆"),
        st.Page("views/vacancy_analysis.py", title="Vacancy Deep-Dive", icon="🏚️"),
        st.Page("views/rent_dynamics.py", title="Rent Dynamics", icon="📈"),
        st.Page("views/household_formation.py", title="Household Formation", icon="👨‍👩‍👧"),
    ],
    "Reference": [
        st.Page("views/data_sources.py", title="Data Sources", icon="📂"),
    ],
    "Decision support": [
        st.Page("views/insights.py", title="Insights and Recommendations", icon="💡"),
        st.Page("views/simulator.py", title="Policy Scenario Simulator", icon="🧪"),
    ],
    "About": [
        st.Page("views/methodology.py", title="Data and Methodology", icon="📚"),
    ],
}

st.navigation(PAGES).run()
