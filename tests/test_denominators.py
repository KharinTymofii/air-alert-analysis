import pandas as pd
import pytest

from src.denominators import (
    build_region_denominator_template,
    normalize_region_denominators,
    validate_region_denominators,
)


def test_build_region_denominator_template_contains_expected_columns_and_oblasts():
    template = build_region_denominator_template(["Kyiv City", "Lvivska oblast", "Kyiv City"])

    assert template["oblast"].tolist() == ["Kyiv City", "Lvivska oblast"]
    assert list(template.columns) == [
        "oblast",
        "population",
        "employed_population",
        "students",
        "denominator_year",
        "denominator_source",
        "notes",
    ]


def test_normalize_region_denominators_coerces_numeric_fields():
    raw = pd.DataFrame(
        {
            "oblast": [" Kyiv City "],
            "population": ["1000"],
            "employed_population": ["500"],
            "students": ["100"],
            "denominator_year": ["2022"],
            "denominator_source": ["manual"],
            "notes": ["test"],
        }
    )

    normalized = normalize_region_denominators(raw)

    assert normalized.loc[0, "oblast"] == "Kyiv City"
    assert normalized.loc[0, "population"] == 1000
    assert normalized.loc[0, "employed_population"] == 500
    assert normalized.loc[0, "students"] == 100
    assert normalized.loc[0, "denominator_year"] == 2022


def test_validate_region_denominators_reports_gaps_and_bad_values():
    denominators = pd.DataFrame(
        {
            "oblast": ["Kyiv City", "Kyiv City", "Unexpected oblast"],
            "population": [1000, None, -1],
            "employed_population": [500, 250, 1],
            "students": [100, 50, 1],
        }
    )

    validation = validate_region_denominators(
        denominators, expected_oblasts=["Kyiv City", "Lvivska oblast"]
    ).set_index("issue")["row_count"]

    assert validation["missing_expected_oblast"] == 1
    assert validation["unexpected_oblast"] == 1
    assert validation["duplicate_oblast"] == 2
    assert validation["missing_numeric_denominator"] == 1
    assert validation["non_positive_denominator"] == 1


def test_normalize_region_denominators_requires_expected_columns():
    with pytest.raises(ValueError, match="Missing required column"):
        normalize_region_denominators(pd.DataFrame({"oblast": ["Kyiv City"]}))
