# Air Alert Burden Observatory MVP v1 Product Spec

## 1. What MVP v1 Is

MVP v1 is a retrospective dashboard and short report that turns historical Ukraine air raid alert intervals into human-centered time-burden metrics.

It focuses on clear interpretation, reproducible processed outputs, and visible limitations.

## 2. User-Facing Questions

MVP v1 answers:

1. Where in Ukraine is the air-alert burden highest?
2. How much burden happens during work hours, school hours, and night hours?
3. How large is the synchronized disruption from broad strategic-alert events?
4. What are the main limitations of the current data and interpretation?

## 3. Data Source

MVP v1 uses one source:

```text
data/raw/official_data_en.csv
```

The active MVP v1 source is `data/raw/official_data_en.csv`. The pipeline keeps rows where `level == "oblast"` and excludes official `raion` and `hromada` rows until the project has a separate lower-level spatial methodology.

## 4. Metrics Included

Included metrics:

- `alert_hours`
- `alert_count`
- `day_alert_hours`
- `night_alert_hours`
- `work_alert_hours`
- `school_alert_hours`
- broad strategic-alert event count
- broad strategic-alert event duration
- broad strategic-alert event observed region coverage

No person-hours, population-weighted metrics, employment denominators, student denominators, or exact economic losses are included in MVP v1 findings.

## 5. Dashboard Tabs

The dashboard has exactly these main tabs:

1. **National Overview**
2. **Regional Burden**
3. **Work, School, Night**
4. **Broad Strategic-Alert Events**
5. **Methodology & Limitations**

## 6. Limitations To Show

The dashboard and README must explicitly show:

- current source is official oblast-level data filtered to `level == "oblast"`;
- official `raion` and `hromada` rows are excluded from MVP v1 metrics;
- the official-source output range starts later than the legacy volunteer file;
- the official oblast-level subset contains many exact duplicate source rows, while interval merging prevents alert-hour double-counting;
- some very long intervals need cautious interpretation;
- broad events use observed region-count coverage, not population coverage;
- no population, employment, or student denominators are used yet;
- no exact economic-loss claims are made;
- no safety guidance is provided.

## 7. Explicitly Out Of Scope For v1

MVP v1 does not include:

- population denominators;
- employment denominators;
- student denominators;
- population-weighted burden findings;
- person-hour estimates;
- exact GDP or economic-loss claims;
- zonal-dividend analysis;
- large official-vs-volunteer source comparison;
- forecasting;
- alert-validity classification;
- military attribution without manually attached public-source annotations;
- advice about whether civilians should follow or ignore alerts.

## 8. Done Criteria

MVP v1 is done when:

- `data/processed/region_day_metrics.csv` exists and is current;
- `data/processed/combined_oblast_raion_day_metrics.csv` exists and is current for the national overview reconstruction;
- `data/processed/broad_alert_events.csv` exists and is current;
- report/dashboard tables include national daily, top-region, work/school/night, and broad-event summaries;
- the static HTML dashboard uses the five required sections;
- README reads as a portfolio project and includes 3-5 output-backed findings;
- methodology and limitations are visible in both README and dashboard;
- existing tests pass.
