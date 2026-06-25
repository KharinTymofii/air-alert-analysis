# Data Validation Report

## Dataset Currently Used

- Current MVP pipeline source: `official_data_en.csv`.
- This is the official dataset loaded by `src/load_alerts.py` and filtered to `level == "oblast"`.
- Official `raion` and `hromada` rows are present in `data/raw/official_data_en.csv`, but are excluded from MVP v1 outputs to avoid treating local alerts as full-oblast burden.

## Time Range

- Minimum `started_at`: `2022-03-15 18:10:34+02:00`.
- Maximum `started_at`: `2026-06-23 23:12:29+03:00`.
- Raw row count: `130055`.
- Unique oblast count: `25`.

## Geographic Level

- The reliable MVP geographic level is official oblast/city-region rows from `official_data_en.csv`.
- Current processed outputs should be interpreted as oblast-level analytics.
- District, hromada, zonal, or population-weighted analysis should wait for separate source-backed geography and denominator validation.

## Missing Or Invalid Intervals

- Missing `started_at`: `0`.
- Missing `finished_at`: `0`.
- Invalid intervals where end is earlier than start: `0`.
- Duplicate intervals: `129842`.

## Overcounting Before Interval Merging

- Raw alert-hours before merging: `172601.32`.
- Merged alert-hours after overlap removal: `86394.48`.
- Difference: `86206.84` alert-hours.
- Overall overcount ratio: `1.997828`.
- Values near `1.0` mean the current raw oblast-level feed has little or no overlapping interval overcounting at the oblast level.
- Values materially above `1.0` can reflect exact duplicate source rows or overlapping intervals; processed metrics use merged intervals to avoid alert-hour double-counting.

## Long Raw Intervals To Inspect

- Longest raw interval: `Luhanska oblast` from `2022-03-24 13:28:27+02:00` to `2022-03-28 06:22:00+03:00`.
- Duration: `5273.55` minutes.
- Very long intervals should be manually reviewed before treating person-hour estimates as stable.

## Broad Events Plausibility

- Broad strategic-alert events detected: `546`.
- Longest broad event: `2025-04-24 00:42:27+03:00` to `2025-04-24 06:01:58+03:00`.
- Duration: `319.52` minutes.
- Max region coverage: `0.92`.
- These events are plausible as synchronization/burden events, but they are not cause labels or military attribution.

## Manual Inspection Before Population Denominators

- Review the top rows in `longest_alert_intervals.csv` for unusually long source intervals.
- Review `oblast_coverage_summary.csv` for regions with high overcount ratios or unexpected coverage gaps.
- Review `broad_events_validation.csv` for broad events with long duration or unexpected active-region lists.
- Confirm region names in denominators match the `oblast` values in the current MVP outputs.
- Do not add population, employment, or student denominators until their source year, source URL/citation, and limitations are documented.
