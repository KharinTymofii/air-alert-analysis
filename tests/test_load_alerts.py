import pandas as pd
import pytest

from src.load_alerts import (
    load_official_alerts,
    load_volunteer_alerts,
    normalize_official_alerts,
    normalize_volunteer_alerts,
    parse_utc_to_local,
    validate_alert_intervals,
)


def test_parse_utc_to_local_converts_to_kyiv_timezone():
    parsed = parse_utc_to_local(
        pd.Series(["2022-02-25 16:36:22+00:00"]),
        local_timezone="Europe/Kyiv",
    )

    assert str(parsed.dt.tz) == "Europe/Kyiv"
    assert parsed.iloc[0].hour == 18
    assert parsed.iloc[0].minute == 36


def test_normalize_volunteer_alerts_uses_internal_schema():
    raw = pd.DataFrame(
        {
            "region": [" Kyiv City "],
            "started_at": ["2022-02-25 16:36:22+00:00"],
            "finished_at": ["2022-02-25 17:06:22+00:00"],
            "naive": ["True"],
        }
    )

    alerts = normalize_volunteer_alerts(raw)

    assert list(alerts.columns) == [
        "oblast",
        "started_at",
        "finished_at",
        "naive",
        "source",
        "duration_seconds",
    ]
    assert alerts.loc[0, "oblast"] == "Kyiv City"
    assert alerts.loc[0, "source"] == "volunteer"
    assert bool(alerts.loc[0, "naive"]) is True
    assert alerts.loc[0, "duration_seconds"] == 1800


def test_normalize_volunteer_alerts_requires_expected_columns():
    with pytest.raises(ValueError, match="Missing required column"):
        normalize_volunteer_alerts(pd.DataFrame({"region": ["Kyiv City"]}))


def test_normalize_official_alerts_filters_to_oblast_level():
    raw = pd.DataFrame(
        {
            "oblast": [" Kyiv City ", "Kyivska oblast", "Kyivska oblast"],
            "raion": [pd.NA, "Buchanskyi raion", pd.NA],
            "hromada": [pd.NA, pd.NA, "Some hromada"],
            "level": ["oblast", "raion", "hromada"],
            "started_at": [
                "2022-03-15 16:10:00+00:00",
                "2022-03-15 16:20:00+00:00",
                "2022-03-15 16:30:00+00:00",
            ],
            "finished_at": [
                "2022-03-15 16:40:00+00:00",
                "2022-03-15 16:50:00+00:00",
                "2022-03-15 17:00:00+00:00",
            ],
            "source": ["official", "official", "official"],
        }
    )

    alerts = normalize_official_alerts(raw)

    assert list(alerts["oblast"]) == ["Kyiv City"]
    assert list(alerts["source_level"]) == ["oblast"]
    assert alerts.loc[0, "source"] == "official"
    assert alerts.loc[0, "duration_seconds"] == 1800


def test_normalize_official_alerts_can_keep_raion_rows_by_parent_oblast():
    raw = pd.DataFrame(
        {
            "oblast": ["Kyivska oblast", "Kyivska oblast", "Kyiv City"],
            "raion": ["Buchanskyi raion", "Boryspilskyi raion", pd.NA],
            "hromada": [pd.NA, pd.NA, pd.NA],
            "level": ["raion", "raion", "oblast"],
            "started_at": [
                "2022-03-15 16:00:00+00:00",
                "2022-03-15 16:30:00+00:00",
                "2022-03-15 17:00:00+00:00",
            ],
            "finished_at": [
                "2022-03-15 17:00:00+00:00",
                "2022-03-15 17:30:00+00:00",
                "2022-03-15 17:30:00+00:00",
            ],
            "source": ["official", "official", "official"],
        }
    )

    alerts = normalize_official_alerts(raw, geographic_level="raion")

    assert list(alerts["oblast"]) == ["Kyivska oblast", "Kyivska oblast"]
    assert list(alerts["source_level"]) == ["raion", "raion"]


def test_normalize_official_alerts_requires_expected_columns():
    with pytest.raises(ValueError, match="Missing required column"):
        normalize_official_alerts(pd.DataFrame({"oblast": ["Kyiv City"]}))


def test_validate_alert_intervals_counts_ingestion_issues():
    alerts = pd.DataFrame(
        {
            "oblast": ["Kyiv City", "", "Lvivska oblast", "Lvivska oblast"],
            "started_at": pd.to_datetime(
                [
                    "2022-02-25 18:00:00+02:00",
                    "2022-02-25 18:00:00+02:00",
                    "2022-02-25 20:00:00+02:00",
                    "2022-02-25 20:00:00+02:00",
                ],
                utc=True,
            ).tz_convert("Europe/Kyiv"),
            "finished_at": pd.to_datetime(
                [
                    "2022-02-25 17:00:00+02:00",
                    None,
                    "2022-02-25 20:30:00+02:00",
                    "2022-02-25 20:30:00+02:00",
                ],
                utc=True,
            ).tz_convert("Europe/Kyiv"),
        }
    )

    validation = validate_alert_intervals(alerts).set_index("issue")["row_count"]

    assert validation["missing_oblast"] == 1
    assert validation["missing_finished_at"] == 1
    assert validation["end_before_start"] == 1
    assert validation["duplicate_interval"] == 2


def test_load_volunteer_alerts_drops_invalid_rows(tmp_path):
    csv_path = tmp_path / "volunteer.csv"
    csv_path.write_text(
        "\n".join(
            [
                "region,started_at,finished_at,naive",
                "Kyiv City,2022-02-25 16:00:00+00:00,2022-02-25 16:30:00+00:00,False",
                "Lvivska oblast,2022-02-25 17:00:00+00:00,2022-02-25 16:30:00+00:00,False",
            ]
        )
    )

    result = load_volunteer_alerts(csv_path)

    assert len(result.alerts) == 1
    assert result.alerts.loc[0, "oblast"] == "Kyiv City"
    assert result.validation.set_index("issue").loc["end_before_start", "row_count"] == 1


def test_load_official_alerts_drops_invalid_oblast_rows(tmp_path):
    csv_path = tmp_path / "official.csv"
    csv_path.write_text(
        "\n".join(
            [
                "oblast,raion,hromada,level,started_at,finished_at,source",
                "Kyiv City,,,oblast,2022-03-15 16:00:00+00:00,2022-03-15 16:30:00+00:00,official",
                "Lvivska oblast,,,oblast,2022-03-15 17:00:00+00:00,2022-03-15 16:30:00+00:00,official",
                "Kyivska oblast,Buchanskyi raion,,raion,2022-03-15 17:00:00+00:00,2022-03-15 17:30:00+00:00,official",
            ]
        )
    )

    result = load_official_alerts(csv_path)

    assert len(result.alerts) == 1
    assert result.alerts.loc[0, "oblast"] == "Kyiv City"
    assert result.validation.set_index("issue").loc["end_before_start", "row_count"] == 1
