from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.broad_events import detect_broad_alert_events
from src.config import OFFICIAL_ALERTS_PATH, PROJECT_ROOT
from src.intervals import merge_alert_intervals
from src.load_alerts import load_official_alerts


OUTPUT_TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"
BROAD_ALERT_EVENTS_PATH = PROJECT_ROOT / "data" / "processed" / "broad_alert_events.csv"

DATA_QUALITY_SUMMARY_PATH = OUTPUT_TABLES_DIR / "data_quality_summary.csv"
OBLAST_COVERAGE_SUMMARY_PATH = OUTPUT_TABLES_DIR / "oblast_coverage_summary.csv"
LONGEST_ALERT_INTERVALS_PATH = OUTPUT_TABLES_DIR / "longest_alert_intervals.csv"
BROAD_EVENTS_VALIDATION_PATH = OUTPUT_TABLES_DIR / "broad_events_validation.csv"
DATA_VALIDATION_REPORT_PATH = OUTPUT_TABLES_DIR / "data_validation_report.md"


def build_audit_outputs() -> dict[str, pd.DataFrame | str]:
    load_result = load_official_alerts(drop_invalid=False)
    raw_alerts = load_result.alerts
    valid_alerts = valid_interval_rows(raw_alerts)
    merged_alerts = merge_alert_intervals(valid_alerts)

    data_quality_summary = build_data_quality_summary(
        raw_alerts, source_file=OFFICIAL_ALERTS_PATH.name
    )
    oblast_coverage_summary = build_oblast_coverage_summary(raw_alerts, merged_alerts)
    longest_alert_intervals = build_longest_alert_intervals(raw_alerts)
    broad_events_validation = build_broad_events_validation(valid_alerts, merged_alerts)
    report = build_data_validation_report(
        data_quality_summary=data_quality_summary,
        oblast_coverage_summary=oblast_coverage_summary,
        longest_alert_intervals=longest_alert_intervals,
        broad_events_validation=broad_events_validation,
    )

    write_csv(data_quality_summary, DATA_QUALITY_SUMMARY_PATH)
    write_csv(oblast_coverage_summary, OBLAST_COVERAGE_SUMMARY_PATH)
    write_csv(longest_alert_intervals, LONGEST_ALERT_INTERVALS_PATH)
    write_csv(broad_events_validation, BROAD_EVENTS_VALIDATION_PATH)
    write_markdown(report, DATA_VALIDATION_REPORT_PATH)

    return {
        "data_quality_summary": data_quality_summary,
        "oblast_coverage_summary": oblast_coverage_summary,
        "longest_alert_intervals": longest_alert_intervals,
        "broad_events_validation": broad_events_validation,
        "data_validation_report": report,
    }


def build_data_quality_summary(alerts: pd.DataFrame, *, source_file: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_file_name": source_file,
                "row_count": len(alerts),
                "min_started_at": format_timestamp(alerts["started_at"].min()),
                "max_started_at": format_timestamp(alerts["started_at"].max()),
                "unique_oblast_count": int(alerts["oblast"].nunique(dropna=True)),
                "missing_started_at_count": int(alerts["started_at"].isna().sum()),
                "missing_finished_at_count": int(alerts["finished_at"].isna().sum()),
                "invalid_interval_count": int(invalid_interval_mask(alerts).sum()),
                "duplicate_interval_count": int(duplicate_interval_mask(alerts).sum()),
            }
        ]
    )


def build_oblast_coverage_summary(
    raw_alerts: pd.DataFrame,
    merged_alerts: pd.DataFrame,
) -> pd.DataFrame:
    raw = raw_alerts.copy()
    raw["valid_duration_seconds"] = valid_duration_seconds(raw)

    raw_summary = (
        raw.groupby("oblast", dropna=False, as_index=False)
        .agg(
            row_count=("oblast", "size"),
            first_alert_time=("started_at", "min"),
            last_alert_time=("started_at", "max"),
            raw_alert_hours=("valid_duration_seconds", lambda seconds: seconds.sum() / 3600),
            missing_finished_at_count=("finished_at", lambda values: values.isna().sum()),
        )
        .reset_index(drop=True)
    )

    invalid_counts = (
        raw.assign(invalid_interval=invalid_interval_mask(raw))
        .groupby("oblast", dropna=False, as_index=False)
        .agg(invalid_interval_count=("invalid_interval", "sum"))
    )
    merged_summary = (
        merged_alerts.groupby("oblast", as_index=False)
        .agg(
            merged_alert_hours=(
                "duration_seconds",
                lambda seconds: seconds.sum() / 3600,
            )
        )
        .reset_index(drop=True)
    )

    summary = raw_summary.merge(invalid_counts, on="oblast", how="left").merge(
        merged_summary, on="oblast", how="left"
    )
    summary["merged_alert_hours"] = summary["merged_alert_hours"].fillna(0.0)
    summary["overcount_ratio"] = summary["raw_alert_hours"] / summary[
        "merged_alert_hours"
    ].replace(0, pd.NA)

    for column in ("first_alert_time", "last_alert_time"):
        summary[column] = summary[column].map(format_timestamp)

    return summary[
        [
            "oblast",
            "row_count",
            "first_alert_time",
            "last_alert_time",
            "raw_alert_hours",
            "merged_alert_hours",
            "overcount_ratio",
            "missing_finished_at_count",
            "invalid_interval_count",
        ]
    ].sort_values("oblast", na_position="last")


