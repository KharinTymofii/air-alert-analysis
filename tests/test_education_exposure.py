import pandas as pd
import pytest

from src.education_exposure import (
    build_education_exposure_region_day,
    build_education_exposure_summary,
    normalize_education_denominators,
    validate_education_denominators,
)


def education_denominators() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "schools_total_count": ["11"],
            "schools_count": ["10"],
            "schools_paused_count": ["1"],
            "school_branch_count": ["2"],
            "hub_school_count": ["3"],
            "rows_with_region_from_koatuu": ["0"],
            "source_name": ["EDBO"],
            "source_url": ["https://example.test"],
            "source_year": ["2026"],
            "notes": ["test"],
        }
    )


def test_normalize_education_denominators_coerces_fields():
    normalized = normalize_education_denominators(education_denominators())

    assert normalized.loc[0, "oblast"] == "Kyiv City"
    assert normalized.loc[0, "schools_count"] == 10
    assert normalized.loc[0, "schools_total_count"] == 11
    assert normalized.loc[0, "source_year"] == 2026


def test_normalize_education_denominators_requires_expected_columns():
    with pytest.raises(ValueError, match="Missing required column"):
        normalize_education_denominators(pd.DataFrame({"oblast": ["Kyiv City"]}))


def test_validate_education_denominators_reports_gaps_and_bad_values():
    denominators = normalize_education_denominators(
        pd.concat(
            [
                education_denominators(),
                education_denominators().assign(
                    oblast="Unexpected oblast",
                    schools_count="-1",
                ),
                education_denominators().assign(
                    oblast="Kyiv City",
                    schools_count=None,
                ),
            ],
            ignore_index=True,
        )
    )

    validation = validate_education_denominators(
        denominators, expected_oblasts=["Kyiv City", "Lvivska oblast"]
    ).set_index("issue")["row_count"]

    assert validation["missing_expected_oblast"] == 1
    assert validation["unexpected_oblast"] == 1
    assert validation["duplicate_oblast"] == 2
    assert validation["missing_schools_count"] == 1
    assert validation["non_positive_schools_count"] == 1


def test_build_education_exposure_region_day_computes_institution_hours():
    metrics = pd.DataFrame(
        {
            "date": ["2022-03-01"],
            "oblast": ["Kyiv City"],
            "school_alert_hours": [2.5],
        }
    )
    denominators = normalize_education_denominators(education_denominators())

    exposure = build_education_exposure_region_day(metrics, denominators)

    assert exposure.loc[0, "education_denominator_status"] == "matched"
    assert exposure.loc[0, "schools_count"] == 10
    assert exposure.loc[0, "school_institution_alert_hours"] == 25


def test_build_education_exposure_marks_missing_denominators():
    metrics = pd.DataFrame(
        {
            "date": ["2022-03-01"],
            "oblast": ["Lvivska oblast"],
            "school_alert_hours": [2.5],
        }
    )
    denominators = normalize_education_denominators(education_denominators())

    exposure = build_education_exposure_region_day(metrics, denominators)

    assert exposure.loc[0, "education_denominator_status"] == "missing_denominator"
    assert pd.isna(exposure.loc[0, "school_institution_alert_hours"])


def test_build_education_exposure_summary_aggregates_by_oblast():
    exposure = pd.DataFrame(
        {
            "date": ["2022-03-01", "2022-03-02"],
            "oblast": ["Kyiv City", "Kyiv City"],
            "school_alert_hours": [1.0, 2.0],
            "schools_count": [10, 10],
            "school_institution_alert_hours": [10.0, 20.0],
            "education_denominator_status": ["matched", "matched"],
            "source_name": ["EDBO", "EDBO"],
            "source_year": [2026, 2026],
        }
    )

    summary = build_education_exposure_summary(exposure).iloc[0]

    assert summary["oblast"] == "Kyiv City"
    assert summary["total_school_alert_hours"] == 3
    assert summary["schools_count"] == 10
    assert summary["school_institution_alert_hours"] == 30
