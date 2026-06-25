from __future__ import annotations

from pathlib import Path
from html import escape

import pandas as pd

try:
    import plotly.express as px
except ModuleNotFoundError:
    px = None

from src.broad_events import detect_broad_alert_events, summarize_broad_alert_events
from src.combined_alerts import combine_oblast_and_raion_alerts
from src.config import PROJECT_ROOT, REGION_DENOMINATORS_PATH
from src.denominators import (
    build_region_denominator_template,
    load_region_denominators,
    validate_region_denominators,
)
from src.education_exposure import (
    build_education_exposure_region_day,
    build_education_exposure_summary,
    load_education_denominators,
    validate_education_denominators,
)
from src.impact import build_impact_region_day, build_impact_summary
from src.load_alerts import load_official_alerts
from src.metrics import DEFAULT_TIME_WINDOWS, build_region_day_metrics


REGION_DAY_METRICS_PATH = PROJECT_ROOT / "data" / "processed" / "region_day_metrics.csv"
OBLAST_ANY_RAION_DAY_METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "oblast_any_raion_day_metrics.csv"
)
COMBINED_OBLAST_RAION_DAY_METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "combined_oblast_raion_day_metrics.csv"
)
IMPACT_REGION_DAY_PATH = PROJECT_ROOT / "data" / "processed" / "impact_region_day.csv"
EDUCATION_EXPOSURE_REGION_DAY_PATH = (
    PROJECT_ROOT / "data" / "processed" / "education_exposure_region_day.csv"
)
BROAD_ALERT_EVENTS_PATH = PROJECT_ROOT / "data" / "processed" / "broad_alert_events.csv"
TOP_REGIONS_PATH = PROJECT_ROOT / "outputs" / "tables" / "top_regions_by_alert_hours.csv"
TOP_OBLASTS_ANY_RAION_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "top_oblasts_by_any_raion_alert_hours.csv"
)
NATIONAL_DAILY_PATH = PROJECT_ROOT / "outputs" / "tables" / "national_daily_alert_hours.csv"
COMBINED_NATIONAL_DAILY_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "national_daily_combined_alert_hours.csv"
)
TIME_WINDOW_ASSUMPTIONS_PATH = PROJECT_ROOT / "outputs" / "tables" / "time_window_assumptions.csv"
REGION_DENOMINATOR_TEMPLATE_PATH = (
    PROJECT_ROOT / "data" / "external" / "region_denominators_template.csv"
)
DENOMINATOR_VALIDATION_PATH = PROJECT_ROOT / "outputs" / "tables" / "denominator_validation.csv"
IMPACT_SUMMARY_PATH = PROJECT_ROOT / "outputs" / "tables" / "impact_summary.csv"
EDUCATION_EXPOSURE_SUMMARY_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "education_exposure_summary.csv"
)
EDUCATION_DENOMINATOR_VALIDATION_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "education_denominator_validation.csv"
)
BROAD_ALERT_EVENTS_SUMMARY_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "broad_alert_events_summary.csv"
)
WORK_SCHOOL_NIGHT_SUMMARY_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "work_school_night_summary.csv"
)

NATIONAL_DAILY_FIGURE_PATH = (
    PROJECT_ROOT / "outputs" / "figures" / "national_daily_alert_hours.html"
)
TOP_REGIONS_FIGURE_PATH = (
    PROJECT_ROOT / "outputs" / "figures" / "top_regions_by_alert_hours.html"
)
OBLAST_MONTH_HEATMAP_PATH = (
    PROJECT_ROOT / "outputs" / "figures" / "oblast_month_alert_hours_heatmap.html"
)
BROAD_ALERT_EVENTS_FIGURE_PATH = (
    PROJECT_ROOT / "outputs" / "figures" / "broad_alert_events.html"
)


