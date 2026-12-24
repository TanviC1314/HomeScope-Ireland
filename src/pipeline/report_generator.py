"""Monthly housing report generator for HomeScope Ireland (Phase 2 Day 7).

Generates a self-contained HTML report covering:
  - National housing KPIs (completions, vacancy, affordability)
  - County top-5 rankings across key indicators
  - Data freshness summary
  - Quality checks summary

Usage:
    from src.database.repository import load_tables
    from src.pipeline.report_generator import generate_report

    tables, _ = load_tables()
    path = generate_report(tables, output_dir="reports")
    print(f"Report saved to: {path}")
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Dict, Optional

import pandas as pd

from src.indicators import calculations as calc
from src.indicators import affordability_index as ai
from src.pipeline.quality_checks import run_all_checks, QualityReport

Tables = Dict[str, pd.DataFrame]

REPORT_TITLE = "HomeScope Ireland — Monthly Housing Intelligence Report"


# ---------------------------------------------------------------------------- section builders
def _kpi_section(t: Tables) -> str:
    kpis = calc.national_kpis(t)
    rows = "".join(
        f"<tr><td>{k}</td><td class='num'>{v}</td></tr>"
        for k, v in kpis.items()
    )
    return f"""
<section>
  <h2>National Headline KPIs</h2>
  <table>
    <tr><th>Indicator</th><th>Value</th></tr>
    {rows}
  </table>
</section>"""


def _top5_section(t: Tables) -> str:
    sections = []

    # Rent by county (latest quarter)
    rc = calc.rent_change(t).sort_values("rent_latest", ascending=False)
    top_rent = rc.head(5)[["county", "rent_latest", "rent_year_earlier"]].copy()
    top_rent_rows = "".join(
        f"<tr><td>{r['county']}</td>"
        f"<td class='num'>&euro;{r['rent_latest']:,.0f}</td>"
        f"<td class='num'>&euro;{r['rent_year_earlier']:,.0f}</td></tr>"
        for _, r in top_rent.iterrows()
    )
    sections.append(f"""
  <div class="ranking-block">
    <h3>Top 5 counties by average rent (latest quarter)</h3>
    <table>
      <tr><th>County</th><th>Latest</th><th>1 Year Earlier</th></tr>
      {top_rent_rows}
    </table>
  </div>""")

    # Completions per 1,000
    cp = calc.completions_per_1000(t).sort_values("completions_per_1000", ascending=False)
    top_comp = cp.head(5)
    top_comp_rows = "".join(
        f"<tr><td>{r['county']}</td><td class='num'>{r['completions_per_1000']:.1f}</td></tr>"
        for _, r in top_comp.iterrows()
    )
    sections.append(f"""
  <div class="ranking-block">
    <h3>Top 5 counties by completions per 1,000 residents (3-yr avg)</h3>
    <table>
      <tr><th>County</th><th>Completions / 1,000</th></tr>
      {top_comp_rows}
    </table>
  </div>""")

    # Affordability index
    af = ai.ranked_table(t).head(5)
    top_af_rows = "".join(
        f"<tr><td>{r['county']}</td><td class='num'>{r['index']:.0f}</td><td>{r['tier']}</td></tr>"
        for _, r in af.iterrows()
    )
    sections.append(f"""
  <div class="ranking-block">
    <h3>Top 5 most affordability-pressured counties</h3>
    <table>
      <tr><th>County</th><th>Score (0-100)</th><th>Tier</th></tr>
      {top_af_rows}
    </table>
  </div>""")

    return f"""
<section>
  <h2>County Rankings</h2>
  <div class="rankings-grid">
    {"".join(sections)}
  </div>
</section>"""


def _freshness_section(t: Tables) -> str:
    rows = []
    for name, df in sorted(t.items()):
        if df.empty:
            rows.append(f"<tr><td>{name}</td><td class='num'>{len(df)}</td><td>—</td></tr>")
            continue
        # Try to get latest year
        latest = "—"
        for col in ("year", "period"):
            if col in df.columns:
                try:
                    if col == "period":
                        latest = str(pd.to_datetime(df[col]).dt.year.max())
                    else:
                        latest = str(int(df[col].max()))
                    break
                except Exception:
                    pass
        rows.append(f"<tr><td>{name}</td><td class='num'>{len(df):,}</td><td>{latest}</td></tr>")
    table_rows = "".join(rows)
    return f"""
<section>
  <h2>Data Freshness</h2>
  <table>
    <tr><th>Table</th><th>Rows</th><th>Latest year</th></tr>
    {table_rows}
  </table>
