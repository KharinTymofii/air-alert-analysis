from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.intervals import merge_alert_intervals


@dataclass(frozen=True)
class BroadEventConfig:
    coverage_threshold: float = 0.85
    minimum_duration_minutes: float = 5.0
    coverage_basis: str = "region_count"


DEFAULT_BROAD_EVENT_CONFIG = BroadEventConfig()


def detect_broad_alert_events(
    alerts: pd.DataFrame,
    *,
    config: BroadEventConfig = DEFAULT_BROAD_EVENT_CONFIG,
) -> pd.DataFrame:
    """Detect broad strategic-alert events using simultaneous oblast coverage."""
    merged = merge_alert_intervals(alerts)
    timeline = build_region_coverage_timeline(merged)

    if timeline.empty:
        return empty_broad_events()

    event_rows = []
    current_segments = []

    for segment in timeline.itertuples(index=False):
        if segment.region_coverage >= config.coverage_threshold:
            current_segments.append(segment)
            continue

        if current_segments:
            maybe_append_event(event_rows, current_segments, config)
            current_segments = []

    if current_segments:
        maybe_append_event(event_rows, current_segments, config)

    events = pd.DataFrame(event_rows)
    if events.empty:
        return empty_broad_events()

    events.insert(0, "event_id", range(1, len(events) + 1))
    return events


def build_region_coverage_timeline(merged_intervals: pd.DataFrame) -> pd.DataFrame:
    """Build continuous coverage segments from merged oblast intervals."""
    if merged_intervals.empty:
        return pd.DataFrame(
            columns=[
                "started_at",
                "finished_at",
                "duration_seconds",
                "regions_under_alert",
                "total_regions",
                "region_coverage",
            ]
        )

    total_regions = int(merged_intervals["oblast"].nunique())
    changes = []
    for row in merged_intervals.itertuples(index=False):
        if row.finished_at <= row.started_at:
            continue
        changes.append({"timestamp": row.started_at, "delta": 1})
        changes.append({"timestamp": row.finished_at, "delta": -1})

    if not changes:
        return pd.DataFrame()

    changes_by_timestamp = (
        pd.DataFrame(changes)
        .groupby("timestamp", as_index=False)
        .agg(delta=("delta", "sum"))
        .sort_values("timestamp")
        .reset_index(drop=True)
    )

    rows = []
    active_regions = 0
    for index, change in changes_by_timestamp.iterrows():
        active_regions += int(change["delta"])
        if index == len(changes_by_timestamp) - 1:
            continue

        segment_start = change["timestamp"]
        segment_end = changes_by_timestamp.loc[index + 1, "timestamp"]
        if segment_end <= segment_start:
            continue

        rows.append(
            {
                "started_at": segment_start,
                "finished_at": segment_end,
                "duration_seconds": (segment_end - segment_start).total_seconds(),
                "regions_under_alert": active_regions,
                "total_regions": total_regions,
                "region_coverage": active_regions / total_regions,
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "started_at",
            "finished_at",
            "duration_seconds",
            "regions_under_alert",
            "total_regions",
            "region_coverage",
        ],
    )


def maybe_append_event(
    event_rows: list[dict],
    segments: list,
    config: BroadEventConfig,
) -> None:
    duration_seconds = sum(segment.duration_seconds for segment in segments)
    minimum_seconds = config.minimum_duration_minutes * 60
    if duration_seconds < minimum_seconds:
        return

    weighted_coverage_sum = sum(
        segment.region_coverage * segment.duration_seconds for segment in segments
    )
    weighted_regions_sum = sum(
        segment.regions_under_alert * segment.duration_seconds for segment in segments
    )
    peak_segment = max(segments, key=lambda segment: segment.regions_under_alert)

    event_rows.append(
        {
            "started_at": segments[0].started_at,
            "finished_at": segments[-1].finished_at,
            "duration_minutes": duration_seconds / 60,
            "max_region_coverage": max(segment.region_coverage for segment in segments),
            "mean_region_coverage": weighted_coverage_sum / duration_seconds,
            "max_regions_under_alert": peak_segment.regions_under_alert,
            "mean_regions_under_alert": weighted_regions_sum / duration_seconds,
            "total_regions": peak_segment.total_regions,
            "coverage_threshold": config.coverage_threshold,
            "minimum_duration_minutes": config.minimum_duration_minutes,
            "coverage_basis": config.coverage_basis,
        }
    )


def summarize_broad_alert_events(events: pd.DataFrame) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame(
            [
                {"metric": "event_count", "value": 0},
                {"metric": "total_duration_hours", "value": 0.0},
                {"metric": "max_duration_minutes", "value": 0.0},
                {"metric": "max_region_coverage", "value": 0.0},
            ]
        )

    return pd.DataFrame(
        [
            {"metric": "event_count", "value": len(events)},
            {
                "metric": "total_duration_hours",
                "value": events["duration_minutes"].sum() / 60,
            },
            {
                "metric": "max_duration_minutes",
                "value": events["duration_minutes"].max(),
            },
            {
                "metric": "max_region_coverage",
                "value": events["max_region_coverage"].max(),
            },
        ]
    )


def empty_broad_events() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "event_id",
            "started_at",
            "finished_at",
            "duration_minutes",
            "max_region_coverage",
            "mean_region_coverage",
            "max_regions_under_alert",
            "mean_regions_under_alert",
            "total_regions",
            "coverage_threshold",
            "minimum_duration_minutes",
            "coverage_basis",
        ]
    )

