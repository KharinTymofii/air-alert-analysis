from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, time

import pandas as pd


INTERVAL_COLUMNS = ("oblast", "started_at", "finished_at")


def merge_alert_intervals(alerts: pd.DataFrame) -> pd.DataFrame:
    """Merge overlapping or adjacent alert intervals within each oblast."""
    require_columns(alerts.columns, INTERVAL_COLUMNS)

    rows = []
    sorted_alerts = alerts.sort_values(["oblast", "started_at", "finished_at"])

    for oblast, group in sorted_alerts.groupby("oblast", sort=False):
        current_start = None
        current_end = None
        raw_interval_count = 0

        for row in group.itertuples(index=False):
            started_at = row.started_at
            finished_at = row.finished_at

            if current_start is None:
                current_start = started_at
                current_end = finished_at
                raw_interval_count = 1
                continue

            if started_at <= current_end:
                current_end = max(current_end, finished_at)
                raw_interval_count += 1
                continue

            rows.append(
                _interval_row(oblast, current_start, current_end, raw_interval_count)
            )
            current_start = started_at
            current_end = finished_at
            raw_interval_count = 1

        if current_start is not None:
            rows.append(_interval_row(oblast, current_start, current_end, raw_interval_count))

    return pd.DataFrame(
        rows,
        columns=[
            "oblast",
            "started_at",
            "finished_at",
            "raw_interval_count",
            "duration_seconds",
        ],
    )


def split_intervals_by_day(intervals: pd.DataFrame) -> pd.DataFrame:
    """Split merged intervals at local midnight boundaries."""
    require_columns(intervals.columns, INTERVAL_COLUMNS)

    rows = []
    for row in intervals.itertuples(index=False):
        current_start = row.started_at
        finished_at = row.finished_at
        raw_interval_count = getattr(row, "raw_interval_count", 1)

        while current_start < finished_at:
            next_midnight = next_local_midnight(current_start)
            segment_end = min(finished_at, next_midnight)
            if segment_end <= current_start:
                raise ValueError(
                    "Interval splitting did not advance; check timezone-aware inputs."
                )
            rows.append(
                {
                    "oblast": row.oblast,
                    "date": current_start.date().isoformat(),
                    "started_at": current_start,
                    "finished_at": segment_end,
                    "raw_interval_count": raw_interval_count,
                    "duration_seconds": (segment_end - current_start).total_seconds(),
                }
            )
            current_start = segment_end

    return pd.DataFrame(
        rows,
        columns=[
            "oblast",
            "date",
            "started_at",
            "finished_at",
            "raw_interval_count",
            "duration_seconds",
        ],
    )


def aggregate_region_day_metrics(alerts: pd.DataFrame) -> pd.DataFrame:
    """Build MVP region-day alert metrics from raw normalized alert intervals."""
    merged = merge_alert_intervals(alerts)
    daily_intervals = split_intervals_by_day(merged)

    if daily_intervals.empty:
        return pd.DataFrame(columns=["oblast", "date", "alert_count", "alert_hours"])

    metrics = (
        daily_intervals.groupby(["oblast", "date"], as_index=False)
        .agg(
            alert_count=("started_at", "count"),
            alert_hours=("duration_seconds", lambda seconds: seconds.sum() / 3600),
        )
        .sort_values(["date", "oblast"])
        .reset_index(drop=True)
    )

    return metrics


def next_local_midnight(timestamp: pd.Timestamp) -> pd.Timestamp:
    next_date = timestamp.date() + pd.Timedelta(days=1)
    midnight = datetime.combine(next_date, time.min)
    return pd.Timestamp(midnight, tz=timestamp.tz)


def _interval_row(
    oblast: str,
    started_at: pd.Timestamp,
    finished_at: pd.Timestamp,
    raw_interval_count: int,
) -> dict:
    return {
        "oblast": oblast,
        "started_at": started_at,
        "finished_at": finished_at,
        "raw_interval_count": raw_interval_count,
        "duration_seconds": (finished_at - started_at).total_seconds(),
    }


def require_columns(columns: Iterable[str], required_columns: Iterable[str]) -> None:
    missing = sorted(set(required_columns) - set(columns))
    if missing:
        missing_text = ", ".join(missing)
        raise ValueError(f"Missing required column(s): {missing_text}")