def build_longest_alert_intervals(alerts: pd.DataFrame, limit: int = 50) -> pd.DataFrame:
    valid_alerts = alerts.loc[~invalid_interval_mask(alerts)].copy()
    valid_alerts["duration_minutes"] = (
        valid_alerts["finished_at"] - valid_alerts["started_at"]
    ).dt.total_seconds() / 60

    columns = ["oblast", "started_at", "finished_at", "duration_minutes"]
    if "source" in valid_alerts.columns:
        columns.append("source")

    longest = valid_alerts.sort_values("duration_minutes", ascending=False).head(limit)
    longest = longest.loc[:, columns].copy()
    for column in ("started_at", "finished_at"):
        longest[column] = longest[column].map(format_timestamp)
    return longest.reset_index(drop=True)


def build_broad_events_validation(
    valid_alerts: pd.DataFrame,
    merged_alerts: pd.DataFrame,
    limit: int = 50,
) -> pd.DataFrame:
    if BROAD_ALERT_EVENTS_PATH.exists():
        broad_events = pd.read_csv(BROAD_ALERT_EVENTS_PATH)
        for column in ("started_at", "finished_at"):
            broad_events[column] = pd.to_datetime(broad_events[column], utc=True).dt.tz_convert(
                "Europe/Kyiv"
            )
    else:
        broad_events = detect_broad_alert_events(valid_alerts)

    if broad_events.empty:
        return pd.DataFrame(
            columns=[
                "started_at",
                "finished_at",
                "duration_minutes",
                "max_region_coverage",
                "avg_region_coverage",
                "active_region_count_max",
                "active_regions",
            ]
        )

    top_events = broad_events.sort_values("duration_minutes", ascending=False).head(limit)
    rows = []
    for event in top_events.itertuples(index=False):
        active_regions = regions_active_during_interval(
            merged_alerts, event.started_at, event.finished_at
        )
        rows.append(
            {
                "started_at": format_timestamp(event.started_at),
                "finished_at": format_timestamp(event.finished_at),
                "duration_minutes": event.duration_minutes,
                "max_region_coverage": event.max_region_coverage,
                "avg_region_coverage": event.mean_region_coverage,
                "active_region_count_max": event.max_regions_under_alert,
                "active_regions": "; ".join(active_regions),
            }
        )

    return pd.DataFrame(rows)


def regions_active_during_interval(
    merged_alerts: pd.DataFrame,
    started_at: pd.Timestamp,
    finished_at: pd.Timestamp,
) -> list[str]:
    overlap = (merged_alerts["started_at"] < finished_at) & (
        merged_alerts["finished_at"] > started_at
    )
    return sorted(merged_alerts.loc[overlap, "oblast"].dropna().unique())


