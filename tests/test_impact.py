import pandas as pd

from src.impact import build_impact_region_day, build_impact_summary


def test_build_impact_region_day_computes_person_hour_estimates():
    metrics = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "date": ["2022-03-01"],
            "alert_hours": [2.0],
            "work_alert_hours": [1.5],
            "school_alert_hours": [1.0],
        }
    )
    denominators = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "population": [1000],
            "employed_population": [500],
            "students": [100],
            "denominator_year": [2022],
            "denominator_source": ["test"],
            "notes": ["test"],
        }
    )

    impact = build_impact_region_day(metrics, denominators)

    assert impact.loc[0, "denominator_status"] == "matched"
    assert impact.loc[0, "population_weighted_alert_hours"] == 2000
    assert impact.loc[0, "school_person_hours"] == 100
    assert impact.loc[0, "work_person_hours_scenario_10"] == 75
    assert impact.loc[0, "work_person_hours_scenario_75"] == 562.5


def test_build_impact_region_day_marks_missing_denominators_without_fabricating_values():
    metrics = pd.DataFrame(
        {
            "oblast": ["Kyiv City"],
            "date": ["2022-03-01"],
            "alert_hours": [2.0],
            "work_alert_hours": [1.5],
            "school_alert_hours": [1.0],
        }
    )
    denominators = pd.DataFrame(
        columns=[
            "oblast",
            "population",
            "employed_population",
            "students",
            "denominator_year",
            "denominator_source",
            "notes",
        ]
    )

    impact = build_impact_region_day(metrics, denominators)

    assert impact.loc[0, "denominator_status"] == "missing_denominator"
    assert pd.isna(impact.loc[0, "population_weighted_alert_hours"])
    assert pd.isna(impact.loc[0, "work_person_hours_scenario_10"])


def test_build_impact_summary_counts_matched_and_missing_rows():
    impact = pd.DataFrame(
        {
            "denominator_status": ["matched", "missing_denominator"],
            "population_weighted_alert_hours": [10.0, None],
            "school_person_hours": [5.0, None],
            "work_person_hours_scenario_10": [1.0, None],
            "work_person_hours_scenario_25": [2.5, None],
            "work_person_hours_scenario_50": [5.0, None],
            "work_person_hours_scenario_75": [7.5, None],
        }
    )

    summary = build_impact_summary(impact).set_index("metric")["value"]

    assert summary["region_day_rows"] == 2
    assert summary["matched_region_day_rows"] == 1
    assert summary["missing_denominator_region_day_rows"] == 1
    assert summary["population_weighted_alert_hours"] == 10

