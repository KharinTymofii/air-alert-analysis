from __future__ import annotations

import pandas as pd


DISRUPTION_RATES = (0.10, 0.25, 0.50, 0.75)


def build_impact_region_day(
    region_day_metrics: pd.DataFrame,
    denominators: pd.DataFrame,
    *,
    disruption_rates: tuple[float, ...] = DISRUPTION_RATES,
) -> pd.DataFrame:
    """Join region-day alert metrics to denominators and compute burden estimates."""
    impact = region_day_metrics.merge(denominators, on="oblast", how="left")

    impact["denominator_status"] = "matched"
    denominator_missing = impact[
        ["population", "employed_population", "students"]
    ].isna().any(axis=1)
    impact.loc[denominator_missing, "denominator_status"] = "missing_denominator"

    impact["population_weighted_alert_hours"] = (
        impact["alert_hours"] * impact["population"]
    )
    impact["school_person_hours"] = impact["school_alert_hours"] * impact["students"]

    for rate in disruption_rates:
        column = work_scenario_column_name(rate)
        impact[column] = impact["work_alert_hours"] * impact["employed_population"] * rate

    return impact


def build_impact_summary(impact_region_day: pd.DataFrame) -> pd.DataFrame:
    """Summarize available impact estimates without hiding denominator gaps."""
    matched = impact_region_day["denominator_status"].eq("matched")
    numeric_columns = [
        "population_weighted_alert_hours",
        "school_person_hours",
        *[work_scenario_column_name(rate) for rate in DISRUPTION_RATES],
    ]

    rows = [
        {"metric": "region_day_rows", "value": len(impact_region_day)},
        {"metric": "matched_region_day_rows", "value": int(matched.sum())},
        {
            "metric": "missing_denominator_region_day_rows",
            "value": int((~matched).sum()),
        },
    ]
    for column in numeric_columns:
        rows.append(
            {
                "metric": column,
                "value": impact_region_day.loc[matched, column].sum(min_count=1),
            }
        )

    return pd.DataFrame(rows, columns=["metric", "value"])


def work_scenario_column_name(rate: float) -> str:
    percentage = int(round(rate * 100))
    return f"work_person_hours_scenario_{percentage}"

