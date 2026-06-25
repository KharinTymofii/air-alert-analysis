# Air Alert Burden Observatory MVP v1

**One-sentence pitch:** This project transforms air raid alert logs into human-centered burden metrics: regional alert-hours, work-hour overlap, school-hour overlap, night-hour overlap, and broad synchronized alert events.

## Problem

Air raid alerts are necessary public-safety signals, but they also create measurable disruption to ordinary life. A single alert can affect sleep, school, work, commuting, services, and planning. Broad or nationwide alerts can synchronize that disruption across much of Ukraine.

This project is retrospective civic-tech analytics. It is **not** a safety tool, **not** a military prediction system, and **not** an assessment of whether any alert should have been issued.

## Main Questions

1. Where in Ukraine is the air-alert burden highest?
2. How much of this burden happens during work hours, school hours, and night hours?
3. How large is the synchronized disruption from broad strategic-alert events?
4. What are the main limitations of the current data and interpretation?

## What The Dashboard Shows

The static HTML dashboard has five sections:

1. **National Overview**: total alert-hours over time, rolling average, alert count, and day/night split.
2. **Regional Burden**: oblast map and ranking by total alert-hours, with alert count kept as frequency context, plus a separate any-raion reconstruction.
3. **Work, School, Night**: one national absolute total for assumed time-window overlaps and regional share table for high-burden oblasts.
4. **Broad Strategic-Alert Events**: detected broad synchronized events, total duration, longest events, and timeline.
5. **Methodology & Limitations**: source, time range, timezone handling, interval logic, assumptions, and caveats.

## Current MVP v1 Scope

MVP v1 uses `data/raw/official_data_en.csv` as the single source for oblast-level retrospective analysis. The main pipeline keeps official rows where `level == "oblast"`. It also builds a separate `level == "raion"` reconstruction that merges raion intervals by parent oblast to estimate hours when at least one raion in the oblast was under alert. Hromada rows remain excluded.

Included:

- alert-hours and alert counts by oblast and day;
- day vs night alert-hours;
- work-hour and school-hour overlap under fixed analytical windows;
- education institution exposure using oblast-level active school counts from EDBO;
- broad strategic-alert event detection using observed region-count coverage;
- any-raion-in-oblast alert-hours as a separate lower-level reconstruction;
- combined oblast + parent-raion reconstruction for the national trend, with overlaps merged before daily aggregation;
- processed CSV outputs and report/dashboard tables;
- validation outputs that flag coverage and long-interval caveats.

Out of scope for v1:

- population, employment, or student denominators;
- person-hour or exact economic-loss estimates;
- claims about exact school closures or lost lessons;
- zonal-dividend analysis;
- hromada burden aggregation;
- forecasting;
- alert-validity classification;
- military attribution without manual public-source annotation;
- safety guidance.

## Key Findings

These preliminary findings come from the current generated outputs covering `2022-03-15` through `2026-06-23`.

- Main oblast-row observed burden is large: `86,394.5` alert-hours across `70,478` merged region-day alert intervals.
- The national overview uses the combined oblast + parent-raion reconstruction to reduce late-period source-level drop-off. This combined series totals `131,290.5` alert-hours after overlap merging.
- Alert burden is highly uneven across oblasts. Donetska oblast has the highest total burden in the current outputs with `12,302.5` alert-hours, followed by Kharkivska, Sumska, Zaporizka, and Dnipropetrovska oblasts.
- Night burden is substantial: `39,563.8` alert-hours occur outside the 06:00-22:00 day window, about `45.8%` of total alert-hours.
- Alerts overlap heavily with normal life windows: `21,039.4` alert-hours overlap with the weekday work window and `15,469.5` alert-hours overlap with the weekday school window.
- Education infrastructure exposure changes the ranking because it scales school-window alert-hours by active school institution rows. Kharkivska oblast has the highest current school-institution exposure with `1,081,550.3` school-institution alert-hours, followed by Dnipropetrovska and Donetska oblasts.
- Broad strategic-alert events are fewer than all regional alerts but create synchronized disruption: `546` detected events total `551.2` hours, with the longest current event lasting `319.5` minutes.

## Methodology

The pipeline:

