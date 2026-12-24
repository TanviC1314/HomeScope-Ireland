"""Tests for the Day 7 data quality checks pipeline module."""
from __future__ import annotations

import datetime
import pytest
import pandas as pd

from src.pipeline.quality_checks import (
    run_all_checks, QualityReport, CheckResult,
    ALL_CHECKS, SEVERITY_ORDER,
)


# --------------------------------------------------------------------------- integration: real data
class TestRunAllChecksIntegration:
    @pytest.fixture(scope="class")
    def report(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return run_all_checks(t)

    def test_returns_quality_report(self, report):
        assert isinstance(report, QualityReport)

    def test_has_18_checks(self, report):
        assert report.total_checks == 18

    def test_all_checks_pass_on_good_data(self, report):
        fails = report.failures()
        msgs = "; ".join(f"{r.name}: {r.message}" for r in fails)
        assert report.failed == 0, f"Unexpected failures: {msgs}"

    def test_run_at_is_datetime(self, report):
        assert isinstance(report.run_at, datetime.datetime)

    def test_passed_plus_failed_equals_total(self, report):
        assert report.passed + report.failed == report.total_checks

    def test_to_dataframe_shape(self, report):
        df = report.to_dataframe()
        assert df.shape == (18, 7)
        assert "check" in df.columns
        assert "passed" in df.columns

    def test_summary_contains_checks_passed(self, report):
        summary = report.summary()
        assert "18" in summary
        assert "passed" in summary.lower() or "0" in summary

    def test_raise_if_critical_does_not_raise(self, report):
        report.raise_if_critical()  # should not raise

    def test_all_results_have_severity(self, report):
        for r in report.results:
            assert r.severity in SEVERITY_ORDER, f"{r.name} has invalid severity {r.severity}"

    def test_critical_checks_all_pass(self, report):
        crit_fails = report.failures("CRITICAL")
        assert len(crit_fails) == 0, f"Critical failures: {[r.name for r in crit_fails]}"


# --------------------------------------------------------------------------- unit: QualityReport
class TestQualityReport:
    def _make_report(self, results):
        passed = sum(1 for r in results if r.passed)
        return QualityReport(
            run_at=datetime.datetime(2024, 6, 1, 12, 0),
            total_checks=len(results),
            passed=passed,
            failed=len(results) - passed,
            results=results,
        )

    def test_failures_filter_by_severity(self):
        results = [
            CheckResult("a", "t1", "CRITICAL", False, "fail", None, None),
            CheckResult("b", "t2", "ERROR", False, "fail", None, None),
            CheckResult("c", "t3", "WARNING", True, "ok", None, None),
        ]
        report = self._make_report(results)
        assert len(report.failures("CRITICAL")) == 1
        assert len(report.failures("ERROR")) == 1
        assert len(report.failures("WARNING")) == 0  # the WARNING passed

    def test_failures_no_filter_returns_all_fails(self):
        results = [
            CheckResult("a", "t1", "CRITICAL", False, "fail", None, None),
            CheckResult("b", "t2", "ERROR", True, "ok", None, None),
        ]
        report = self._make_report(results)
        assert len(report.failures()) == 1

    def test_raise_if_critical_raises_on_critical_failure(self):
        results = [CheckResult("x", "t", "CRITICAL", False, "oops", None, None)]
        report = self._make_report(results)
        with pytest.raises(RuntimeError, match="CRITICAL"):
            report.raise_if_critical()

    def test_raise_if_critical_does_not_raise_on_warning(self):
        results = [CheckResult("x", "t", "WARNING", False, "warn", None, None)]
        report = self._make_report(results)
        report.raise_if_critical()  # should not raise

    def test_to_dataframe_columns(self):
        results = [CheckResult("chk", "tbl", "INFO", True, "ok", "detail", 0)]
        report = self._make_report(results)
        df = report.to_dataframe()
        assert set(df.columns) == {"check", "table", "severity", "passed", "message", "details", "rows_affected"}

    def test_summary_includes_run_at(self):
        results = [CheckResult("x", "t", "INFO", True, "ok", None, None)]
        report = self._make_report(results)
        assert "2024-06-01" in report.summary()

    def test_summary_mentions_critical_failure(self):
        results = [CheckResult("bad_check", "tbl", "CRITICAL", False, "it broke", None, None)]
        report = self._make_report(results)
        summary = report.summary()
        assert "bad_check" in summary
        assert "CRITICAL" in summary


# --------------------------------------------------------------------------- unit: ALL_CHECKS registered
class TestAllChecksRegistered:
    def test_18_checks_registered(self):
        assert len(ALL_CHECKS) == 18

    def test_each_check_has_name(self):
        for fn in ALL_CHECKS:
            assert hasattr(fn, "_check_name")
            assert len(fn._check_name) > 0

    def test_each_check_has_table(self):
        for fn in ALL_CHECKS:
            assert hasattr(fn, "_check_table")

    def test_each_check_has_valid_severity(self):
        for fn in ALL_CHECKS:
            assert fn._check_severity in SEVERITY_ORDER

    def test_no_duplicate_check_names(self):
        names = [fn._check_name for fn in ALL_CHECKS]
        assert len(names) == len(set(names)), f"Duplicate check names: {set(n for n in names if names.count(n) > 1)}"


# --------------------------------------------------------------------------- unit: safe_run exception handling
class TestSafeRunExceptionHandling:
    def test_exception_in_check_becomes_failed_result(self):
        from src.pipeline import quality_checks as qc

        @qc._check("exploding_check", "nowhere", "ERROR")
        def explode(t):
            raise ValueError("intentional test error")

        result = qc._safe_run(explode, {})
        assert result.passed is False
        assert "intentional test error" in result.message
        assert result.details is not None
