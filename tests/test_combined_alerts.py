from __future__ import annotations

import pandas as pd

from src.combined_alerts import combine_oblast_and_raion_alerts
from src.metrics import build_region_day_metrics


def test_combined_oblast_raion_alerts_do_not_double_count_overlaps():
    oblast_alerts = pd.DataFrame(
        {
            "oblast": ["Kyivska oblast"],
            "started_at": [pd.Timestamp("2024-01-01 10:00", tz="Europe/Kyiv")],
            "finished_at": [pd.Timestamp("2024-01-01 11:00", tz="Europe/Kyiv")],
            "source": ["official"],
            "source_level": ["oblast"],
        }
    )
    raion_alerts = pd.DataFrame(
        {
            "oblast": ["Kyivska oblast"],
            "started_at": [pd.Timestamp("2024-01-01 10:30", tz="Europe/Kyiv")],
            "finished_at": [pd.Timestamp("2024-01-01 12:00", tz="Europe/Kyiv")],
            "source": ["official"],
            "source_level": ["raion"],
        }
    )

    combined = combine_oblast_and_raion_alerts(oblast_alerts, raion_alerts)
    metrics = build_region_day_metrics(combined)

    assert metrics.loc[0, "alert_hours"] == 2.0
    assert metrics.loc[0, "alert_count"] == 1
