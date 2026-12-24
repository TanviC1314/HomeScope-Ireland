"""Tests for the Day 7 report generator pipeline module."""
from __future__ import annotations

import datetime
from pathlib import Path
import pytest


# --------------------------------------------------------------------------- integration
class TestGenerateReport:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    @pytest.fixture(scope="class")
    def report_path(self, tables, tmp_path_factory):
        from src.pipeline.report_generator import generate_report
        out = tmp_path_factory.mktemp("reports")
        return generate_report(tables, output_dir=out,
                               reference_date=datetime.date(2024, 6, 1))

    def test_returns_path(self, report_path):
        assert isinstance(report_path, Path)

    def test_file_exists(self, report_path):
        assert report_path.exists()

    def test_filename_is_housing_report_html(self, report_path):
        assert report_path.name == "housing_report.html"

    def test_placed_in_year_month_subdir(self, report_path):
        assert report_path.parent.name == "2024-06"

    def test_html_has_title(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "HomeScope Ireland" in html

    def test_html_has_kpi_section(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "National Headline KPIs" in html

    def test_html_has_county_rankings(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "County Rankings" in html

    def test_html_has_data_freshness(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "Data Freshness" in html

    def test_html_has_quality_section(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "Data Quality Checks" in html

    def test_html_mentions_all_checks_pass(self, report_path):
        html = report_path.read_text(encoding="utf-8")
        assert "18" in html  # number of checks

    def test_html_is_valid_utf8(self, report_path):
        # Should not raise
        content = report_path.read_bytes().decode("utf-8")
        assert len(content) > 1000

    def test_idempotent_second_call(self, tables, tmp_path):
        from src.pipeline.report_generator import generate_report
        p1 = generate_report(tables, output_dir=tmp_path, reference_date=datetime.date(2024, 7, 1))
        p2 = generate_report(tables, output_dir=tmp_path, reference_date=datetime.date(2024, 7, 1))
        # Both should write to the same path
        assert p1 == p2
        assert p2.exists()


# --------------------------------------------------------------------------- report_summary
class TestReportSummary:
    @pytest.fixture(scope="class")
    def summary(self):
        from src.database.repository import load_tables
        from src.pipeline.report_generator import report_summary
        t, _ = load_tables("csv")
        return report_summary(t)

    def test_returns_dict(self, summary):
        assert isinstance(summary, dict)

    def test_has_expected_keys(self, summary):
        expected = {"generated_at", "kpis", "highest_rent_county", "highest_rent",
                    "quality_checks_total", "quality_checks_passed", "quality_checks_failed"}
        assert expected.issubset(summary.keys())

    def test_quality_all_passed(self, summary):
        assert summary["quality_checks_failed"] == 0
        assert summary["quality_checks_passed"] == summary["quality_checks_total"]

    def test_highest_rent_positive(self, summary):
        assert summary["highest_rent"] > 0

    def test_highest_rent_county_is_string(self, summary):
        assert isinstance(summary["highest_rent_county"], str)
        assert len(summary["highest_rent_county"]) > 0
