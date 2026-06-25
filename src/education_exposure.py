from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from src.config import EDUCATION_DENOMINATORS_PATH
from src.denominators import require_columns


EDUCATION_DENOMINATOR_COLUMNS = (
    "oblast",
    "schools_total_count",
    "schools_count",
    "schools_paused_count",
    "school_branch_count",
    "hub_school_count",
    "rows_with_region_from_koatuu",
    "source_name",
    "source_url",
    "source_year",
    "notes",
)

NUMERIC_EDUCATION_DENOMINATOR_COLUMNS = (
    "schools_total_count",
    "schools_count",
    "schools_paused_count",
    "school_branch_count",
    "hub_school_count",
    "rows_with_region_from_koatuu",
)


def load_education_denominators(
    path: str | Path = EDUCATION_DENOMINATORS_PATH,
) -> pd.DataFrame:
    """Load oblast-level education infrastructure denominator data."""
    denominators = pd.read_csv(path)
    require_columns(denominators.columns, EDUCATION_DENOMINATOR_COLUMNS)
    return normalize_education_denominators(denominators)


def normalize_education_denominators(denominators: pd.DataFrame) -> pd.DataFrame:
    require_columns(denominators.columns, EDUCATION_DENOMINATOR_COLUMNS)
    normalized = denominators.loc[:, EDUCATION_DENOMINATOR_COLUMNS].copy()
    normalized["oblast"] = normalized["oblast"].astype("string").str.strip()

    for column in NUMERIC_EDUCATION_DENOMINATOR_COLUMNS:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    normalized["source_year"] = pd.to_numeric(
        normalized["source_year"], errors="coerce"
    ).astype("Int64")
    normalized["source_name"] = normalized["source_name"].astype("string")
    normalized["source_url"] = normalized["source_url"].astype("string")
    normalized["notes"] = normalized["notes"].astype("string")

    return normalized


def validate_education_denominators(
    denominators: pd.DataFrame,
    expected_oblasts: Iterable[str],
) -> pd.DataFrame:
    expected = {oblast for oblast in expected_oblasts if pd.notna(oblast)}
    observed = set(denominators["oblast"].dropna())

    duplicate_oblast = denominators.duplicated("oblast", keep=False)
    missing_schools_count = denominators["schools_count"].isna()
    non_positive_schools_count = denominators["schools_count"].le(0).fillna(False)

    rows = [
        {"issue": "missing_expected_oblast", "row_count": len(expected - observed)},
        {"issue": "unexpected_oblast", "row_count": len(observed - expected)},
        {"issue": "duplicate_oblast", "row_count": int(duplicate_oblast.sum())},
        {
            "issue": "missing_schools_count",
            "row_count": int(missing_schools_count.sum()),
        },
        {
            "issue": "non_positive_schools_count",
            "row_count": int(non_positive_schools_count.sum()),
        },
    ]
    return pd.DataFrame(rows, columns=["issue", "row_count"])


def build_education_exposure_region_day(
    region_day_metrics: pd.DataFrame,
    education_denominators: pd.DataFrame,
) -> pd.DataFrame:
    """Compute school-institution hours exposed to school-window alerts."""
    exposure = region_day_metrics.merge(
        education_denominators,
        on="oblast",
        how="left",
    )
    exposure["education_denominator_status"] = "matched"
    missing_denominator = exposure["schools_count"].isna()
    exposure.loc[missing_denominator, "education_denominator_status"] = (
        "missing_denominator"
    )
    exposure["school_institution_alert_hours"] = (
        exposure["school_alert_hours"] * exposure["schools_count"]
    )

    columns = [
        "date",
        "oblast",
        "school_alert_hours",
        "schools_count",
        "schools_total_count",
        "schools_paused_count",
        "school_branch_count",
        "hub_school_count",
        "school_institution_alert_hours",
        "education_denominator_status",
        "source_name",
        "source_url",
        "source_year",
        "notes",
    ]
    return exposure.loc[:, columns]


def build_education_exposure_summary(
    education_exposure_region_day: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize education infrastructure exposure by oblast."""
    if education_exposure_region_day.empty:
        return pd.DataFrame(
            columns=[
                "oblast",
                "total_school_alert_hours",
                "schools_count",
                "school_institution_alert_hours",
                "education_denominator_status",
                "source_name",
                "source_year",
            ]
        )

    matched = education_exposure_region_day[
        "education_denominator_status"
    ].eq("matched")
    summary = (
        education_exposure_region_day.loc[matched]
        .groupby("oblast", as_index=False)
        .agg(
            total_school_alert_hours=("school_alert_hours", "sum"),
            schools_count=("schools_count", "max"),
            school_institution_alert_hours=(
                "school_institution_alert_hours",
                "sum",
            ),
            source_name=("source_name", "first"),
            source_year=("source_year", "first"),
        )
        .sort_values("school_institution_alert_hours", ascending=False)
        .reset_index(drop=True)
    )
    summary["education_denominator_status"] = "matched"
    return summary.loc[
        :,
        [
            "oblast",
            "total_school_alert_hours",
            "schools_count",
            "school_institution_alert_hours",
            "education_denominator_status",
            "source_name",
            "source_year",
        ],
    ]
