# Advanced Ireland Housing Map — Layer Catalogue

**Dashboard page:** Advanced Housing Map (`dashboard/views/housing_map.py`)  
**Core module:** `src/indicators/map_layers.py`  
**Day:** Phase 2 Day 6

---

## Overview

The Advanced Housing Map aggregates 12 county-level indicators across five themes into a
single interactive choropleth. Users can switch between layers, compare two layers
side-by-side, highlight specific counties, and view a full profile for any county.

---

## Themes and layers

| ID | Label | Theme | Unit | Direction | Source |
|----|-------|-------|------|-----------|--------|
| `completions_per_1000` | Completions per 1,000 residents | Supply | per 1,000 | high_good | CSO NDQ06, F1003 |
| `stock_growth` | Housing stock growth 2016-2022 | Supply | % | high_good | CSO F2020 |
| `rent_latest` | Average monthly rent (latest) | Affordability | EUR / month | high_bad | CSO RIQ02 |
| `rent_change_since_2019` | Rent change since Q4 2019 | Affordability | % | high_bad | CSO RIQ02 |
| `affordability_index` | Affordability pressure index | Affordability | score (0-100) | high_bad | CSO TRS38, RIQ02, RAA02, HPM09 |
| `vacancy_rate` | Estimated vacancy rate | Vacancy | % | neutral | CSO VAC14 |
| `long_term_vacancy_share` | Long-term vacant share | Vacancy | % of vacant | high_bad | CSO VAC23 |
| `population_growth` | Population growth 2016-2022 | Demand | % | neutral | CSO F1003 |
| `demand_gap_per_1000` | Demand-supply gap per 1,000 residents | Demand | per 1,000 | high_bad | CSO PEA08, NDQ06 |
| `social_need_per_1000` | Social housing need per 1,000 households | Social need | per 1,000 | high_bad | CSO SCA10 |
| `social_rented_share` | Social rented share of households | Social need | % | neutral | CSO F2004 |
| `vacancy_opportunity_score` | Vacancy reuse opportunity score | Opportunity | score (0-1) | neutral | CSO VAC14, VAC23, RIQ02 |

---

## Colour scales

| Scale name | Use |
|---|---|
| `sequential_green` | Indicators where higher is better (supply) |
| `sequential_red` | Indicators where higher signals more pressure |
| `sequential_blue` | Neutral indicators |
| `diverging` | Indicators with positive and negative values (demand gap) |

---

## County profile panel

Selecting a county in the sidebar shows a compact table of all 12 layer values for that
county, grouped by theme. This enables at-a-glance comparison against the map view.

---

## Side-by-side comparison

Toggling the comparison mode renders two choropleth maps at once using the same GeoJSON
boundaries. The two layers can be from different themes. Highlighting applies to both maps.

---

## Data assembly

Each layer is built by calling the relevant indicator function, then extracting the
county-level series and normalising it to the standard output format:

```
county | value | formatted_value | year_label
```

The main entry point is `all_layers(tables)` which returns all 12 layers at once.
`compare_two_layers(tables, layer_a, layer_b)` returns a merged DataFrame for direct county-by-county comparison.

---

## Limitations

- Layer periods are not synchronised; each reflects the latest available data for its source.
- NUTS3 price mapping means all counties in the same region share the same price-based values (Dublin, Mid-East, Midlands etc.).
- Demand-gap values come from a national model distributed to counties by household share; county-specific factors are not modelled.
- Population estimates are from Census 2016-2022; more recent inter-censal estimates are not yet available at county level from CSO.

---

## Related modules

- `src/indicators/calculations.py` — completions, vacancy, rent, census growth, social need, tenure
- `src/indicators/affordability_index.py` — composite affordability pressure index
- `src/indicators/demand_gap.py` — county-level demand-supply gap
- `src/indicators/vacancy_reuse.py` — opportunity score
