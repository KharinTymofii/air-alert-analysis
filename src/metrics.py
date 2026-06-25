from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

import pandas as pd

from src.config import LOCAL_TIMEZONE
from src.intervals import merge_alert_intervals, split_intervals_by_day


@dataclass(frozen=True)
class TimeWindowAssumptions:
    day_start: time = time(6, 0)
    day_end: time = time(22, 0)
    work_start: time = time(9, 0)
    work_end: time = time(18, 0)
    school_start: time = time(8, 30)
    school_end: time = time(15, 0)
    work_weekdays: tuple[int, ...] = (0, 1, 2, 3, 4)
    school_weekdays: tuple[int, ...] = (0, 1, 2, 3, 4)
    timezone: str = LOCAL_TIMEZONE


DEFAULT_TIME_WINDOWS = TimeWindowAssumptions()


def build_region_day_metrics(
    alerts: pd.DataFrame,
    *,
    assumptions: TimeWindowAssumptions = DEFAULT_TIME_WINDOWS,
) -> pd.DataFrame:
    """Build region-day alert metrics from normalized alert intervals."""
    merged = merge_alert_intervals(alerts)
    daily_intervals = split_intervals_by_day(merged)
    daily_intervals = add_time_window_overlap_seconds(
        daily_intervals, assumptions=assumptions
    )

    if daily_intervals.empty:
        return pd.DataFrame(
            columns=[
                "oblast",
                "date",
                "alert_count",
                "alert_hours",
                "day_alert_hours",
                "night_alert_hours",
                "work_alert_hours",
                "school_alert_hours",
            ]
        )

    metrics = (
        daily_intervals.groupby(["oblast", "date"], as_index=False)
        .agg(
            alert_count=("started_at", "count"),
            alert_hours=("duration_seconds", _seconds_to_hours),
            day_alert_hours=("day_overlap_seconds", _seconds_to_hours),
            night_alert_hours=("night_overlap_seconds", _seconds_to_hours),
            work_alert_hours=("work_overlap_seconds", _seconds_to_hours),
            school_alert_hours=("school_overlap_seconds", _seconds_to_hours),
        )
        .sort_values(["date", "oblast"])
        .reset_index(drop=True)
    )

    return metrics


def add_time_window_overlap_seconds(
    daily_intervals: pd.DataFrame,
    *,
    assumptions: TimeWindowAssumptions = DEFAULT_TIME_WINDOWS,
) -> pd.DataFrame:
    """Add day/night/work/school overlap seconds to already day-split intervals."""
    intervals = daily_intervals.copy()

    if intervals.empty:
        intervals["day_overlap_seconds"] = pd.Series(dtype="float64")
        intervals["night_overlap_seconds"] = pd.Series(dtype="float64")
        intervals["work_overlap_seconds"] = pd.Series(dtype="float64")
        intervals["school_overlap_seconds"] = pd.Series(dtype="float64")
        return intervals

    day_seconds = []
    work_seconds = []
    school_seconds = []

    for row in intervals.itertuples(index=False):
        local_date = row.started_at.date()
        weekday = row.started_at.weekday()

        day_start, day_end = local_window_bounds(
            local_date, assumptions.day_start, assumptions.day_end, assumptions.timezone
        )
        day_seconds.append(overlap_seconds(row.started_at, row.finished_at, day_start, day_end))

        if weekday in assumptions.work_weekdays:
            work_start, work_end = local_window_bounds(
                local_date,
                assumptions.work_start,
                assumptions.work_end,
                assumptions.timezone,
            )
            work_seconds.append(
                overlap_seconds(row.started_at, row.finished_at, work_start, work_end)
            )
        else:
            work_seconds.append(0.0)

        if weekday in assumptions.school_weekdays:
            school_start, school_end = local_window_bounds(
                local_date,
                assumptions.school_start,
                assumptions.school_end,
                assumptions.timezone,
            )
            school_seconds.append(
                overlap_seconds(row.started_at, row.finished_at, school_start, school_end)
            )
        else:
            school_seconds.append(0.0)

    intervals["day_overlap_seconds"] = day_seconds
    intervals["night_overlap_seconds"] = (
        intervals["duration_seconds"] - intervals["day_overlap_seconds"]
    )
    intervals["work_overlap_seconds"] = work_seconds
    intervals["school_overlap_seconds"] = school_seconds

    return intervals


def local_window_bounds(
    local_date: date,
    starts_at: time,
    ends_at: time,
    timezone: str,
) -> tuple[pd.Timestamp, pd.Timestamp]:
    window_start = pd.Timestamp(datetime.combine(local_date, starts_at), tz=timezone)
    window_end = pd.Timestamp(datetime.combine(local_date, ends_at), tz=timezone)
    return window_start, window_end


def overlap_seconds(
    interval_start: pd.Timestamp,
    interval_end: pd.Timestamp,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
) -> float:
    overlap_start = max(interval_start, window_start)
    overlap_end = min(interval_end, window_end)
    if overlap_end <= overlap_start:
        return 0.0
    return float((overlap_end - overlap_start).total_seconds())


def _seconds_to_hours(seconds: pd.Series) -> float:
    return float(seconds.sum() / 3600)

