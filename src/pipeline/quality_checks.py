"""Automated data quality checks for HomeScope Ireland pipeline (Phase 2 Day 7).

Runs a suite of programmatic checks against the loaded table set and returns a
machine-readable QualityReport.  Each check is independent so failures are
isolated and do not block other checks.

Usage:
    from src.database.repository import load_tables
    from src.pipeline.quality_checks import run_all_checks

    tables, _ = load_tables()
    report = run_all_checks(tables)
    print(report.summary())            # human text
    df = report.to_dataframe()         # machine-readable results
    report.raise_if_critical()         # raise in CI if any CRITICAL check failed
"""
from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional

import pandas as pd
import numpy as np

Tables = Dict[str, pd.DataFrame]

SEVERITY_ORDER = {"CRITICAL": 0, "ERROR": 1, "WARNING": 2, "INFO": 3}


@dataclass
class CheckResult:
    name: str
    table: str
    severity: str         # CRITICAL | ERROR | WARNING | INFO
    passed: bool
    message: str
    details: Optional[str] = None
    rows_affected: Optional[int] = None


@dataclass
class QualityReport:
    run_at: datetime
    total_checks: int
    passed: int
    failed: int
    results: List[CheckResult] = field(default_factory=list)

    def failures(self, severity: str | None = None) -> List[CheckResult]:
        fails = [r for r in self.results if not r.passed]
        if severity:
            fails = [r for r in fails if r.severity == severity]
        return fails

    def summary(self) -> str:
        lines = [
            f"HomeScope Ireland — Data Quality Report",
            f"Run at:   {self.run_at.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Checks:   {self.total_checks} total / {self.passed} passed / {self.failed} failed",
        ]
        for severity in ("CRITICAL", "ERROR", "WARNING"):
            fails = self.failures(severity)
            if fails:
                lines.append(f"\n── {severity} failures ──────────")
                for r in fails:
                    lines.append(f"  ✗  [{r.table}] {r.name}: {r.message}")
                    if r.details:
                        lines.append(f"       {r.details}")
        if self.failed == 0:
            lines.append("\n✓  All checks passed.")
        return "\n".join(lines)

    def to_dataframe(self) -> pd.DataFrame:
        rows = [
            {
                "check": r.name,
                "table": r.table,
                "severity": r.severity,
                "passed": r.passed,
                "message": r.message,
                "details": r.details or "",
                "rows_affected": r.rows_affected,
            }
            for r in self.results
        ]
        return pd.DataFrame(rows)

    def raise_if_critical(self) -> None:
        crits = self.failures("CRITICAL")
        if crits:
            msgs = "; ".join(f"[{r.table}] {r.name}: {r.message}" for r in crits)
            raise RuntimeError(f"Data quality CRITICAL failures: {msgs}")


# ---------------------------------------------------------------------------- check decorator
def _check(name: str, table: str, severity: str = "ERROR"):
    def decorator(fn: Callable[[Tables], tuple[bool, str, str | None, int | None]]):
        fn._check_name = name
        fn._check_table = table
        fn._check_severity = severity
        return fn
    return decorator


# ---------------------------------------------------------------------------- individual checks
def _safe_run(fn, tables: Tables) -> CheckResult:
    try:
        passed, message, details, rows_affected = fn(tables)
    except Exception as exc:
        passed = False
        message = f"Check raised exception: {type(exc).__name__}: {exc}"
        details = traceback.format_exc(limit=3)
        rows_affected = None
    return CheckResult(
        name=fn._check_name,
        table=fn._check_table,
        severity=fn._check_severity,
        passed=passed,
        message=message,
        details=details,
        rows_affected=rows_affected,
    )


# ---- completeness checks ----

@_check("completions_quarterly_not_empty", "completions_quarterly", "CRITICAL")
def _chk_completions_not_empty(t):
    n = len(t.get("completions_quarterly", pd.DataFrame()))
    ok = n > 0
    return ok, f"{n} rows" if ok else "Table is empty", None, n if not ok else None