</section>"""


def _quality_section(report: QualityReport) -> str:
    status_color = "green" if report.failed == 0 else "red"
    summary_line = (
        f"<span style='color:{status_color};font-weight:bold'>"
        f"{'All checks passed' if report.failed == 0 else f'{report.failed} check(s) failed'}"
        f"</span>"
    )
    fail_rows = "".join(
        f"<tr><td style='color:red'>[{r.severity}]</td><td>{r.table}</td><td>{r.name}</td><td>{r.message}</td></tr>"
        for r in report.failures()
    )
    fail_table = f"""
    <table>
      <tr><th>Severity</th><th>Table</th><th>Check</th><th>Message</th></tr>
      {fail_rows}
    </table>""" if report.failed > 0 else "<p>No failures.</p>"

    return f"""
<section>
  <h2>Data Quality Checks</h2>
  <p>{report.total_checks} checks run at {report.run_at.strftime('%Y-%m-%d %H:%M:%S')} — {summary_line}</p>
  {fail_table}
</section>"""


# ---------------------------------------------------------------------------- HTML template
_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 1200px; margin: 0 auto; padding: 2rem; color: #1a1a2e; background: #f8f9fa; }}
  h1 {{ color: #0a3d62; border-bottom: 3px solid #0a3d62; padding-bottom: .5rem; }}
  h2 {{ color: #1a6fa8; margin-top: 2rem; }}
  h3 {{ color: #2d6a9f; }}
  section {{ background: #fff; border-radius: 8px; padding: 1.5rem; margin: 1rem 0; box-shadow: 0 1px 4px rgba(0,0,0,.1); }}
  table {{ border-collapse: collapse; width: 100%; font-size: .9rem; }}
  th {{ background: #0a3d62; color: #fff; padding: .5rem .75rem; text-align: left; }}
  td {{ padding: .4rem .75rem; border-bottom: 1px solid #e0e0e0; }}
  tr:nth-child(even) {{ background: #f4f7fb; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .rankings-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 1.5rem; }}
  .ranking-block {{ }}
  .meta {{ color: #666; font-size: .85rem; margin-bottom: 1.5rem; }}
  footer {{ color: #aaa; font-size: .8rem; margin-top: 2rem; text-align: center; }}
</style>
</head>
<body>
<h1>{title}</h1>
<p class="meta">Generated: {generated_at} | Reference month: {reference_month} | HomeScope Ireland</p>
{kpi_section}
{top5_section}
{freshness_section}
{quality_section}
<footer>HomeScope Ireland &mdash; Housing Crisis Intelligence Platform &mdash; Data sources: CSO, RTB, ESB Networks</footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------- public API
def generate_report(
    tables: Tables,
    output_dir: str | Path = "reports",
    reference_date: Optional[datetime.date] = None,
    quality_report: Optional[QualityReport] = None,
) -> Path:
    """Generate a monthly HTML housing report and save it to output_dir/YYYY-MM/report.html.

    Returns the path to the saved report.
    """
    if reference_date is None:
        reference_date = datetime.date.today()

    output_dir = Path(output_dir)
    month_dir = output_dir / reference_date.strftime("%Y-%m")
    month_dir.mkdir(parents=True, exist_ok=True)
    report_path = month_dir / "housing_report.html"

    if quality_report is None:
        quality_report = run_all_checks(tables)

    html = _HTML_TEMPLATE.format(
        title=REPORT_TITLE,
        generated_at=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        reference_month=reference_date.strftime("%B %Y"),
        kpi_section=_kpi_section(tables),
        top5_section=_top5_section(tables),
        freshness_section=_freshness_section(tables),
        quality_section=_quality_section(quality_report),
    )

    report_path.write_text(html, encoding="utf-8")
    return report_path


def report_summary(tables: Tables) -> dict:
    """Return a lightweight dict summary of the report (suitable for JSON export / testing)."""
    kpis = calc.national_kpis(tables)
    qr = run_all_checks(tables)
    rc = calc.rent_change(tables)
    return {
        "generated_at": datetime.datetime.now().isoformat(),
        "kpis": kpis,
        "highest_rent_county": rc.loc[rc["rent_latest"].idxmax(), "county"],
        "highest_rent": float(rc["rent_latest"].max()),
        "quality_checks_total": qr.total_checks,
        "quality_checks_passed": qr.passed,
        "quality_checks_failed": qr.failed,
    }
