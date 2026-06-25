import pandas as pd

from src.audit_outputs import (
    build_broad_events_validation,
    build_data_quality_summary,
    build_oblast_coverage_summary,
    regions_active_during_interval,
)
from src.intervals import merge_alert_intervals


def kyiv_timestamp(value: str) -> pd.Timestamp:
    return pd.Timestamp(value, tz="Europe/Kyiv")


def test_build_data_quality_summary_counts_quality_issues():
    alerts = pd.DataFrame(
        {
            "oblast": ["A", "A", "B", "B"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:00"),
                pd.NaT,
                kyiv_timestamp("2022-03-01 12:00"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 12:30"),
                kyiv_timestamp("2022-03-01 11:30"),
            ],
        }
    )

    summary = build_data_quality_summary(alerts, source_file="sample.csv").iloc[0]

    assert summary["source_file_name"] == "sample.csv"
    assert summary["row_count"] == 4
    assert summary["unique_oblast_count"] == 2
    assert summary["missing_started_at_count"] == 1
    assert summary["missing_finished_at_count"] == 0
    assert summary["invalid_interval_count"] == 2
    assert summary["duplicate_interval_count"] == 2


def test_build_oblast_coverage_summary_reports_overcount_ratio():
    alerts = pd.DataFrame(
        {
            "oblast": ["A", "A"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:30"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 11:30"),
            ],
        }
    )
    merged = merge_alert_intervals(alerts)

    summary = build_oblast_coverage_summary(alerts, merged).iloc[0]

    assert summary["row_count"] == 2
    assert summary["raw_alert_hours"] == 2
    assert summary["merged_alert_hours"] == 1.5
    assert round(summary["overcount_ratio"], 6) == round(2 / 1.5, 6)


def test_regions_active_during_interval_lists_overlapping_oblasts():
    merged = pd.DataFrame(
        {
            "oblast": ["A", "B", "C"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:15"),
                kyiv_timestamp("2022-03-01 12:00"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 10:45"),
                kyiv_timestamp("2022-03-01 13:00"),
            ],
        }
    )

    assert regions_active_during_interval(
        merged,
        kyiv_timestamp("2022-03-01 10:30"),
        kyiv_timestamp("2022-03-01 10:40"),
    ) == ["A", "B"]


def test_build_broad_events_validation_includes_active_regions(monkeypatch, tmp_path):
    broad_events = pd.DataFrame(
        {
            "started_at": [kyiv_timestamp("2022-03-01 10:00")],
            "finished_at": [kyiv_timestamp("2022-03-01 11:00")],
            "duration_minutes": [60.0],
            "max_region_coverage": [1.0],
            "mean_region_coverage": [1.0],
            "max_regions_under_alert": [2],
        }
    )
    merged = pd.DataFrame(
        {
            "oblast": ["A", "B"],
            "started_at": [
                kyiv_timestamp("2022-03-01 10:00"),
                kyiv_timestamp("2022-03-01 10:05"),
            ],
            "finished_at": [
                kyiv_timestamp("2022-03-01 11:00"),
                kyiv_timestamp("2022-03-01 10:55"),
            ],
        }
    )

    monkeypatch.setattr(
        "src.audit_outputs.BROAD_ALERT_EVENTS_PATH",
        tmp_path / "missing_broad_events.csv",
    )
    monkeypatch.setattr("src.audit_outputs.detect_broad_alert_events", lambda _: broad_events)

    validation = build_broad_events_validation(pd.DataFrame(), merged)

    assert validation.loc[0, "avg_region_coverage"] == 1.0
    assert validation.loc[0, "active_region_count_max"] == 2
    assert validation.loc[0, "active_regions"] == "A; B"
