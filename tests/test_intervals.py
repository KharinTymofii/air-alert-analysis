import pandas as pd

from src.intervals import (
    aggregate_region_day_metrics,
    merge_alert_intervals,
    split_intervals_by_day,
)


def kyiv_timestamp(value: str) -> pd.Timestamp:
    return pd.Timestamp(value, tz="Europe/Kyiv")


def test_merge_alert_intervals_merges_overlapping_adjacent_and_nested_intervals():
    alerts = pd.DataFrame(
        {
            "oblast": [
                "Kyiv City",
                "Kyiv City",
                "Kyiv City",
                "Kyiv City",
                "Kyiv City",
            ],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:30"),
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 12:00"),
                kyiv_timestamp("2022-03-01 12:30"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 10:45"),
                kyiv_timestamp("2022-03-01 11:30"),
                kyiv_timestamp("2022-03-01 13:00"),
                kyiv_timestamp("2022-03-01 12:45"),
            ],
        }
    )

    merged = merge_alert_intervals(alerts)

    assert len(merged) == 2
    assert merged.loc[0, "started_at"] == kyiv_timestamp("2022-03-01 10:00")
    assert merged.loc[0, "finished_at"] == kyiv_timestamp("2022-03-01 11:30")
    assert merged.loc[0, "raw_interval_count"] == 3
    assert merged.loc[0, "duration_seconds"] == 5400
    assert merged.loc[1, "started_at"] == kyiv_timestamp("2022-03-01 12:00")
    assert merged.loc[1, "finished_at"] == kyiv_timestamp("2022-03-01 13:00")
    assert merged.loc[1, "raw_interval_count"] == 2


def test_merge_alert_intervals_does_not_merge_separate_oblasts():
    alerts = pd.DataFrame(
        {
            "oblast": ["Kyiv City", "Lvivska oblast"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:15"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 10:45"),
            ],
        }
    )

    merged = merge_alert_intervals(alerts)

    assert len(merged) == 2
    assert set(merged["oblast"]) == {"Kyiv City", "Lvivska oblast"}


def test_split_intervals_by_day_splits_at_local_midnight():
    intervals = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "started_at": [kyiv_timestamp("2022-03-01 23:30")],
            "finished_at": [kyiv_timestamp("2022-03-02 00:30")],
            "raw_interval_count": [1],
        }
    )

    split = split_intervals_by_day(intervals)

    assert len(split) == 2
    assert split.loc[0, "date"] == "2022-03-01"
    assert split.loc[0, "duration_seconds"] == 1800
    assert split.loc[1, "date"] == "2022-03-02"
    assert split.loc[1, "duration_seconds"] == 1800


def test_aggregate_region_day_metrics_avoids_double_counting_overlaps():
    alerts = pd.DataFrame(
        {
            "oblast": ["Kyiv City", "Kyiv City", "Kyiv City"],
            "started_at": [
                kyiv_timestamp("2022-03-01 23:00"),
                kyiv_timestamp("2022-03-01 23:30"),
                kyiv_timestamp("2022-03-02 01:00"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-02 01:00"),
                kyiv_timestamp("2022-03-02 00:30"),
                kyiv_timestamp("2022-03-02 02:00"),
            ],
        }
    )

    metrics = aggregate_region_day_metrics(alerts)

    march_1 = metrics.loc[metrics["date"] == "2022-03-01"].iloc[0]
    march_2 = metrics.loc[metrics["date"] == "2022-03-02"].iloc[0]
    assert march_1["alert_count"] == 1
    assert march_1["alert_hours"] == 1
    assert march_2["alert_count"] == 1
    assert march_2["alert_hours"] == 2

