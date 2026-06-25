from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from src.config import LOCAL_TIMEZONE, OFFICIAL_ALERTS_PATH, VOLUNTEER_ALERTS_PATH


VOLUNTEER_REQUIRED_COLUMNS = ("region", "started_at", "finished_at", "naive")
OFFICIAL_REQUIRED_COLUMNS = (
    "oblast",
    "level",
    "started_at",
    "finished_at",
    "source",
)


@dataclass(frozen=True)
class AlertLoadResult:
    alerts: pd.DataFrame
    validation: pd.DataFrame

    @property
    def is_valid(self) -> bool:
        return bool(self.validation["row_count"].sum() == 0)


def load_volunteer_alerts(
    path: str | Path = VOLUNTEER_ALERTS_PATH,
    *,
    local_timezone: str = LOCAL_TIMEZONE,
    drop_invalid: bool = True,
) -> AlertLoadResult:
    """Load the volunteer oblast-level alert CSV into the internal schema.

    The source timestamps are documented as UTC. The returned timestamps are
    timezone-aware datetimes converted to the project-local timezone.
    """
    raw_alerts = pd.read_csv(path)
    alerts = normalize_volunteer_alerts(raw_alerts, local_timezone=local_timezone)
    validation = validate_alert_intervals(alerts)

    if drop_invalid:
        alerts = drop_invalid_alert_intervals(alerts)

    return AlertLoadResult(alerts=alerts.reset_index(drop=True), validation=validation)


def load_official_alerts(
    path: str | Path = OFFICIAL_ALERTS_PATH,
    *,
    local_timezone: str = LOCAL_TIMEZONE,
    geographic_level: str = "oblast",
    drop_invalid: bool = True,
) -> AlertLoadResult:
    """Load official alert CSV rows for one geographic level into the internal schema.

    The returned schema is keyed by parent oblast. Use geographic_level="oblast"
    for the main oblast-row metrics, or geographic_level="raion" for the
    any-raion-in-oblast reconstruction.
    """
    raw_alerts = pd.read_csv(path)
    alerts = normalize_official_alerts(
        raw_alerts,
        local_timezone=local_timezone,
        geographic_level=geographic_level,
    )
    validation = validate_alert_intervals(alerts)

    if drop_invalid:
        alerts = drop_invalid_alert_intervals(alerts)

    return AlertLoadResult(alerts=alerts.reset_index(drop=True), validation=validation)


def normalize_official_alerts(
    alerts: pd.DataFrame,
    *,
    local_timezone: str = LOCAL_TIMEZONE,
    geographic_level: str = "oblast",
) -> pd.DataFrame:
    """Normalize official alert rows to the internal analysis schema."""
    require_columns(alerts.columns, OFFICIAL_REQUIRED_COLUMNS)

    level = alerts["level"].astype("string").str.strip()
    filtered = alerts.loc[level.eq(geographic_level)].copy()

    normalized = pd.DataFrame(
        {
            "oblast": filtered["oblast"].astype("string").str.strip(),
            "started_at": parse_utc_to_local(filtered["started_at"], local_timezone),
            "finished_at": parse_utc_to_local(filtered["finished_at"], local_timezone),
            "source": filtered["source"].astype("string").str.strip().fillna("official"),
            "source_level": filtered["level"].astype("string").str.strip(),
        }
    )

    normalized["duration_seconds"] = (
        normalized["finished_at"] - normalized["started_at"]
    ).dt.total_seconds()

    return normalized


def normalize_volunteer_alerts(
    alerts: pd.DataFrame,
    *,
    local_timezone: str = LOCAL_TIMEZONE,
) -> pd.DataFrame:
    """Normalize volunteer alert rows to the oblast-level internal schema."""
    require_columns(alerts.columns, VOLUNTEER_REQUIRED_COLUMNS)

    normalized = pd.DataFrame(
        {
            "oblast": alerts["region"].astype("string").str.strip(),
            "started_at": parse_utc_to_local(alerts["started_at"], local_timezone),
            "finished_at": parse_utc_to_local(alerts["finished_at"], local_timezone),
            "naive": parse_boolean(alerts["naive"]),
            "source": "volunteer",
        }
    )

    normalized["duration_seconds"] = (
        normalized["finished_at"] - normalized["started_at"]
    ).dt.total_seconds()

    return normalized


def parse_utc_to_local(values: pd.Series, local_timezone: str = LOCAL_TIMEZONE) -> pd.Series:
    """Parse source timestamps as UTC and convert them to the local analysis timezone."""
    return pd.to_datetime(values, utc=True, errors="coerce").dt.tz_convert(local_timezone)


def parse_boolean(values: pd.Series) -> pd.Series:
    """Parse common CSV boolean representations into pandas nullable booleans."""
    if pd.api.types.is_bool_dtype(values):
        return values.astype("boolean")

    normalized = values.astype("string").str.strip().str.lower()
    parsed = normalized.map(
        {
            "true": True,
            "false": False,
            "1": True,
            "0": False,
            "yes": True,
            "no": False,
        }
    )
    return parsed.astype("boolean")


def validate_alert_intervals(alerts: pd.DataFrame) -> pd.DataFrame:
    """Return row counts for ingestion-level data quality checks."""
    checks = {
        "missing_oblast": alerts["oblast"].isna() | alerts["oblast"].eq(""),
        "missing_started_at": alerts["started_at"].isna(),
        "missing_finished_at": alerts["finished_at"].isna(),
        "end_before_start": alerts["finished_at"] < alerts["started_at"],
        "duplicate_interval": alerts.duplicated(
            subset=["oblast", "started_at", "finished_at"], keep=False
        ),
    }

    rows = [
        {"issue": issue, "row_count": int(mask.fillna(False).sum())}
        for issue, mask in checks.items()
    ]
    return pd.DataFrame(rows, columns=["issue", "row_count"])


def drop_invalid_alert_intervals(alerts: pd.DataFrame) -> pd.DataFrame:
    """Drop rows that cannot safely participate in interval calculations."""
    valid_mask = (
        alerts["oblast"].notna()
        & alerts["oblast"].ne("")
        & alerts["started_at"].notna()
        & alerts["finished_at"].notna()
        & (alerts["finished_at"] >= alerts["started_at"])
    )
    return alerts.loc[valid_mask].copy()


def require_columns(columns: Iterable[str], required_columns: Iterable[str]) -> None:
    missing = sorted(set(required_columns) - set(columns))
    if missing:
        missing_text = ", ".join(missing)
        raise ValueError(f"Missing required column(s): {missing_text}")
