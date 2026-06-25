import pandas as pd

from src.metrics import (
    add_time_window_overlap_seconds,
    build_region_day_metrics,
    overlap_seconds,
)


def kyiv_timestamp(value: str) -> pd.Timestamp:
    return pd.Timestamp(value, tz="Europe/Kyiv")


def test_overlap_seconds_returns_only_intersection():
    assert (
        overlap_seconds(
            kyiv_timestamp("2022-03-01 07:00"),
            kyiv_timestamp("2022-03-01 10:00"),
            kyiv_timestamp("2022-03-01 09:00"),
            kyiv_timestamp("2022-03-01 18:00"),
        )
        == 3600
    )


def test_add_time_window_overlap_seconds_counts_day_night_work_and_school():
    daily_intervals = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "date": ["2022-03-01"],
            "started_at": [kyiv_timestamp("2022-03-01 05:00")],
            "finished_at": [kyiv_timestamp("2022-03-01 23:00")],
            "raw_interval_count": [1],
            "duration_seconds": [18 * 3600],
        }
    )

    metrics = add_time_window_overlap_seconds(daily_intervals)

    assert metrics.loc[0, "day_overlap_seconds"] == 16 * 3600
    assert metrics.loc[0, "night_overlap_seconds"] == 2 * 3600
    assert metrics.loc[0, "work_overlap_seconds"] == 9 * 3600
    assert metrics.loc[0, "school_overlap_seconds"] == 6.5 * 3600


def test_add_time_window_overlap_seconds_excludes_weekends_for_work_and_school():
    daily_intervals = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "date": ["2022-03-05"],
            "started_at": [kyiv_timestamp("2022-03-05 09:00")],
            "finished_at": [kyiv_timestamp("2022-03-05 15:00")],
            "raw_interval_count": [1],
            "duration_seconds": [6 * 3600],
        }
    )

    metrics = add_time_window_overlap_seconds(daily_intervals)

    assert metrics.loc[0, "work_overlap_seconds"] == 0
    assert metrics.loc[0, "school_overlap_seconds"] == 0


def test_build_region_day_metrics_adds_overlap_hour_columns_after_merging():
    alerts = pd.DataFrame(
        {
            "oblast": ["Kyiv City", "Kyiv City"],
            "started_at": [
                kyiv_timestamp("2022-03-01 08:00"),
                kyiv_timestamp("2022-03-01 09:00"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 11:00"),
            ],
        }
    )

    metrics = build_region_day_metrics(alerts)

    assert len(metrics) == 1
    assert metrics.loc[0, "alert_count"] == 1
    assert metrics.loc[0, "alert_hours"] == 3
    assert metrics.loc[0, "day_alert_hours"] == 3
    assert metrics.loc[0, "night_alert_hours"] == 0
    assert metrics.loc[0, "work_alert_hours"] == 2
    assert metrics.loc[0, "school_alert_hours"] == 2.5


def test_build_region_day_metrics_merges_overlapping_raion_rows_by_oblast():
    alerts = pd.DataFrame(
        {
            "oblast": ["Kyivska oblast", "Kyivska oblast"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:30"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 11:30"),
            ],
            "source_level": ["raion", "raion"],
        }
    )

    metrics = build_region_day_metrics(alerts)

    assert len(metrics) == 1
    assert metrics.loc[0, "oblast"] == "Kyivska oblast"
    assert metrics.loc[0, "alert_count"] == 1
    assert metrics.loc[0, "alert_hours"] == 1.5
