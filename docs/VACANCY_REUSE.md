# Vacancy Reuse Opportunity Analysis (Phase 2 Day 5)

## Overview

This module (`src/indicators/vacancy_reuse.py`) provides a deeper analytical lens on Ireland's vacant
housing stock, going beyond the basic counts already on the Vacancy page.  The goal is to help
identify *where* and *what type* of vacancy is most likely to be reusable, and where that potential
overlaps with the greatest housing demand pressure.

**All outputs are analytical screening tools.  They do not establish that any dwelling is habitable,
available, legally accessible, or economical to restore.**

---

## Data sources

| Table | Source | Coverage |
|---|---|---|
| `vacancy_estimates` | CSO VAC14 (ESB-based vacancy) | Q4 2022, Q4 2023, Q4 2024 by local authority |
| `long_term_vacancy` | CSO VAC23 (6+ consecutive vacant years) | Q4 2024 by local authority |
| `vacancy_reasons_census` | CSO F2014 (Census 2022 vacancy reasons) | April 2022, by local authority |
| `rents_rtb` | CSO RIQ02 (RTB average monthly rents) | Quarterly, as a demand-pressure proxy |

---

## Vacancy reason grouping

Census 2022 vacancy reasons are grouped into four analytical categories:

| Group | Reasons | Interpretation |
|---|---|---|
| **In market transition** | For Sale, Rental Property, New Build | May re-enter the market without targeted intervention |
| **Needs work / probate** | Renovation, Deceased | Could be brought back but typically requires capital or probate resolution |
| **Personal circumstances** | With Relatives, Nursing Home / Hospital, Emigrated | Owner-occupied or held by family; harder to reach through housing policy |
| **Other / farmhouse** | Farmhouse, Other reason / Not Stated | Lower reuse potential or unknown |

This grouping is an **analytical judgement** made by HomeScope.  It does not come from the CSO
and has not been validated against outcome data.

---

## Addressable range

The addressable range applies Census 2022 reason shares to the latest ESB vacancy count:

```
share_low_county  = sum(dwellings in "In market transition") / total_census_vacant_county
share_high_county = sum("In market transition" + "Needs work / probate") / total_census_vacant_county

low_estimate  = round(latest_esb_vacant_county × share_low_county)
high_estimate = round(latest_esb_vacant_county × share_high_county)
```

**Why a range, not a point estimate?**  "In market transition" homes are likely to return to the
market through normal market activity.  "Needs work / probate" homes may also return, but require
active intervention.  Presenting a range acknowledges that intervention outcomes are uncertain.

**Why apply Census 2022 shares to 2024 counts?**  It is the best available reason breakdown.
Census occurs every five years; the composition of vacancy may have changed since 2022.

**National result (Q4 2024 vacancy count, Census 2022 shares):**

| Metric | Value |
|---|---|
| Total ESB-estimated vacant | ≈ 70,000 |
| Low estimate (in market transition) | ≈ 24,000 |
| High estimate (+ needs work / probate) | ≈ 46,000 |
| Long-term vacant (6+ years) | ≈ 37,000 |

---

## Long-term vacancy

Long-term vacancy (dwellings vacant in each of six consecutive Q4 snapshots, CSO VAC23) is
reported separately because:
- It represents a *persistent* problem: these homes have not naturally cycled back
- It is a subset of total vacancy, not an addition to it
- It does not equal "available to buy or rent" — the dwelling may be in probate, need major
  renovation, or be intentionally held

Over half (≈53 %) of Q4 2024 ESB-estimated vacant dwellings have been persistently vacant for
six or more years.

---

## Opportunity priority score

The opportunity score is a **relative composite screening index (0–1)** combining three equally-
weighted components, each normalised across the 26 counties:

| Component | Measure | Rationale |
|---|---|---|
| Vacancy rate | % vacant of dwelling stock (ESB, Q4 latest) | More vacant = more raw material |
| Long-term share | Long-term vacant as % of all vacant | Persistent problem = higher priority |
| Demand pressure | Average monthly RTB rent (€/mo) | Higher rent = reused homes would address greatest need |

```
score = (z_vacancy + z_ltv_share + z_pressure) / 3

where z_x = (x - min_county) / (max_county - min_county)
```

**Limitations of the score:**
- Equal weights are a documented analytical choice; changing them changes the ranking.
- The score is relative: a county can rank high even if conditions are good in absolute terms.
- Dwelling condition, land ownership, planning constraints, and renovation feasibility are not modelled.
- It is not a funding-allocation or investment-priority tool.

---

## Vacancy trend (2022–2024)

ESB-based Q4 vacancy counts are available for 2022, 2023, and 2024.  The module computes
the year-over-year change in vacant dwelling count and vacancy rate by county.

Nationally, vacancy has been falling modestly over this period, driven primarily by Dublin
(-980 dwellings, -0.23 ppts vacancy rate) and other urban counties.  Rural and western counties
(Roscommon, Leitrim, Cavan) continue to show the highest vacancy rates.

---

## Limitations (summary)

1. **Census 2022 reason shares are fixed.** Applied to 2024 ESB counts — composition may have changed.
2. **ESB vacancy ≠ Census vacancy.** ESB uses electricity consumption patterns; Census counts on Census night.
3. **Not habitable.** No indicator of dwelling condition, ownership, or feasibility of restoration.
4. **Not granular.** County-level data only; local electoral area level would be more actionable.
5. **Long-term ≠ available.** Persistently vacant homes are not necessarily reachable through housing policy.
6. **Score weights are arbitrary.** The equal-weight composite is illustrative, not evidence-based.

---

## Files

| File | Description |
|---|---|
| `src/indicators/vacancy_reuse.py` | Indicator functions |
| `dashboard/views/vacancy_reuse.py` | Streamlit dashboard page |
| `tests/test_vacancy_reuse.py` | 31 unit and integration tests |
| `docs/VACANCY_REUSE.md` | This document |
