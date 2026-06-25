from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from src.config import REGION_DENOMINATORS_PATH


DENOMINATOR_COLUMNS = (
    "oblast",
    "population",
    "employed_population",
    "students",
    "denominator_year",
    "denominator_source",
    "notes",
)

NUMERIC_DENOMINATOR_COLUMNS = ("population", "employed_population", "students")


def load_region_denominators(
    path: str | Path = REGION_DENOMINATORS_PATH,
) -> pd.DataFrame:
    """Load regional denominator data used for person-hour burden estimates."""
    denominators = pd.read_csv(path)
    require_columns(denominators.columns, DENOMINATOR_COLUMNS)
    return normalize_region_denominators(denominators)


def normalize_region_denominators(denominators: pd.DataFrame) -> pd.DataFrame:
    require_columns(denominators.columns, DENOMINATOR_COLUMNS)
    normalized = denominators.loc[:, DENOMINATOR_COLUMNS].copy()
    normalized["oblast"] = normalized["oblast"].astype("string").str.strip()

    for column in NUMERIC_DENOMINATOR_COLUMNS:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    normalized["denominator_year"] = pd.to_numeric(
        normalized["denominator_year"], errors="coerce"
    ).astype("Int64")
    normalized["denominator_source"] = normalized["denominator_source"].astype("string")
    normalized["notes"] = normalized["notes"].astype("string")

    return normalized


def build_region_denominator_template(oblasts: Iterable[str]) -> pd.DataFrame:
    """Build an empty denominator template for manual source-backed completion."""
    unique_oblasts = sorted({oblast for oblast in oblasts if pd.notna(oblast)})
    return pd.DataFrame(
        {
            "oblast": unique_oblasts,
            "population": pd.NA,
            "employed_population": pd.NA,
            "students": pd.NA,
            "denominator_year": pd.NA,
            "denominator_source": pd.NA,
            "notes": pd.NA,
        },
        columns=DENOMINATOR_COLUMNS,
    )


def validate_region_denominators(
    denominators: pd.DataFrame,
    expected_oblasts: Iterable[str],
) -> pd.DataFrame:
    expected = {oblast for oblast in expected_oblasts if pd.notna(oblast)}
    observed = set(denominators["oblast"].dropna())

    duplicate_oblast = denominators.duplicated("oblast", keep=False)
    missing_numeric = denominators.loc[:, NUMERIC_DENOMINATOR_COLUMNS].isna().any(axis=1)
    non_positive = (
        denominators.loc[:, NUMERIC_DENOMINATOR_COLUMNS]
        .le(0)
        .fillna(False)
        .any(axis=1)
    )

    rows = [
        {"issue": "missing_expected_oblast", "row_count": len(expected - observed)},
        {"issue": "unexpected_oblast", "row_count": len(observed - expected)},
        {"issue": "duplicate_oblast", "row_count": int(duplicate_oblast.sum())},
        {"issue": "missing_numeric_denominator", "row_count": int(missing_numeric.sum())},
        {"issue": "non_positive_denominator", "row_count": int(non_positive.sum())},
    ]
    return pd.DataFrame(rows, columns=["issue", "row_count"])


def require_columns(columns: Iterable[str], required_columns: Iterable[str]) -> None:
    missing = sorted(set(required_columns) - set(columns))
    if missing:
        missing_text = ", ".join(missing)
        raise ValueError(f"Missing required column(s): {missing_text}")
