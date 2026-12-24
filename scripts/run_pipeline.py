#!/usr/bin/env python
"""Automated analytics pipeline orchestrator for HomeScope Ireland (Phase 2 Day 7).

Steps:
  1. Load tables (CSV or PostgreSQL, depending on DATABASE_BACKEND env var)
  2. Run data quality checks — exit with code 2 if any CRITICAL check fails
  3. Generate monthly HTML report to reports/YYYY-MM/housing_report.html
  4. Print a summary to stdout

Usage:
    python scripts/run_pipeline.py [--backend csv|postgres] [--output-dir reports] [--strict]

    --backend   Data backend (default: csv; set DATABASE_BACKEND env var to override)
    --output-dir  Directory for reports (default: reports/)
    --strict    Exit with code 1 if ANY check fails (not just CRITICAL)
    --no-report Skip report generation (quality checks only)
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path

# Add repo root to sys.path so imports work from any cwd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database.repository import load_tables
from src.pipeline.quality_checks import run_all_checks
from src.pipeline.report_generator import generate_report, report_summary


def parse_args():
    p = argparse.ArgumentParser(description="HomeScope Ireland analytics pipeline")
    p.add_argument("--backend", default=os.environ.get("DATABASE_BACKEND", "csv"),
                   choices=["csv", "postgres"], help="Data backend")
    p.add_argument("--output-dir", default="reports", help="Report output directory")
    p.add_argument("--strict", action="store_true",
                   help="Exit 1 if ANY check fails (default: only on CRITICAL)")
    p.add_argument("--no-report", action="store_true",
                   help="Skip HTML report generation (quality checks only)")
    p.add_argument("--json-summary", metavar="FILE",
                   help="Write JSON summary to FILE (optional)")
    return p.parse_args()


def main():
    args = parse_args()
    start = datetime.datetime.now()

    print(f"HomeScope Ireland — Analytics Pipeline")
    print(f"{'='*50}")
    print(f"Started:  {start.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Backend:  {args.backend}")
    print()

    # 1. Load tables
    print("Step 1: Loading tables…")
    try:
        tables, meta = load_tables(args.backend)
        print(f"  Loaded {len(tables)} tables")
    except Exception as exc:
        print(f"  ERROR: Failed to load tables: {exc}", file=sys.stderr)
        sys.exit(2)

    # 2. Quality checks
    print("\nStep 2: Running data quality checks…")
    qr = run_all_checks(tables)
    for r in qr.results:
        icon = "OK " if r.passed else "FAIL"
        print(f"  [{icon}] [{r.severity:8s}] {r.name}: {r.message}")
    print(f"\n  Summary: {qr.total_checks} checks / {qr.passed} passed / {qr.failed} failed")

    if qr.failed > 0:
        if args.strict:
            print(f"\nPipeline aborted: {qr.failed} check(s) failed (--strict mode)", file=sys.stderr)
            sys.exit(1)
        crit_fails = qr.failures("CRITICAL")
        if crit_fails:
            print(f"\nPipeline aborted: {len(crit_fails)} CRITICAL check(s) failed", file=sys.stderr)
            for r in crit_fails:
                print(f"  [{r.table}] {r.name}: {r.message}", file=sys.stderr)
            sys.exit(2)
        else:
            print(f"\n  Warning: {qr.failed} non-critical check(s) failed — continuing.")

    # 3. Generate report
    if not args.no_report:
        print("\nStep 3: Generating HTML report…")
        try:
            report_path = generate_report(tables, output_dir=args.output_dir, quality_report=qr)
            print(f"  Report saved to: {report_path}")
        except Exception as exc:
            print(f"  ERROR: Report generation failed: {exc}", file=sys.stderr)
            sys.exit(2)
    else:
        print("\nStep 3: Skipping report generation (--no-report)")

    # 4. Optional JSON summary
    if args.json_summary:
        print(f"\nStep 4: Writing JSON summary to {args.json_summary}…")
        try:
            summary = report_summary(tables)
            Path(args.json_summary).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
            print(f"  Written: {args.json_summary}")
        except Exception as exc:
            print(f"  Warning: JSON summary failed: {exc}", file=sys.stderr)

    elapsed = (datetime.datetime.now() - start).total_seconds()
    print(f"\nPipeline completed in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