@_check("completions_no_null_county", "completions_quarterly", "ERROR")
def _chk_completions_no_null_county(t):
    df = t["completions_quarterly"]
    nulls = df["county"].isna().sum()
    ok = nulls == 0
    return ok, f"{nulls} null county values" if not ok else "No nulls in county", None, nulls if not ok else None


@_check("completions_no_null_completions", "completions_quarterly", "ERROR")
def _chk_completions_no_null_completions(t):
    df = t["completions_quarterly"]
    nulls = df["completions"].isna().sum()
    ok = nulls == 0
    return ok, f"{nulls} null completion values" if not ok else "No nulls in completions", None, nulls if not ok else None


@_check("rent_not_empty", "rents_rtb", "CRITICAL")
def _chk_rent_not_empty(t):
    df = t.get("rents_rtb", pd.DataFrame())
    n = len(df)
    ok = n > 0
    return ok, f"{n} rows" if ok else "Table is empty", None, 0 if not ok else None


@_check("population_26_counties", "population_census", "CRITICAL")
def _chk_population_26_counties(t):
    df = t.get("population_census", pd.DataFrame())
    latest = int(df["census_year"].max()) if len(df) > 0 else 0
    n = len(df[df["census_year"] == latest])
    ok = n >= 26
    return ok, f"{n} counties for census year {latest}" if ok else f"Only {n} counties for {latest} (expected 26)", None, None


@_check("dim_county_26_rows", "dim_county", "CRITICAL")
def _chk_dim_county_26(t):
    df = t.get("dim_county", pd.DataFrame())
    n = len(df)
    ok = n == 26
    return ok, f"{n} county rows" if ok else f"{n} rows (expected 26)", None, None


# ---- range checks ----

@_check("completions_non_negative", "completions_quarterly", "ERROR")
def _chk_completions_non_negative(t):
    df = t["completions_quarterly"]
    neg = (df["completions"] < 0).sum()
    ok = neg == 0
    return ok, f"{neg} negative completion values" if not ok else "All completions ≥ 0", None, neg if not ok else None


@_check("rent_positive", "rents_rtb", "ERROR")
def _chk_rent_positive(t):
    df = t["rents_rtb"]
    bad = (df["avg_monthly_rent"] <= 0).sum()
    ok = bad == 0
    return ok, f"{bad} non-positive rent values" if not ok else "All rents > 0", None, bad if not ok else None


@_check("rent_plausible_range", "rents_rtb", "WARNING")
def _chk_rent_plausible(t):
    df = t["rents_rtb"]
    low = df["avg_monthly_rent"].min()
    high = df["avg_monthly_rent"].max()
    ok = low >= 200 and high <= 10000
    return ok, f"Range {low:.0f}-{high:.0f} outside plausible 200-10000" if not ok else f"Rent range {low:.0f}-{high:.0f} plausible", None, None


@_check("vacancy_rate_0_to_100", "esb_vacancies_county", "ERROR")
def _chk_vacancy_range(t):
    df = t.get("esb_vacancies_county", pd.DataFrame())
    if df.empty:
        return True, "Table empty — skipped", None, None
    # Compute rates per county
    latest = df[df["year"] == df["year"].max()]
    if "vacancy_rate_pct" in latest.columns:
        vals = latest["vacancy_rate_pct"]
    else:
        vals = pd.Series([])
    if len(vals) == 0:
        return True, "No vacancy_rate_pct column — skipped", None, None
    bad = ((vals < 0) | (vals > 100)).sum()
    ok = bad == 0
    return ok, f"{bad} vacancy rates outside 0-100%" if not ok else "All vacancy rates in 0-100%", None, bad if not ok else None


@_check("population_non_negative", "population_census", "ERROR")
def _chk_population_non_negative(t):
    df = t["population_census"]
    bad = (df["population"] <= 0).sum()
    ok = bad == 0
    return ok, f"{bad} non-positive population values" if not ok else "All populations > 0", None, bad if not ok else None


# ---- freshness checks ----