def build_region_day_outputs() -> dict[str, pd.DataFrame]:
    """Build the visible CSV outputs from official oblast-level alert rows."""
    load_result = load_official_alerts()
    alerts = load_result.alerts
    metrics = build_region_day_metrics(alerts)
    raion_load_result = load_official_alerts(geographic_level="raion")
    raion_alerts = raion_load_result.alerts
    oblast_any_raion_metrics = build_region_day_metrics(raion_alerts)
    combined_alerts = combine_oblast_and_raion_alerts(alerts, raion_alerts)
    combined_oblast_raion_metrics = build_region_day_metrics(combined_alerts)
    broad_events = detect_broad_alert_events(alerts)
    broad_events_summary = summarize_broad_alert_events(broad_events)

    top_regions = summarize_region_metrics(metrics)
    top_oblasts_any_raion = summarize_region_metrics(oblast_any_raion_metrics)

    national_daily = (
        metrics.groupby("date", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            alert_count=("alert_count", "sum"),
            day_alert_hours=("day_alert_hours", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
            work_alert_hours=("work_alert_hours", "sum"),
            school_alert_hours=("school_alert_hours", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )
    combined_national_daily = (
        combined_oblast_raion_metrics.groupby("date", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            alert_count=("alert_count", "sum"),
            day_alert_hours=("day_alert_hours", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
            work_alert_hours=("work_alert_hours", "sum"),
            school_alert_hours=("school_alert_hours", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )
    work_school_night_summary = build_work_school_night_summary(metrics)
    assumptions = build_time_window_assumptions_table()
    denominators = read_or_create_denominators(metrics)
    denominator_validation = validate_region_denominators(
        denominators, expected_oblasts=metrics["oblast"].unique()
    )
    impact_region_day = build_impact_region_day(metrics, denominators)
    impact_summary = build_impact_summary(impact_region_day)
    education_denominators = load_education_denominators()
    education_denominator_validation = validate_education_denominators(
        education_denominators, expected_oblasts=metrics["oblast"].unique()
    )
    education_exposure_region_day = build_education_exposure_region_day(
        metrics, education_denominators
    )
    education_exposure_summary = build_education_exposure_summary(
        education_exposure_region_day
    )

    write_csv(metrics, REGION_DAY_METRICS_PATH)
    write_csv(oblast_any_raion_metrics, OBLAST_ANY_RAION_DAY_METRICS_PATH)
    write_csv(combined_oblast_raion_metrics, COMBINED_OBLAST_RAION_DAY_METRICS_PATH)
    write_csv(impact_region_day, IMPACT_REGION_DAY_PATH)
    write_csv(education_exposure_region_day, EDUCATION_EXPOSURE_REGION_DAY_PATH)
    write_csv(broad_events, BROAD_ALERT_EVENTS_PATH)
    write_csv(top_regions, TOP_REGIONS_PATH)
    write_csv(top_oblasts_any_raion, TOP_OBLASTS_ANY_RAION_PATH)
    write_csv(national_daily, NATIONAL_DAILY_PATH)
    write_csv(combined_national_daily, COMBINED_NATIONAL_DAILY_PATH)
    write_csv(work_school_night_summary, WORK_SCHOOL_NIGHT_SUMMARY_PATH)
    write_csv(assumptions, TIME_WINDOW_ASSUMPTIONS_PATH)
    write_csv(denominator_validation, DENOMINATOR_VALIDATION_PATH)
    write_csv(impact_summary, IMPACT_SUMMARY_PATH)
    write_csv(education_denominator_validation, EDUCATION_DENOMINATOR_VALIDATION_PATH)
    write_csv(education_exposure_summary, EDUCATION_EXPOSURE_SUMMARY_PATH)
    write_csv(broad_events_summary, BROAD_ALERT_EVENTS_SUMMARY_PATH)
    write_figures(metrics, top_regions, national_daily, broad_events)

    return {
        "region_day_metrics": metrics,
        "oblast_any_raion_day_metrics": oblast_any_raion_metrics,
        "combined_oblast_raion_day_metrics": combined_oblast_raion_metrics,
        "impact_region_day": impact_region_day,
        "education_exposure_region_day": education_exposure_region_day,
        "broad_alert_events": broad_events,
        "top_regions_by_alert_hours": top_regions,
        "top_oblasts_by_any_raion_alert_hours": top_oblasts_any_raion,
        "national_daily_alert_hours": national_daily,
        "national_daily_combined_alert_hours": combined_national_daily,
        "work_school_night_summary": work_school_night_summary,
        "time_window_assumptions": assumptions,
        "denominator_validation": denominator_validation,
        "impact_summary": impact_summary,
        "education_denominator_validation": education_denominator_validation,
        "education_exposure_summary": education_exposure_summary,
        "broad_alert_events_summary": broad_events_summary,
        "validation": load_result.validation,
        "raion_validation": raion_load_result.validation,
    }


def write_csv(data: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)


def read_or_create_denominators(metrics: pd.DataFrame) -> pd.DataFrame:
    template = build_region_denominator_template(metrics["oblast"].unique())
    write_csv(template, REGION_DENOMINATOR_TEMPLATE_PATH)

    if REGION_DENOMINATORS_PATH.exists():
        return load_region_denominators(REGION_DENOMINATORS_PATH)

    return template


def build_time_window_assumptions_table() -> pd.DataFrame:
    assumptions = DEFAULT_TIME_WINDOWS
    return pd.DataFrame(
        [
            {
                "metric": "day_alert_hours",
                "definition": "Overlap between alert intervals and 06:00-22:00 local time.",
                "assumption": f"{assumptions.day_start}-{assumptions.day_end}, {assumptions.timezone}",
            },
            {
                "metric": "night_alert_hours",
                "definition": "Alert interval duration outside the day window.",
                "assumption": f"Outside {assumptions.day_start}-{assumptions.day_end}, {assumptions.timezone}",
            },
            {
                "metric": "work_alert_hours",
                "definition": "Overlap between alert intervals and weekday work window.",
                "assumption": f"Mon-Fri {assumptions.work_start}-{assumptions.work_end}, {assumptions.timezone}",
            },
            {
                "metric": "school_alert_hours",
                "definition": "Overlap between alert intervals and weekday school window.",
                "assumption": f"Mon-Fri {assumptions.school_start}-{assumptions.school_end}, {assumptions.timezone}",
            },
        ]
    )


def build_work_school_night_summary(metrics: pd.DataFrame) -> pd.DataFrame:
    """Summarize already-computed life-window alert burden by oblast."""
    summary = (
        metrics.groupby("oblast", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            work_alert_hours=("work_alert_hours", "sum"),
            school_alert_hours=("school_alert_hours", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
        )
        .sort_values("alert_hours", ascending=False)
        .reset_index(drop=True)
    )
    summary["work_share_of_alert_hours"] = (
        summary["work_alert_hours"] / summary["alert_hours"]
    )
    summary["school_share_of_alert_hours"] = (
        summary["school_alert_hours"] / summary["alert_hours"]
    )
    summary["night_share_of_alert_hours"] = (
        summary["night_alert_hours"] / summary["alert_hours"]
    )
    return summary


def summarize_region_metrics(metrics: pd.DataFrame) -> pd.DataFrame:
    """Summarize day-level metrics by oblast."""
    if metrics.empty:
        return pd.DataFrame(
            columns=[
                "oblast",
                "alert_hours",
                "alert_count",
                "day_alert_hours",
                "night_alert_hours",
                "work_alert_hours",
                "school_alert_hours",
            ]
        )

    return (
        metrics.groupby("oblast", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            alert_count=("alert_count", "sum"),
            day_alert_hours=("day_alert_hours", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
            work_alert_hours=("work_alert_hours", "sum"),
            school_alert_hours=("school_alert_hours", "sum"),
        )
        .sort_values("alert_hours", ascending=False)
        .reset_index(drop=True)
    )


def write_figures(
    metrics: pd.DataFrame,
    top_regions: pd.DataFrame,
    national_daily: pd.DataFrame,
    broad_events: pd.DataFrame,
) -> None:
    NATIONAL_DAILY_FIGURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if px is None:
        write_fallback_figures(metrics, top_regions, national_daily, broad_events)
        return

    daily = national_daily.copy()
    daily["date"] = pd.to_datetime(daily["date"])
    national_figure = px.line(
        daily,
        x="date",
        y=["alert_hours", "work_alert_hours", "school_alert_hours"],
        title="National Daily Alert-Hours",
        labels={"value": "Hours", "variable": "Metric", "date": "Date"},
    )
    national_figure.write_html(NATIONAL_DAILY_FIGURE_PATH)

    top = top_regions.head(15).sort_values("alert_hours", ascending=True)
    top_figure = px.bar(
        top,
        x="alert_hours",
        y="oblast",
        orientation="h",
        title="Top Oblasts by Total Alert-Hours",
        labels={"alert_hours": "Alert-hours", "oblast": "Oblast"},
    )
    top_figure.write_html(TOP_REGIONS_FIGURE_PATH)

    monthly = metrics.copy()
    monthly["month"] = pd.to_datetime(monthly["date"]).dt.to_period("M").astype(str)
    monthly = (
        monthly.groupby(["oblast", "month"], as_index=False)
        .agg(alert_hours=("alert_hours", "sum"))
        .sort_values(["oblast", "month"])
    )
    heatmap_data = monthly.pivot(index="oblast", columns="month", values="alert_hours").fillna(0)
    heatmap_figure = px.imshow(
        heatmap_data,
        aspect="auto",
        title="Oblast-Month Alert-Hours",
        labels={"x": "Month", "y": "Oblast", "color": "Alert-hours"},
    )
    heatmap_figure.write_html(OBLAST_MONTH_HEATMAP_PATH)

    broad = broad_events.copy()
    if not broad.empty:
        broad["started_at"] = pd.to_datetime(broad["started_at"])
        broad_figure = px.scatter(
            broad,
            x="started_at",
            y="duration_minutes",
            size="max_regions_under_alert",
            color="max_region_coverage",
            title="Broad Strategic-Alert Events",
            labels={
                "started_at": "Started at",
                "duration_minutes": "Duration, minutes",
                "max_regions_under_alert": "Peak regions",
                "max_region_coverage": "Peak region coverage",
            },
        )
    else:
        broad_figure = px.scatter(title="Broad Strategic-Alert Events")
    broad_figure.write_html(BROAD_ALERT_EVENTS_FIGURE_PATH)


def write_fallback_figures(
    metrics: pd.DataFrame,
    top_regions: pd.DataFrame,
    national_daily: pd.DataFrame,
    broad_events: pd.DataFrame,
) -> None:
    write_line_svg_html(
        NATIONAL_DAILY_FIGURE_PATH,
        "National Daily Alert-Hours",
        national_daily["date"].tolist(),
        national_daily["alert_hours"].tolist(),
    )
    write_bar_svg_html(
        TOP_REGIONS_FIGURE_PATH,
        "Top Oblasts by Total Alert-Hours",
        top_regions.head(15),
        label_column="oblast",
        value_column="alert_hours",
    )
    write_heatmap_html(OBLAST_MONTH_HEATMAP_PATH, metrics)
    write_broad_events_html(BROAD_ALERT_EVENTS_FIGURE_PATH, broad_events)


def write_line_svg_html(
    path: Path,
    title: str,
    labels: list[str],
    values: list[float],
) -> None:
    width = 1200
    height = 420
    margin_left = 70
    margin_right = 20
    margin_top = 40
    margin_bottom = 60
    plot_width = width - margin_left - margin_right
    plot_height = height - margin_top - margin_bottom
    max_value = max(values) if values else 1

    points = []
    for index, value in enumerate(values):
        x = margin_left + (index / max(len(values) - 1, 1)) * plot_width
        y = margin_top + plot_height - (value / max_value) * plot_height
        points.append(f"{x:.2f},{y:.2f}")

    peak_rows = (
        pd.DataFrame({"date": labels, "alert_hours": values})
        .sort_values("alert_hours", ascending=False)
        .head(10)
    )
    body = f"""
    <svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{escape(title)}">
      <rect x="0" y="0" width="{width}" height="{height}" fill="white"/>
      <text x="{margin_left}" y="26" font-family="Arial" font-size="20" font-weight="700">{escape(title)}</text>
      <line x1="{margin_left}" y1="{margin_top + plot_height}" x2="{width - margin_right}" y2="{margin_top + plot_height}" stroke="#555"/>
      <line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_height}" stroke="#555"/>
      <polyline points="{' '.join(points)}" fill="none" stroke="#2563eb" stroke-width="2"/>
      <text x="{margin_left}" y="{height - 25}" font-family="Arial" font-size="12">{escape(labels[0])}</text>
      <text x="{width - 130}" y="{height - 25}" font-family="Arial" font-size="12">{escape(labels[-1])}</text>
      <text x="10" y="{margin_top + 12}" font-family="Arial" font-size="12">{max_value:.1f} h</text>
    </svg>
    {html_table(peak_rows, 'Top daily peaks')}
    """
    write_html(path, title, body)


def write_bar_svg_html(
    path: Path,
    title: str,
    data: pd.DataFrame,
    *,
    label_column: str,
    value_column: str,
) -> None:
    width = 1100
    row_height = 28
    margin_left = 260
    margin_right = 80
    margin_top = 42
    height = margin_top + row_height * len(data) + 30
    max_value = float(data[value_column].max()) if not data.empty else 1.0

    bars = []
    for index, row in enumerate(data.sort_values(value_column, ascending=True).itertuples()):
        label = getattr(row, label_column)
        value = float(getattr(row, value_column))
        y = margin_top + index * row_height
        bar_width = (value / max_value) * (width - margin_left - margin_right)
        bars.append(
            f"""
            <text x="10" y="{y + 18}" font-family="Arial" font-size="13">{escape(label)}</text>
            <rect x="{margin_left}" y="{y}" width="{bar_width:.2f}" height="20" fill="#0f766e"/>
            <text x="{margin_left + bar_width + 8:.2f}" y="{y + 16}" font-family="Arial" font-size="12">{value:.1f}</text>
            """
        )

    body = f"""
    <svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{escape(title)}">
      <rect x="0" y="0" width="{width}" height="{height}" fill="white"/>
      <text x="10" y="26" font-family="Arial" font-size="20" font-weight="700">{escape(title)}</text>
      {''.join(bars)}
    </svg>
    """
    write_html(path, title, body)


def write_heatmap_html(path: Path, metrics: pd.DataFrame) -> None:
    monthly = metrics.copy()
    monthly["month"] = pd.to_datetime(monthly["date"]).dt.to_period("M").astype(str)
    monthly = (
        monthly.groupby(["oblast", "month"], as_index=False)
        .agg(alert_hours=("alert_hours", "sum"))
        .sort_values(["oblast", "month"])
    )
    heatmap_data = monthly.pivot(index="oblast", columns="month", values="alert_hours").fillna(0)
    max_value = float(heatmap_data.max().max()) if not heatmap_data.empty else 1.0

    header_cells = "".join(f"<th>{escape(str(column))}</th>" for column in heatmap_data.columns)
    rows = []
    for oblast, row in heatmap_data.iterrows():
        cells = []
        for value in row:
            intensity = int(255 - (float(value) / max_value) * 180)
            cells.append(
                f'<td style="background: rgb({intensity}, 235, 245)" title="{float(value):.1f} alert-hours"></td>'
            )
        rows.append(f"<tr><th>{escape(str(oblast))}</th>{''.join(cells)}</tr>")

    body = f"""
    <h1>Oblast-Month Alert-Hours</h1>
    <table class="heatmap">
      <thead><tr><th>Oblast</th>{header_cells}</tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    """
    write_html(path, "Oblast-Month Alert-Hours", body)


def write_broad_events_html(path: Path, broad_events: pd.DataFrame) -> None:
    if broad_events.empty:
        body = """
        <h1>Broad Strategic-Alert Events</h1>
        <p>No events matched the configured threshold and minimum duration.</p>
        """
        write_html(path, "Broad Strategic-Alert Events", body)
        return

    table = broad_events.sort_values("duration_minutes", ascending=False).head(25)
    body = f"""
    <h1>Broad Strategic-Alert Events</h1>
    <p>Coverage basis: region_count. Default threshold: at least 85% of observed regions for at least 5 minutes.</p>
    {table.to_html(index=False, escape=True)}
    """
    write_html(path, "Broad Strategic-Alert Events", body)


def html_table(data: pd.DataFrame, title: str) -> str:
    return f"<h2>{escape(title)}</h2>{data.to_html(index=False, escape=True)}"


def write_html(path: Path, title: str, body: str) -> None:
    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{escape(title)}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #111827; }}
    table {{ border-collapse: collapse; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 4px 6px; white-space: nowrap; }}
    th {{ background: #f3f4f6; position: sticky; top: 0; }}
    .heatmap td {{ width: 18px; height: 18px; padding: 0; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""
    path.write_text(document)


def main() -> None:
    outputs = build_region_day_outputs()
    metrics = outputs["region_day_metrics"]
    top_regions = outputs["top_regions_by_alert_hours"]

    print(f"Wrote {REGION_DAY_METRICS_PATH}")
    print(f"Wrote {OBLAST_ANY_RAION_DAY_METRICS_PATH}")
    print(f"Wrote {IMPACT_REGION_DAY_PATH}")
    print(f"Wrote {EDUCATION_EXPOSURE_REGION_DAY_PATH}")
    print(f"Wrote {BROAD_ALERT_EVENTS_PATH}")
    print(f"Wrote {TOP_REGIONS_PATH}")
    print(f"Wrote {TOP_OBLASTS_ANY_RAION_PATH}")
    print(f"Wrote {NATIONAL_DAILY_PATH}")
    print(f"Wrote {WORK_SCHOOL_NIGHT_SUMMARY_PATH}")
    print(f"Wrote {TIME_WINDOW_ASSUMPTIONS_PATH}")
    print(f"Wrote {REGION_DENOMINATOR_TEMPLATE_PATH}")
    print(f"Wrote {DENOMINATOR_VALIDATION_PATH}")
    print(f"Wrote {IMPACT_SUMMARY_PATH}")
    print(f"Wrote {EDUCATION_DENOMINATOR_VALIDATION_PATH}")
    print(f"Wrote {EDUCATION_EXPOSURE_SUMMARY_PATH}")
    print(f"Wrote {BROAD_ALERT_EVENTS_SUMMARY_PATH}")
    print(f"Wrote {NATIONAL_DAILY_FIGURE_PATH}")
    print(f"Wrote {TOP_REGIONS_FIGURE_PATH}")
    print(f"Wrote {OBLAST_MONTH_HEATMAP_PATH}")
    print(f"Wrote {BROAD_ALERT_EVENTS_FIGURE_PATH}")
    print(f"Region-day rows: {len(metrics)}")
    print(f"Date range: {metrics['date'].min()} to {metrics['date'].max()}")
    print("Impact summary:")
    print(outputs["impact_summary"].to_string(index=False))
    print("Broad alert events summary:")
    print(outputs["broad_alert_events_summary"].to_string(index=False))
    print("Top 10 oblasts by alert_hours:")
    print(
        top_regions[
            [
                "oblast",
                "alert_hours",
                "day_alert_hours",
                "night_alert_hours",
                "work_alert_hours",
                "school_alert_hours",
            ]
        ]
        .head(10)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
