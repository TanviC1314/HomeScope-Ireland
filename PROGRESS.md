# Progress log

## Phase 1 - complete working project (Day 1)

| Module | Status | Evidence |
|---|---|---|
| A. Data collection | Done | `src/data_collection` - registry of 19 datasets + 90 monthly reports, retries, graceful failure with manual instructions, provenance manifest with SHA-256, PxStat subset query for the oversized rents table |
| B. Cleaning | Done | `src/data_cleaning` - 87 recorded checks, 0 warnings; reconciliation to published totals; raw files untouched |
| C. PostgreSQL | Done | `database/schema.sql`, generated `seed_data.sql`, loader (full refresh), Docker Compose |
| D. SQL analytics | Done | 20 documented queries, all executed; results snapshot in `docs/SQL_RESULTS.md` |
| E. Indicators | Done | `src/indicators` - 23 documented indicators; no arbitrary composite scores |
| F. Dashboard | Done | 8 pages, interactive filters, OSi county map, KPI cards, insights |
| G. Scenario simulator | Done | Hypothetical, documented assumptions, renovation capped by an assumed suitable pool |
| H. Testing | Done | 113 pytest tests: loading, cleaning, KPIs vs raw source files, scenarios, PostgreSQL, dashboard (AppTest) |
| J. Phase 2, Day 2 - Affordability Index | Done | `src/indicators/affordability_index.py`: 4-component county index, adjustable weights, sensitivity analysis (6 scenarios, drop-one, 3 standardisations, 5,000 random weight sets), dashboard page, `docs/AFFORDABILITY_INDEX.md`, 27 new tests (140 total) |
| K. Phase 2, Day 3 - Supply-Demand Gap | Done | `src/indicators/demand_gap.py`: national gap with low/central/high scenario bands, county gap from PEA08, demand decomposition; CSO PEA08 data cleaned and loaded (260 rows); dashboard page "Supply-Demand Gap", `docs/DEMAND_GAP.md`, 17 new tests (159 total) |
| L. Phase 2, Day 4 - Housing Price Forecasting | Done | `src/indicators/forecasting.py`: Naive, Seasonal naive and Holt-Winters ETS on quarterly RTB rents and monthly RPPI; walk-forward h-step backtest (MAE/MAPE); ForecastResult with 80/95 % prediction intervals; dashboard page "Price & Rent Forecasting" with model selector and PI shading; `docs/FORECASTING.md`; 41 new tests (200 total) |
| M. Phase 2, Day 5 - Vacancy Reuse Opportunity Analysis | Done | `src/indicators/vacancy_reuse.py`: addressable range (low/high, reason-share method), opportunity priority score (relative composite 0-1), vacancy trend 2022-2024; dashboard page "Vacancy Reuse Opportunities" with 4 tabs; `docs/VACANCY_REUSE.md`; 31 new tests (231 total) |
| N. Phase 2, Day 6 - Advanced Housing Map | Done | `src/indicators/map_layers.py`: 12 county-level switchable layers across 5 themes (supply, affordability, vacancy, demand, social need); compare_two_layers(); dashboard page "Advanced Housing Map" with layer selector, side-by-side mode, county profile panel, ranked table; `docs/MAP_LAYERS.md`; 21 new tests (252 total) |
| O. Phase 2, Day 7 - Automated Analytics Pipeline | Done | `src/pipeline/quality_checks.py`: 18 programmatic checks (completeness, range, freshness, reconciliation), CRITICAL/ERROR/WARNING/INFO, raise_if_critical() for CI; `src/pipeline/report_generator.py`: monthly HTML housing report (KPIs, county rankings, data freshness, quality summary); `scripts/run_pipeline.py`: CLI orchestrator with --strict, --no-report, --json-summary; 23 + 17 = 40 new tests (292 total) |
| P. Phase 2, Day 8 - Homelessness Trend Analysis | Done | `src/indicators/homelessness.py`: national/regional monthly series, demographic breakdown (age/gender), accommodation-type mix, annual summary, family analysis; dashboard page with 5 tabs; 34 tests (326 total) |
| Q. Phase 2, Day 9 - Rent-to-Income by LA + CI | Done | `src/indicators/rent_to_income.py`: 31 LA rent burden table, burden tier classification, county rollup; dashboard 4-tab page with ranking, county map, scatter, detail table; `.github/workflows/ci.yml` with pytest (3.11/3.12), ruff lint, pipeline smoke test; 25 tests (351 total) |
| R. Phase 2, Day 10 - Tenure & Housing Stock Composition | Done | `src/indicators/tenure_composition.py`: county/national tenure shares (Census 2022), stock 2016→2022 change (5.4% nationally), vacancy change, renting pressure ranking; 3-tab dashboard; 23 tests (374 total) |
| S. Phase 2, Day 11 - Social Housing Need Tracker | Done | `src/indicators/social_housing_need.py`: national trend 2016–2024 (−57.5% from peak), county ranking with per-1000-HH rate, change-from-peak analysis, single-county trend; 3-tab dashboard; 21 tests (395 total) |
| T. Phase 2, Day 12 - Income & Affordability Gap | Done | `src/indicators/income_affordability_gap.py`: national income trend 2000–2024, county rent-to-income ratio, RPPI vs income index (prices 20% above income by 2024), county affordability gap; 3-tab dashboard with income trend, dual-line RPPI vs income chart, rent burden county ranking; 20 tests (415 total) |
| U. Phase 2, Day 13 - Construction Activity Tracker | Done | `src/indicators/construction_activity.py`: monthly commencements 12m rolling (33,690 units to Oct 2026, +40%), quarterly completions by type, commencement-completion gap; 3-tab dashboard; 20 tests (435 total) |
| V. Phase 2, Day 14 - Planning Permission Pipeline | Done | `src/indicators/planning_pipeline.py`: national long-run 1975-2025 (peak 101,653 in 2004 vs 34,974 in 2025), 8-region breakdown, type mix (41% apartments), permissions-to-completions ratio; 3-tab dashboard; 18 tests (453 total) |
| W. Phase 2, Day 15 - Population vs Housing Supply | Done | `src/indicators/population_housing.py`: county population trend 2017-2026, supply vs demand (completions per 1,000 new residents), housing stress index (Mayo highest); 3-tab dashboard; 17 tests (470 total) |
| X. Phase 2, Day 16 - County Housing Scorecard | Done | `src/indicators/county_scorecard.py`: 5-dimension composite (supply, affordability, vacancy, social need, population pressure) normalised 0-10; Kilkenny best (7.11), Galway most stressed (3.73); 3-tab dashboard with radar chart and heatmap; 10 tests (480 total) |
| Y. Phase 2, Day 17 - Vacancy Deep-Dive | Done | `src/indicators/vacancy_analysis.py`: 70,149 total vacant nationally (3.17%), 37,143 long-term vacant, top reason Rental Property (20.6%), Leitrim highest rate (7.8%); 3-tab dashboard; 17 tests (497 total) |
| Z. Phase 2, Day 18 - Rent Dynamics | Done | `src/indicators/rent_dynamics.py`: bedroom-size comparison (1-4+), property type trend, city vs county premium (Galway City +13% over county), national rent growth 2016-2024 (+71.3%); 3-tab dashboard; 18 tests (515 total) |
| AA. Phase 2, Day 19 - Household Formation | Done | `src/indicators/household_formation.py`: avg HH size declined 1.19 persons since 1971 (now 2.74), 556,937 extra dwellings needed in 2022 purely from smaller households, HH growth outpaced population by 80pp; 3-tab dashboard; 18 tests (533 total) |
| AB. Phase 2, Day 20 - Data Sources | Done | `dashboard/views/data_sources.py`: interactive catalogue of all 20 CSO datasets (themes, granularity, periods, raw rows, use in project); filterable table |
| I. Documentation | Done | README, DATA_CATALOGUE, DATA_QUALITY, INDICATORS, SQL_RESULTS, screenshots |