def build_data_validation_report(
    *,
    data_quality_summary: pd.DataFrame,
    oblast_coverage_summary: pd.DataFrame,
    longest_alert_intervals: pd.DataFrame,
    broad_events_validation: pd.DataFrame,
) -> str:
    quality = data_quality_summary.iloc[0]
    total_raw_hours = oblast_coverage_summary["raw_alert_hours"].sum()
    total_merged_hours = oblast_coverage_summary["merged_alert_hours"].sum()
    overcount_ratio = total_raw_hours / total_merged_hours if total_merged_hours else pd.NA
    overcount_hours = total_raw_hours - total_merged_hours

    longest_interval = longest_alert_intervals.iloc[0] if not longest_alert_intervals.empty else None
    broad_event_count = read_broad_event_count()
    longest_broad_event = (
        broad_events_validation.iloc[0] if not broad_events_validation.empty else None
    )

    lines = [
        "# Data Validation Report",
        "",
        "## Dataset Currently Used",
        "",
        f"- Current MVP pipeline source: `{quality['source_file_name']}`.",
        "- This is the official dataset loaded by `src/load_alerts.py` and filtered to `level == \"oblast\"`.",
        "- Official `raion` and `hromada` rows are present in `data/raw/official_data_en.csv`, but are excluded from MVP v1 outputs to avoid treating local alerts as full-oblast burden.",
        "",
        "## Time Range",
        "",
        f"- Minimum `started_at`: `{quality['min_started_at']}`.",
        f"- Maximum `started_at`: `{quality['max_started_at']}`.",
        f"- Raw row count: `{int(quality['row_count'])}`.",
        f"- Unique oblast count: `{int(quality['unique_oblast_count'])}`.",
        "",
        "## Geographic Level",
        "",
        "- The reliable MVP geographic level is official oblast/city-region rows from `official_data_en.csv`.",
        "- Current processed outputs should be interpreted as oblast-level analytics.",
        "- District, hromada, zonal, or population-weighted analysis should wait for separate source-backed geography and denominator validation.",
        "",
        "## Missing Or Invalid Intervals",
        "",
        f"- Missing `started_at`: `{int(quality['missing_started_at_count'])}`.",
        f"- Missing `finished_at`: `{int(quality['missing_finished_at_count'])}`.",
        f"- Invalid intervals where end is earlier than start: `{int(quality['invalid_interval_count'])}`.",
        f"- Duplicate intervals: `{int(quality['duplicate_interval_count'])}`.",
        "",
        "## Overcounting Before Interval Merging",
        "",
        f"- Raw alert-hours before merging: `{total_raw_hours:.2f}`.",
        f"- Merged alert-hours after overlap removal: `{total_merged_hours:.2f}`.",
        f"- Difference: `{overcount_hours:.2f}` alert-hours.",
        f"- Overall overcount ratio: `{overcount_ratio:.6f}`.",
        "- Values near `1.0` mean the current raw oblast-level feed has little or no overlapping interval overcounting at the oblast level.",
        "- Values materially above `1.0` can reflect exact duplicate source rows or overlapping intervals; processed metrics use merged intervals to avoid alert-hour double-counting.",
        "",
        "## Long Raw Intervals To Inspect",
        "",
    ]

    if longest_interval is not None:
        lines.extend(
            [
                f"- Longest raw interval: `{longest_interval['oblast']}` from `{longest_interval['started_at']}` to `{longest_interval['finished_at']}`.",
                f"- Duration: `{longest_interval['duration_minutes']:.2f}` minutes.",
                "- Very long intervals should be manually reviewed before treating person-hour estimates as stable.",
            ]
        )
    else:
        lines.append("- No valid raw intervals were available for longest-interval review.")

    lines.extend(
        [
            "",
            "## Broad Events Plausibility",
            "",
            f"- Broad strategic-alert events detected: `{broad_event_count}`.",
        ]
    )

    if longest_broad_event is not None:
        lines.extend(
            [
                f"- Longest broad event: `{longest_broad_event['started_at']}` to `{longest_broad_event['finished_at']}`.",
                f"- Duration: `{longest_broad_event['duration_minutes']:.2f}` minutes.",
                f"- Max region coverage: `{longest_broad_event['max_region_coverage']:.2f}`.",
                "- These events are plausible as synchronization/burden events, but they are not cause labels or military attribution.",
            ]
        )
    else:
        lines.append("- No broad events matched the current configured threshold.")

    lines.extend(
        [
            "",
            "## Manual Inspection Before Population Denominators",
            "",
            "- Review the top rows in `longest_alert_intervals.csv` for unusually long source intervals.",
            "- Review `oblast_coverage_summary.csv` for regions with high overcount ratios or unexpected coverage gaps.",
            "- Review `broad_events_validation.csv` for broad events with long duration or unexpected active-region lists.",
            "- Confirm region names in denominators match the `oblast` values in the current MVP outputs.",
            "- Do not add population, employment, or student denominators until their source year, source URL/citation, and limitations are documented.",
            "",
        ]
    )

    return "\n".join(lines)


def read_broad_event_count() -> int:
    if not BROAD_ALERT_EVENTS_PATH.exists():
        return 0
    return len(pd.read_csv(BROAD_ALERT_EVENTS_PATH))


def valid_interval_rows(alerts: pd.DataFrame) -> pd.DataFrame:
    return alerts.loc[~invalid_interval_mask(alerts)].copy()


def invalid_interval_mask(alerts: pd.DataFrame) -> pd.Series:
    return (
        alerts["started_at"].isna()
        | alerts["finished_at"].isna()
        | (alerts["finished_at"] < alerts["started_at"])
    )


def duplicate_interval_mask(alerts: pd.DataFrame) -> pd.Series:
    return alerts.duplicated(subset=["oblast", "started_at", "finished_at"], keep=False)


def valid_duration_seconds(alerts: pd.DataFrame) -> pd.Series:
    valid_mask = ~invalid_interval_mask(alerts)
    durations = pd.Series(0.0, index=alerts.index)
    durations.loc[valid_mask] = (
        alerts.loc[valid_mask, "finished_at"] - alerts.loc[valid_mask, "started_at"]
    ).dt.total_seconds()
    return durations


def format_timestamp(value: pd.Timestamp) -> str:
    if pd.isna(value):
        return ""
    return str(value)


def write_csv(data: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)


def write_markdown(report: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report)


def main() -> None:
    outputs = build_audit_outputs()
    print(f"Wrote {DATA_QUALITY_SUMMARY_PATH}")
    print(f"Wrote {OBLAST_COVERAGE_SUMMARY_PATH}")
    print(f"Wrote {LONGEST_ALERT_INTERVALS_PATH}")
    print(f"Wrote {BROAD_EVENTS_VALIDATION_PATH}")
    print(f"Wrote {DATA_VALIDATION_REPORT_PATH}")
    print(outputs["data_quality_summary"].to_string(index=False))


if __name__ == "__main__":
    main()