1. Loads official alert intervals from `data/raw/official_data_en.csv` and keeps rows where `level == "oblast"` for the main metrics.
2. Parses source timestamps as UTC and converts them to `Europe/Kyiv`.
3. Drops intervals with missing starts, missing ends, or end times earlier than starts.
4. Sorts intervals by oblast and start time.
5. Merges overlapping or adjacent intervals within each oblast.
6. Splits merged intervals at local midnight before daily aggregation.
7. Computes alert-hours, alert count, day alert-hours, night alert-hours, work alert-hours, and school alert-hours.
8. Detects broad strategic-alert events when observed region-count coverage is at least `85%` for at least `5` minutes.

Separately, the pipeline loads official rows where `level == "raion"` and groups them by parent `oblast`. Overlapping or adjacent raion intervals within the same oblast are merged before aggregation, so simultaneous alerts in two raions do not double-count time. This metric means "at least one raion in the oblast was under alert"; it does not mean the whole oblast was under alert.

The education exposure layer loads `data/external/education_oblast_denominators.csv`, built from the EDBO open-data export for general secondary education institutions. It computes:

```text
school_institution_alert_hours = school_alert_hours * schools_count
```

This is an infrastructure exposure metric. It estimates how many active school institution rows overlapped with school-window air-alert time. It does not prove that every school stopped instruction, because schools may operate online, hybrid, in shelters, or under different local rules.

Current analytical windows:

- Day: 06:00-22:00 `Europe/Kyiv`.
- Night: outside the day window.
- Work: Monday-Friday 09:00-18:00 `Europe/Kyiv`.
- School: Monday-Friday 08:30-15:00 `Europe/Kyiv`.

## Limitations

- The main MVP v1 findings use official oblast-level rows. Official `raion` rows are included only in a separate any-raion reconstruction.
- The any-raion reconstruction measures partial-oblast exposure and should not be interpreted as full-oblast alert coverage.
- Official `hromada` rows are excluded from the current metrics.
- The official-source output range starts on `2022-03-15`, later than the legacy volunteer file that began on `2022-02-25`.
- The current official oblast-level subset contains many exact duplicate source rows. Interval merging prevents double-counting alert-hours, but the validation report keeps this data-quality fact visible.
- Some very long raw intervals appear in validation outputs and require cautious interpretation.
- Broad strategic-alert events currently use observed region-count coverage, not population coverage.
- No population, employment, pupil, or student denominators are used in the MVP v1 findings.
- Education exposure uses institution counts, not enrolled pupils or attendance data.
- The project does not estimate exact economic losses.
- The project does not provide safety guidance. Official Ukrainian authorities remain the source for real-time safety decisions.

## How To Run Locally

The repository includes the current raw input file at
`data/raw/official_data_en.csv`. From a fresh clone, use Python 3.10 or newer.

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Build all processed outputs and report tables:

```bash
python -m src.build_outputs
```

Build validation and data-quality tables:

```bash
python -m src.audit_outputs
```

Build the static dashboard:

```bash
python -m src.build_static_dashboard
```

Open the generated dashboard:

```text
app/dashboard.html
```

You can open that file directly in a browser; it is a static HTML page and does
not require a web server.

To serve it locally at the expected URL, run this from the repository root:

```bash
python -m http.server 8000
```

Then open:

```text
http://localhost:8000/app/dashboard.html#method
```

Run the test suite:

```bash
pytest
```

Typical full refresh:

```bash
python -m src.build_outputs
python -m src.audit_outputs
python -m src.build_static_dashboard
pytest
```

If a command fails because a processed table is missing, run the full refresh
commands in the order shown above.

Core outputs:

```text
data/processed/region_day_metrics.csv
data/processed/oblast_any_raion_day_metrics.csv
data/processed/combined_oblast_raion_day_metrics.csv
data/processed/education_exposure_region_day.csv
data/processed/broad_alert_events.csv
outputs/tables/national_daily_alert_hours.csv
outputs/tables/national_daily_combined_alert_hours.csv
outputs/tables/top_regions_by_alert_hours.csv
outputs/tables/top_oblasts_by_any_raion_alert_hours.csv
outputs/tables/work_school_night_summary.csv
outputs/tables/education_exposure_summary.csv
outputs/tables/broad_alert_events_summary.csv
```

## Future Work

- Add source-backed population, employment, and student denominators after separate validation.
- Add a focused lower-level official-data methodology for raion and hromada alerts.
- Add public-source annotations for selected broad strategic-alert events.
- Improve geographic boundary support for maps once source consistency is validated.
- Package the dashboard for deployment.
