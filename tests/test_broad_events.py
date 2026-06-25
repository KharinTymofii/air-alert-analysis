import pandas as pd

from src.broad_events import (
    BroadEventConfig,
    build_region_coverage_timeline,
    detect_broad_alert_events,
    summarize_broad_alert_events,
)


def kyiv_timestamp(value: str) -> pd.Timestamp:
    return pd.Timestamp(value, tz="Europe/Kyiv")


def test_build_region_coverage_timeline_counts_simultaneous_oblast_alerts():
    intervals = pd.DataFrame(
        {
            "oblast": ["A", "B", "C"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:05"),
                kyiv_timestamp("2022-03-01 10:10"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 10:30"),
                kyiv_timestamp("2022-03-01 10:20"),
                kyiv_timestamp("2022-03-01 10:15"),
            ],
        }
    )

    timeline = build_region_coverage_timeline(intervals)

    peak = timeline.loc[timeline["regions_under_alert"].idxmax()]
    assert peak["started_at"] == kyiv_timestamp("2022-03-01 10:10")
    assert peak["finished_at"] == kyiv_timestamp("2022-03-01 10:15")
    assert peak["regions_under_alert"] == 3
    assert peak["region_coverage"] == 1.0


def test_detect_broad_alert_events_uses_threshold_and_minimum_duration():
    alerts = pd.DataFrame(
        {
            "oblast": ["A", "B", "C"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:01"),
                kyiv_timestamp("2022-03-01 10:02"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 10:20"),
                kyiv_timestamp("2022-03-01 10:20"),
                kyiv_timestamp("2022-03-01 10:20"),
            ],
        }
    )

    events = detect_broad_alert_events(
        alerts,
        config=BroadEventConfig(coverage_threshold=2 / 3, minimum_duration_minutes=5),
    )

    assert len(events) == 1
    assert events.loc[0, "started_at"] == kyiv_timestamp("2022-03-01 10:01")
    assert events.loc[0, "finished_at"] == kyiv_timestamp("2022-03-01 10:20")
    assert events.loc[0, "max_regions_under_alert"] == 3
    assert events.loc[0, "coverage_basis"] == "region_count"


def test_detect_broad_alert_events_filters_short_events():
    alerts = pd.DataFrame(
        {
            "oblast": ["A", "B", "C"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:00"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 10:03"),
                kyiv_timestamp("2022-03-01 10:03"),
                kyiv_timestamp("2022-03-01 10:03"),
            ],
        }
    )

    events = detect_broad_alert_events(
        alerts,
        config=BroadEventConfig(coverage_threshold=0.85, minimum_duration_minutes=5),
    )

    assert events.empty


def test_summarize_broad_alert_events_counts_duration_and_peak_coverage():
    events = pd.DataFrame(
        {
            "duration_minutes": [10.0, 20.0],
            "max_region_coverage": [0.9, 1.0],
        }
    )

    summary = summarize_broad_alert_events(events).set_index("metric")["value"]

    assert summary["event_count"] == 2
    assert summary["total_duration_hours"] == 0.5
    assert summary["max_duration_minutes"] == 20
    assert summary["max_region_coverage"] == 1.0