@_check("completions_covers_2023", "completions_quarterly", "WARNING")
def _chk_completions_freshness(t):
    df = t["completions_quarterly"]
    max_year = int(df["year"].max())
    ok = max_year >= 2023
    return ok, f"Latest year {max_year} (expected ≥ 2023)" if not ok else f"Latest year {max_year}", None, None


@_check("rent_covers_2024", "rents_rtb", "WARNING")
def _chk_rent_freshness(t):
    df = t["rents_rtb"]
    max_year = int(df["year"].max())
    ok = max_year >= 2024
    return ok, f"Latest year {max_year} (expected >= 2024)" if not ok else f"Latest year {max_year}", None, None


@_check("ppi_covers_2024", "property_price_index", "WARNING")
def _chk_ppi_freshness(t):
    df = t.get("property_price_index", pd.DataFrame())
    if df.empty:
        return False, "Table empty", None, None
    max_year = int(pd.to_datetime(df["period"]).dt.year.max())
    ok = max_year >= 2024
    return ok, f"Latest year {max_year} (expected >= 2024)" if not ok else f"Latest year {max_year}", None, None


# ---- reconciliation checks ----

@_check("completions_county_count", "completions_quarterly", "WARNING")
def _chk_completions_county_count(t):
    df = t["completions_quarterly"]
    n_counties = df["county"].nunique()
    ok = n_counties >= 24
    return ok, f"Only {n_counties} distinct counties (expected ≥ 24)" if not ok else f"{n_counties} distinct counties", None, None


@_check("rent_county_count", "rents_rtb", "WARNING")
def _chk_rent_county_count(t):
    df = t["rents_rtb"]
    latest = df[df["year"] == df["year"].max()]
    n = latest["county"].nunique()
    ok = n >= 24
    return ok, f"Only {n} counties in latest year (expected ≥ 24)" if not ok else f"{n} counties in latest year", None, None


@_check("dim_county_no_duplicates", "dim_county", "ERROR")
def _chk_dim_county_no_dups(t):
    df = t.get("dim_county", pd.DataFrame())
    dups = df["county"].duplicated().sum()
    ok = dups == 0
    return ok, f"{dups} duplicate county names" if not ok else "No duplicate counties", None, dups if not ok else None


@_check("planning_vs_completions_ratio", "completions_quarterly", "INFO")
def _chk_planning_completions_ratio(t):
    comp = t["completions_quarterly"]
    plan = t.get("planning_permissions", pd.DataFrame())
    if plan.empty:
        return True, "planning_permissions not available — skipped", None, None
    comp_latest = comp[comp["year"] == comp["year"].max()]["completions"].sum()
    plan_latest = plan[plan["year"] == plan["year"].max()]["permissions"].sum() if "permissions" in plan.columns else 0
    if plan_latest == 0:
        return True, "No planning data for latest year — skipped", None, None
    ratio = comp_latest / plan_latest
    ok = 0.1 <= ratio <= 10.0
    return ok, f"Completions/permissions ratio {ratio:.2f} outside 0.1-10x" if not ok else f"Completions/permissions ratio {ratio:.2f}", None, None


ALL_CHECKS = [
    _chk_completions_not_empty, _chk_completions_no_null_county, _chk_completions_no_null_completions,
    _chk_rent_not_empty, _chk_population_26_counties, _chk_dim_county_26,
    _chk_completions_non_negative, _chk_rent_positive, _chk_rent_plausible,
    _chk_vacancy_range, _chk_population_non_negative,
    _chk_completions_freshness, _chk_rent_freshness, _chk_ppi_freshness,
    _chk_completions_county_count, _chk_rent_county_count,
    _chk_dim_county_no_dups, _chk_planning_completions_ratio,
]


def run_all_checks(tables: Tables) -> QualityReport:
    """Run all registered quality checks and return a QualityReport."""
    results = [_safe_run(fn, tables) for fn in ALL_CHECKS]
    passed = sum(1 for r in results if r.passed)
    return QualityReport(
        run_at=datetime.now(),
        total_checks=len(results),
        passed=passed,
        failed=len(results) - passed,
        results=results,
    )