## Decisions and findings worth knowing

* **Rents:** the CSO table `RIQ02` is too large for the API's single-download limit (HTTP 403), so county and city locations are requested through a PxStat subset query. Values are stored as served.
* **No national rent series is published** by the CSO/RTB table, so the national line is a documented estimate (county rents weighted by private-rented households, Census 2022).
* **Homelessness parsing bug caught and fixed:** early files contain values like `4,258`; they had been turned into missing values, understating January 2019 as 3,023 (true: 9,987). A month-on-month anomaly check and a regression test now guard this.
* **Boundaries:** OSi GeoJSON arrives in Irish Transverse Mercator; converted to WGS84 with a tested projection function (known-point test).
* **Planning data:** the regional split exists only from 2018; the national series is built from "All houses" + "Apartments" so it is continuous.
* **Commencements** contain exceptional spike months (e.g. 18,700 units in April 2024); the dashboard and insights warn against reading single years as trends.
* **Dashboard folder** is `dashboard/views/` rather than `pages/` because Streamlit auto-discovers `pages/` and bypasses `st.navigation`.
* **Port 5433** is used for the project database because 5432 was already in use on the development machine.
* **Not included (documented):** Central Bank mortgage data, the full social-housing waiting list and recent delivery, county euro property prices, Local Electoral Area analysis.

## Environment notes

* Developed on Windows 11, Python 3.11, Docker Desktop, PostgreSQL 16 (container), pandas 3.x, Streamlit 1.67.
* `gh` (GitHub CLI) is not installed on the development machine; Git itself is.

## Phase 2

See [FUTURE_ENHANCEMENTS.md](FUTURE_ENHANCEMENTS.md).
