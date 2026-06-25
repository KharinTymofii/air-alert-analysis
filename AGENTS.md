# AGENTS.md

## Project

This repository contains **Air Alert Burden Observatory MVP v1**, a retrospective civic-tech data science project that estimates the time burden of air raid alerts in Ukraine.

The product uses historical alert intervals to produce transparent metrics such as alert-hours, work-hour overlap, school-hour overlap, night-hour overlap, and broad strategic-alert events.

## Core Principle

This project is **retrospective analytical infrastructure**, not a safety tool and not a military prediction system.

The code must never produce recommendations about whether civilians should ignore or follow official alerts. Official Ukrainian authorities remain the only source for safety decisions.

## MVP v1 Goal

Turn the current analytical MVP into a clean product MVP:

1. Clean processed outputs.
2. A simple static HTML/CSS dashboard with five required sections.
3. A concise README/report with output-backed findings.
4. Clear methodology and limitations.
5. Passing tests.

The final product should answer:

1. Where in Ukraine is the air-alert burden highest?
2. How much burden happens during work hours, school hours, and night hours?
3. How large is the synchronized disruption from broad strategic-alert events?
4. What are the main limitations of the current data and interpretation?

## Current Data Source

MVP v1 uses:

```text
data/raw/official_data_en.csv
```

Document these caveats clearly:

- this is official-source data filtered to oblast-level rows where `level == "oblast"`;
- official `raion` and `hromada` rows are excluded from MVP v1 metrics;
- the official-source output range starts later than the legacy volunteer file;
- the official oblast-level subset may contain exact duplicate source rows, and interval merging must prevent double-counting;
- some very long intervals need cautious interpretation;
- broad events currently use observed region-count coverage, not population coverage.

## What This Project Should Do In v1

Implement and maintain a reproducible Python pipeline that:

1. Loads historical official-source air raid alert data.
2. Normalizes timestamps from UTC to `Europe/Kyiv`.
3. Cleans and validates alert intervals.
4. Merges overlapping or adjacent intervals correctly.
5. Splits intervals crossing midnight before daily aggregation.
6. Aggregates metrics by oblast and day.
7. Calculates day/night, work-hour, and school-hour overlap.
8. Detects broad strategic-alert events using configurable observed region-count coverage thresholds.
9. Produces clean processed CSV files for dashboarding.
10. Builds an interactive static HTML/CSS dashboard.
11. Documents assumptions, limitations, and ethical constraints.

## What This Project Must NOT Do In v1

Do not implement:

- prediction of future air raid alerts;
- "safe / unsafe to go outside" recommendations;
- alert-validity classification;
- military attribution without external public evidence;
- tactical analysis of Russian or Ukrainian military behavior;
- exact GDP-loss or economic-loss claims;
- population denominators;
- employment denominators;
- student denominators;
- person-hour findings;
- population-weighted burden findings;
- zonal-dividend analysis;
- large official-vs-volunteer source comparison;
- deep learning models.

Use terms such as:

- "broad strategic-alert event";
- "nationwide alert event";
- "retrospective burden metric";
- "observed region-count coverage";
- "publicly annotated event" only if manually supported by sources.

Avoid any wording that classifies an alert as invalid, excessive, or safe to disregard.

## Data Assumptions

Historical alert data may contain overlapping intervals, mixed geographic levels, missing end times, duplicate events, inconsistent region names, UTC timestamps, and unusually long intervals.

The pipeline must validate:

- missing start timestamps;
- missing end timestamps;
- end time earlier than start time;
- duplicate intervals;
- overlapping intervals;
- intervals crossing midnight;
- timezone conversion correctness;
- region-name inconsistencies where feasible.

All timestamps should be stored internally as timezone-aware datetimes. For work/school/day/night metrics, use `Europe/Kyiv`.

## Geographic Level

MVP v1 prioritizes oblast-level analysis.

District-level, hromada-level, population-weighted, or zonal analysis is out of scope for v1 unless the product scope is explicitly changed later.

If multiple lower-level alerts ever overlap within the same oblast, do not double-count time in oblast-level burden metrics.

## Interval Logic

Interval merging is critical.

For each oblast:

- sort intervals by start time;
- merge intervals when `next_start <= current_end`;
- split intervals that cross midnight before daily aggregation;
- compute duration only after merging;
- avoid double-counting overlapping intervals.

Tests must cover overlapping intervals, adjacent intervals, nested intervals, and intervals crossing midnight.

## MVP v1 Metrics

Implement and report:

- `alert_hours`
- `alert_count`
- `day_alert_hours`
- `night_alert_hours`
- `work_alert_hours`
- `school_alert_hours`
- `broad_alert_event_duration`
- `broad_alert_event_observed_region_coverage`

Do not present person-hours or exact economic losses in v1.

## Broad Strategic-Alert Detection

Detect broad strategic-alert events by calculating the share of observed regions under alert at each time step.

Default MVP v1 rule:

- event starts when observed region-count coverage is at least 85%;
- event must last at least 5 minutes;
- event ends when observed region-count coverage drops below threshold.

The exact threshold and minimum duration must be configurable.

Do not label these events as MiG-31K events or any other cause unless external public sources are manually attached as annotations.

## Dashboard Requirements

The static HTML/CSS dashboard must have exactly these main sections:

1. National Overview.
2. Regional Burden.
3. Work, School, Night.
4. Broad Strategic-Alert Events.
5. Methodology & Limitations.

The dashboard must clearly display assumptions and caveats.

## Coding Style

Use clear, testable Python code.

Prefer:

- `pandas` for MVP;
- `plotly` for generated interactive figures if useful;
- static HTML/CSS for the app;
- `pytest` for tests.

Keep business logic in `src/`, not inside notebooks.

## Required Tests

Before considering logic-changing tasks complete, add or update tests for:

- timezone conversion;
- interval merging;
- midnight splitting;
- work-hours overlap;
- school-hours overlap;
- broad-alert event detection;
- no double-counting of overlapping intervals.

Documentation-only or dashboard-only changes do not need new tests unless they change processing logic.

## Documentation

Every major metric must have:

- definition;
- formula or plain-language explanation;
- assumptions;
- limitation.

The README must explain that this project is retrospective and does not provide safety guidance.

## Output Files

Core processed outputs:

```text
data/processed/region_day_metrics.csv
data/processed/broad_alert_events.csv
```

Useful report/dashboard tables:

```text
outputs/tables/national_daily_alert_hours.csv
outputs/tables/top_regions_by_alert_hours.csv
outputs/tables/work_school_night_summary.csv
outputs/tables/broad_alert_events_summary.csv
```

Validation outputs may remain in `outputs/tables/`, but they should not be the main product story.

Figures should be written to:

```text
outputs/figures/
```

## Development Workflow

For each coding task:

1. Inspect existing files first.
2. Make a small implementation plan.
3. Modify only relevant files.
4. Add tests when logic changes.
5. Run tests if possible.
6. Summarize what changed and what still needs validation.

Do not silently change project scope.
