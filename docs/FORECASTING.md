# Housing Price & Rent Forecasting (Phase 2 Day 4)

## Overview

This module (`src/indicators/forecasting.py`) implements and compares three time-series model families
on two series central to the Irish housing crisis:

| Series | Frequency | Source | Coverage |
|---|---|---|---|
| National average RTB rent | Quarterly | CSO RIQ02 | Q4 2007 to latest quarter |
| National Residential Property Price Index (RPPI, houses) | Monthly | CSO HPM09 | Jan 2005 to latest month |

The goal is exploratory: show whether simple statistical models can explain patterns in these series
and produce honest, uncertainty-aware short-term projections.  **These are not official forecasts.**

---

## Series construction

### National rent series

The CSO/RTB table (RIQ02) does not publish a national average.  The national series is derived as:

```
national_rent(t) = sum_c [ weight_c × rent_c(t) ] / sum_c [ weight_c ]
```

where `weight_c` = private-rented households in county `c` from Census 2022 (CSO F2004).
The 26 county rents used are for "All bedrooms / All property types" at the quarterly frequency.

**Key limitation:** the Census 2022 weights are held fixed for all quarters, so composition effects
(e.g. more renting in Dublin over time) are not captured.  The resulting series is an estimate, not
a published statistic.

### National RPPI

The CSO HPM09 publishes a monthly national RPPI for houses (base January 2015 = 100).  The series
is used as-is; no transformation or deflation is applied.

---

## Models

### 1. Naive

**Forecast:** last observed value carried forward for all h steps.

```
ŷ(t+k) = y(t)   for k = 1, …, h
```

**Assumptions:** no trend or seasonality.  Useful only as a minimum-performance baseline.

### 2. Seasonal naive

**Forecast:** the same value from one season ago.

```
ŷ(t+k) = y(t + k − m)
```

where `m = 4` (quarterly) or `m = 12` (monthly).  Assumes the seasonal pattern repeats exactly and
that there is no trend change.

### 3. Holt-Winters ETS (additive)

**Model family:** `ExponentialSmoothing` from `statsmodels`, with:
- additive trend (`trend="add"`)
- additive seasonality (`seasonal="add"`)
- seasonal period: 4 (quarterly) or 12 (monthly)
- parameters optimised by maximum likelihood at each backtest step

The model decomposes the series into level, trend and seasonal components and updates them
exponentially.  It captures gradual trend changes and repeating seasonal patterns better than the
naive baselines.

---

## Walk-forward backtesting

For each model and each time step `t` from `min_train` to `n − h`:

1. Fit the model on `y[0:t]` (growing window).
2. Forecast h steps ahead.
3. Record the error at step `t + h − 1` (the furthest-ahead forecast).

**Why h-step-ahead?**  Multi-step errors are what matters for practical use; one-step-ahead
backtesting overstates model accuracy because real users want forecasts months or years out.

**Metrics reported:**

| Metric | Formula | Unit |
|---|---|---|
| MAE | mean(|error|) | EUR/month (rents) or index points (PPI) |
| MAPE | mean(|error / actual|) × 100 | % |

**Minimum training window:** 24 observations before the first backtest fold.

---

## Prediction intervals

| Model | Method |
|---|---|
| Naive | Empirical error quantiles from backtest: ±percentile(80 %) and ±percentile(95 %) |
| Seasonal naive | Same empirical quantile approach |
| Holt-Winters ETS | Analytical: ±z × σ_resid × √h, where σ_resid is the in-sample residual std |

**Important:** ETS in-sample variance tends to under-estimate true uncertainty at multi-year
horizons.  The empirical quantiles for naive/seasonal-naive reflect actual out-of-sample errors
across the whole available history, which makes them more honest but still affected by the same
structural conditions throughout the series.

---

## Results summary (as of latest data)

### Quarterly rents (8-quarter / 2-year horizon)

| Model | MAE (EUR) | MAPE |
|---|---|---|
| Naive | ≈ 73.7 | ≈ 6.0 % |
| Seasonal naive | ≈ 73.7 | ≈ 6.0 % |
| Holt-Winters ETS | ≈ 16.2 | ≈ 1.4 % |

ETS achieves roughly 4× lower MAE on the rent series, reflecting the strong trend it captures.

### Monthly RPPI (12-month / 1-year horizon)

| Model | MAE (index pts) | MAPE |
|---|---|---|
| Naive | ≈ 5.9 | ≈ 4.8 % |
| Seasonal naive | ≈ 11.3 | ≈ 9.3 % |
| Holt-Winters ETS | ≈ 3.3 | ≈ 2.8 % |

ETS again outperforms naive baselines on PPI.

---

## Limitations

1. **Short series.** ≈ 73 quarters of rent data and ≈ 250 months of PPI.  ETS has ~11 parameters to
   estimate from a short, trending series; estimates can be unstable.

2. **No structural covariates.** Interest rates, Central Bank mortgage rules, planning permissions,
   population growth, and policy changes are not modelled.  Real-world forecasts for Irish housing
   require these.

3. **Backtest overfits history.** Walk-forward testing uses all available history.  Real-world
   performance for future periods may be worse, especially after structural breaks.

4. **Prediction intervals are likely too narrow** at multi-year horizons, particularly for ETS.

5. **National series only.** No county-level forecasts — CSO/RTB county data is sparser and noisier.

6. **Not an official forecast.** These models are purely illustrative.  Official projections come
   from the ESRI, the Central Bank of Ireland, and the Department of Housing.

---

## Files

| File | Description |
|---|---|
| `src/indicators/forecasting.py` | All models, backtesting, series builders, `ForecastResult` dataclass |
| `dashboard/views/forecasting.py` | Streamlit dashboard page |
| `tests/test_forecasting.py` | 41 unit and integration tests |
| `docs/FORECASTING.md` | This document |
