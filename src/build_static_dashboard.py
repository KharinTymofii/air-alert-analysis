from __future__ import annotations

import json
from datetime import date, datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from src.config import PROJECT_ROOT


REGION_DAY_METRICS_PATH = PROJECT_ROOT / "data" / "processed" / "region_day_metrics.csv"
OBLAST_ANY_RAION_DAY_METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "oblast_any_raion_day_metrics.csv"
)
COMBINED_OBLAST_RAION_DAY_METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "combined_oblast_raion_day_metrics.csv"
)
BROAD_ALERT_EVENTS_PATH = PROJECT_ROOT / "data" / "processed" / "broad_alert_events.csv"
TIME_WINDOW_ASSUMPTIONS_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "time_window_assumptions.csv"
)
EDUCATION_EXPOSURE_SUMMARY_PATH = (
    PROJECT_ROOT / "outputs" / "tables" / "education_exposure_summary.csv"
)
STATIC_DASHBOARD_PATH = PROJECT_ROOT / "app" / "dashboard.html"

LOCAL_TIMEZONE = "Europe/Kyiv"
FULL_SCALE_INVASION_START = date(2022, 2, 24)
DATA_SOURCE = "official_data_en.csv; main metrics filtered to level == oblast"
UKRAINE_ADM1_GEOJSON_PATH = (
    PROJECT_ROOT / "data" / "external" / "geoBoundaries-UKR-ADM1_simplified.geojson"
)

SHAPE_NAME_TO_OBLAST = {
    "Cherkasy Oblast": "Cherkaska oblast",
    "Chernihiv Oblast": "Chernihivska oblast",
    "Chernivtsi Oblast": "Chernivetska oblast",
    "Dnipropetrovsk Oblast": "Dnipropetrovska oblast",
    "Donetsk Oblast": "Donetska oblast",
    "Ivano-Frankivsk Oblast": "Ivano-Frankivska oblast",
    "Kharkiv Oblast": "Kharkivska oblast",
    "Kherson Oblast": "Khersonska oblast",
    "Khmelnytskyi Oblast": "Khmelnytska oblast",
    "Kirovohrad Oblast": "Kirovohradska oblast",
    "Kyiv": "Kyiv City",
    "Kyiv Oblast": "Kyivska oblast",
    "Luhansk Oblast": "Luhanska oblast",
    "Lviv Oblast": "Lvivska oblast",
    "Mykolaiv Oblast": "Mykolaivska oblast",
    "Odessa Oblast": "Odeska oblast",
    "Poltava Oblast": "Poltavska oblast",
    "Rivne Oblast": "Rivnenska oblast",
    "Sumy Oblast": "Sumska oblast",
    "Ternopil Oblast": "Ternopilska oblast",
    "Vinnytsia Oblast": "Vinnytska oblast",
    "Volyn Oblast": "Volynska oblast",
    "Zakarpattia Oblast": "Zakarpatska oblast",
    "Zaporizhia Oblast": "Zaporizka oblast",
    "Zhytomyr Oblast": "Zhytomyrska oblast",
}

def main() -> None:
    region_day = pd.read_csv(REGION_DAY_METRICS_PATH, parse_dates=["date"])
    if OBLAST_ANY_RAION_DAY_METRICS_PATH.exists():
        oblast_any_raion_day = pd.read_csv(
            OBLAST_ANY_RAION_DAY_METRICS_PATH, parse_dates=["date"]
        )
    else:
        oblast_any_raion_day = pd.DataFrame()
    if COMBINED_OBLAST_RAION_DAY_METRICS_PATH.exists():
        combined_oblast_raion_day = pd.read_csv(
            COMBINED_OBLAST_RAION_DAY_METRICS_PATH, parse_dates=["date"]
        )
    else:
        combined_oblast_raion_day = region_day
    broad_events = pd.read_csv(BROAD_ALERT_EVENTS_PATH)
    assumptions = pd.read_csv(TIME_WINDOW_ASSUMPTIONS_PATH)
    education_exposure = pd.read_csv(EDUCATION_EXPOSURE_SUMMARY_PATH)
    ukraine_adm1 = json.loads(UKRAINE_ADM1_GEOJSON_PATH.read_text(encoding="utf-8"))

    html = build_dashboard_html(
        region_day,
        oblast_any_raion_day,
        combined_oblast_raion_day,
        broad_events,
        assumptions,
        education_exposure,
        ukraine_adm1,
    )
    STATIC_DASHBOARD_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote {STATIC_DASHBOARD_PATH}")


def build_dashboard_html(
    region_day: pd.DataFrame,
    oblast_any_raion_day: pd.DataFrame,
    combined_oblast_raion_day: pd.DataFrame,
    broad_events: pd.DataFrame,
    assumptions: pd.DataFrame,
    education_exposure: pd.DataFrame,
    ukraine_adm1: dict,
) -> str:
    regional = summarize_regions(region_day)
    raion_regional = summarize_regions(oblast_any_raion_day) if not oblast_any_raion_day.empty else pd.DataFrame()
    daily = summarize_daily(combined_oblast_raion_day)
    windows = summarize_windows(region_day)
    top_region = regional.iloc[0]
    total_alert_hours = combined_oblast_raion_day["alert_hours"].sum()
    night_share = (
        combined_oblast_raion_day["night_alert_hours"].sum() / total_alert_hours
    )
    broad_duration_hours = broad_events["duration_minutes"].sum() / 60
    date_range = f"{region_day['date'].min().date()} to {region_day['date'].max().date()}"
    war_days = war_day_count()
    raion_note = any_raion_note(raion_regional)
    raion_panel = any_raion_panel(regional, raion_regional)
    education_panel_html = education_exposure_panel(education_exposure)
    top_education = education_exposure.iloc[0]

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Air Alert Burden Observatory MVP v1</title>
  <style>{stylesheet()}</style>
</head>
<body>
  <header class="hero" id="top">
    <nav class="topline" aria-label="Dashboard sections">
      <a href="#national">National</a>
      <a href="#regional">Regional</a>
      <a href="#life">Work / School / Night</a>
      <a href="#broad">Broad Events</a>
      <a href="#method">Methodology</a>
    </nav>
    <p class="eyebrow">Day {war_days:,} of Russia's full-scale invasion · since 24 Feb 2022</p>
    <p class="eyebrow">Retrospective civic-tech analytics · MVP v1</p>
    <h1>Air Alert Burden Observatory</h1>
    <p class="pitch">
      This dashboard transforms Ukraine air raid alert logs into human-centered
      burden metrics: regional alert-hours, work and school overlap, night burden,
      and broad strategic-alert events.
    </p>
    <div class="kpi-grid" aria-label="Headline metrics">
      {kpi_card("Total alert-hours", f"{fmt(total_alert_hours)} h", "Combined oblast + merged raion time")}
      {kpi_card("Highest-burden oblast", escape(str(top_region["oblast"])), f'{fmt(top_region["alert_hours"])} alert-hours')}
      {kpi_card("Night share", pct(night_share), "Outside 06:00-22:00 Kyiv time")}
      {kpi_card("Education exposure", f"{fmt(float(top_education['school_institution_alert_hours']))} h", f'{escape(str(top_education["oblast"]))} school-institution hours')}
      {kpi_card("Broad events", f"{len(broad_events):,}", f"{fmt(broad_duration_hours)} synchronized hours")}
    </div>
    <p class="source">Current source: {DATA_SOURCE}. This is not a safety tool and not a prediction system.</p>
  </header>

  <main>
    <section class="section" id="national">
      <div class="section-head">
        <p class="question">How has national alert burden changed over time?</p>
        <p class="answer">The national trend uses official oblast rows plus official raion rows mapped to parent oblasts, with overlaps merged before aggregation. 2026 is partial because the current official-source extract ends in June.</p>
      </div>
      <div class="panel chart-panel">
        {daily_chart_svg(daily)}
      </div>
      <div class="two-col">
        <div class="panel">
          <h2>Day vs night</h2>
          {window_split_bars(summarize_windows(combined_oblast_raion_day))}
        </div>
        <div class="panel">
          <h2>Highest-burden days</h2>
          {table_html(daily.sort_values("alert_hours", ascending=False).head(7), ["date", "alert_hours", "alert_count"])}
        </div>
      </div>
    </section>

    <section class="section" id="regional">
      <div class="section-head">
        <p class="question">Where in Ukraine is the air-alert burden highest?</p>
        <p class="answer">The map colors oblasts by merged alert-hours, the primary MVP v1 burden metric. Popups also show alert count for frequency context.</p>
      </div>
      <div class="map-rank">
        <div class="panel map-panel">
          {choropleth_map_svg(regional, ukraine_adm1)}
          <p class="soft-note">Boundary geometry is bundled from geoBoundaries ADM1. Color shows merged alert-hours from the current MVP output.</p>
        </div>
        <div class="panel">
          <h2>Top oblasts by alert-hours</h2>
          {rank_bars(regional.sort_values("alert_hours", ascending=False).head(10), "alert_hours")}
        </div>
      </div>
      {raion_panel}
      <p class="caveat">Main regional metrics use official rows where level == oblast. Separately, raion rows are merged by parent oblast to measure hours when at least one raion in the oblast was under alert; overlapping raion intervals are not double-counted. Hromada rows remain excluded.</p>
      <p class="soft-note">The national overview uses a combined oblast/raion reconstruction to reduce late-period source-level drop-off: official oblast rows and parent-oblast raion rows are merged together by time before day-level aggregation.</p>
      {raion_note}
    </section>

    <section class="section" id="life">
      <div class="section-head">
        <p class="question">How much alert time overlaps work, school, and night hours?</p>
        <p class="answer">These are time-window overlaps only. MVP v1 does not calculate person-hours or economic losses.</p>
      </div>
      <div class="two-col">
        <div class="panel">
          <h2>National life-window totals</h2>
          <p class="panel-copy">
            One absolute total view: merged oblast-level alert-hours overlapping each
            analytical time window.
          </p>
          {life_window_bars(windows)}
        </div>
        <div class="panel">
          <h2>Regional burden shares</h2>
          <p class="panel-copy">
            Shares avoid repeating the same regional ranking as total alert-hours and
            show how each high-burden oblast's alert time is distributed.
          </p>
          {table_html(
              regional.sort_values("alert_hours", ascending=False).head(10),
              [
                  "oblast",
                  "alert_hours",
                  "work_share_of_alert_hours",
                  "school_share_of_alert_hours",
                  "night_share_of_alert_hours",
              ],
          )}
        </div>
      </div>
      {education_panel_html}
      <p class="soft-note">{assumption_sentence(assumptions)}</p>
    </section>

    <section class="section" id="broad">
      <div class="section-head">
        <p class="question">How large is synchronized broad-alert disruption?</p>
        <p class="answer">Broad strategic-alert events are periods when at least 85% of observed regions are simultaneously under alert for at least 5 minutes.</p>
      </div>
      <div class="two-col">
        <div class="panel">
          <h2>Broad-event duration over time</h2>
          {broad_events_svg(broad_events)}
        </div>
        <div class="panel">
          <h2>Longest broad events</h2>
          {table_html(broad_events.sort_values("duration_minutes", ascending=False).head(7), ["started_at", "duration_minutes", "max_region_coverage"])}
        </div>
      </div>
      <p class="caveat">Events use observed region-count coverage, not population coverage, and are not attributed to any military cause without manual public-source annotation.</p>
    </section>

    <section class="section" id="method">
      <div class="section-head">
        <p class="question">What does this MVP measure, and what does it not claim?</p>
        <p class="answer">It is retrospective civic-tech analytics built from official oblast-level alert rows.</p>
      </div>
      <div class="method-grid">
        <div class="panel">
          <h2>Pipeline</h2>
          <ol>
            <li>Load official alert intervals and keep rows where level == oblast for main metrics.</li>
            <li>Parse timestamps as UTC and convert to {LOCAL_TIMEZONE}.</li>
            <li>Drop invalid intervals.</li>
            <li>Merge overlapping or adjacent intervals within each oblast.</li>
            <li>Split intervals at local midnight before daily aggregation.</li>
            <li>Detect broad strategic-alert events by observed region coverage.</li>
            <li>Separately merge level == raion rows by parent oblast for any-raion alert-hours.</li>
            <li>For the national overview only, combine oblast rows with parent-oblast raion rows and merge overlaps before daily aggregation.</li>
            <li>Join EDBO active school institution counts by oblast for education infrastructure exposure.</li>
          </ol>
        </div>
        <div class="panel">
          <h2>Limits</h2>
          <ul>
            <li>Main findings use official oblast-level rows; output range: {date_range}.</li>
            <li>Raion reconstruction is an any-raion-in-oblast metric, not whole-oblast coverage.</li>
            <li>Official hromada rows are excluded from current metrics.</li>
            <li>Some very long intervals need cautious interpretation.</li>
            <li>Education exposure uses institution counts, not pupil counts, attendance data, or proof of closure.</li>
            <li>No exact economic loss, forecasting, safety guidance, or alert-validity classification.</li>
          </ul>
        </div>
      </div>
    </section>
  </main>
</body>
</html>
"""


def summarize_regions(region_day: pd.DataFrame) -> pd.DataFrame:
    regional = (
        region_day.groupby("oblast", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            alert_count=("alert_count", "sum"),
            day_alert_hours=("day_alert_hours", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
            work_alert_hours=("work_alert_hours", "sum"),
            school_alert_hours=("school_alert_hours", "sum"),
        )
        .sort_values("alert_hours", ascending=False)
        .reset_index(drop=True)
    )
    days = max((region_day["date"].max() - region_day["date"].min()).days + 1, 1)
    regional["avg_alert_hours_per_day"] = regional["alert_hours"] / days
    regional["work_share_of_alert_hours"] = (
        regional["work_alert_hours"] / regional["alert_hours"]
    )
    regional["school_share_of_alert_hours"] = (
        regional["school_alert_hours"] / regional["alert_hours"]
    )
    regional["night_share_of_alert_hours"] = (
        regional["night_alert_hours"] / regional["alert_hours"]
    )
    return regional


def war_day_count(today: date | None = None) -> int:
    if today is None:
        today = datetime.now(ZoneInfo(LOCAL_TIMEZONE)).date()
    return (today - FULL_SCALE_INVASION_START).days + 1


def any_raion_note(raion_regional: pd.DataFrame) -> str:
    if raion_regional.empty:
        return ""

    top = raion_regional.iloc[0]
    return f"""
      <p class="soft-note">
        Any-raion reconstruction: {fmt(float(raion_regional["alert_hours"].sum()))}
        alert-hours across {len(raion_regional):,} parent oblasts. Highest current total:
        {escape(str(top["oblast"]))} with {fmt(float(top["alert_hours"]))} alert-hours.
      </p>
    """


def any_raion_panel(regional: pd.DataFrame, raion_regional: pd.DataFrame) -> str:
    if raion_regional.empty:
        return ""

    comparison = regional.loc[:, ["oblast", "alert_hours", "alert_count"]].merge(
        raion_regional.loc[:, ["oblast", "alert_hours", "alert_count"]],
        on="oblast",
        how="outer",
        suffixes=("_oblast_rows", "_any_raion"),
    ).fillna(0)
    comparison["any_raion_minus_oblast_row_hours"] = (
        comparison["alert_hours_any_raion"] - comparison["alert_hours_oblast_rows"]
    )
    comparison = comparison.sort_values("alert_hours_any_raion", ascending=False)

    return f"""
      <div class="two-col raion-panel">
        <div class="panel">
          <h2>Any-raion alert-hours</h2>
          <p class="panel-copy">
            Hours when at least one raion in the parent oblast was under alert.
            Simultaneous raion intervals are merged before aggregation.
          </p>
          {rank_bars(raion_regional.head(10), "alert_hours")}
        </div>
        <div class="panel">
          <h2>Oblast rows vs merged raion rows</h2>
          {table_html(
              comparison.head(10),
              [
                  "oblast",
                  "alert_hours_oblast_rows",
                  "alert_hours_any_raion",
                  "any_raion_minus_oblast_row_hours",
              ],
          )}
        </div>
      </div>
    """


def summarize_daily(region_day: pd.DataFrame) -> pd.DataFrame:
    daily = (
        region_day.groupby("date", as_index=False)
        .agg(
            alert_hours=("alert_hours", "sum"),
            alert_count=("alert_count", "sum"),
            night_alert_hours=("night_alert_hours", "sum"),
        )
        .sort_values("date")
    )
    daily["rolling_alert_hours"] = daily["alert_hours"].rolling(7, min_periods=1).mean()
    return daily


def summarize_windows(region_day: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"window": "Day", "alert_hours": region_day["day_alert_hours"].sum()},
            {"window": "Night", "alert_hours": region_day["night_alert_hours"].sum()},
            {"window": "Work", "alert_hours": region_day["work_alert_hours"].sum()},
            {"window": "School", "alert_hours": region_day["school_alert_hours"].sum()},
        ]
    )


def kpi_card(label: str, value: str, help_text: str) -> str:
    return f"""
    <article class="kpi-card">
      <div class="kpi-label">{label}</div>
      <div class="kpi-value">{value}</div>
      <div class="kpi-help">{help_text}</div>
    </article>
    """


def daily_chart_svg(daily: pd.DataFrame) -> str:
    daily = daily.copy()
    daily["date"] = pd.to_datetime(daily["date"])
    daily["year"] = daily["date"].dt.year
    daily["day_of_year"] = daily["date"].dt.dayofyear
    records = []
    for row in daily.itertuples(index=False):
        records.append(
            {
                "date": row.date.strftime("%Y-%m-%d"),
                "year": int(row.year),
                "dayOfYear": int(row.day_of_year),
                "alertHours": round(float(row.alert_hours), 6),
                "averageHours": round(float(row.rolling_alert_hours), 6),
                "alertCount": int(row.alert_count),
            }
        )
    data_json = json.dumps(records)
    return f"""
    <div class="year-trend">
      <div class="trend-toolbar">
        <label class="select-label" for="national-year-select">Year</label>
        <select id="national-year-select" class="year-select" aria-label="Select year"></select>
        <fieldset class="trend-toggle" aria-label="National trend metric">
          <label><input type="radio" name="national-trend-mode" value="alertHours" checked> Daily</label>
          <label><input type="radio" name="national-trend-mode" value="averageHours"> 7-day average</label>
        </fieldset>
      </div>
      <div class="interactive-chart-shell">
        <svg id="national-year-chart" class="interactive-year-chart" viewBox="0 0 980 430" role="img" aria-label="National alert-hours by selected year"></svg>
        <div id="national-chart-tooltip" class="chart-tooltip" hidden></div>
      </div>
      <p class="soft-note">This trend uses a combined official reconstruction: oblast-level rows and raion rows mapped to parent oblasts are merged before aggregation, so overlapping oblast and raion intervals do not double-count alert time.</p>
      <script type="application/json" id="national-daily-data">{data_json}</script>
      <script>{national_daily_chart_script()}</script>
    </div>
    """


def national_daily_chart_script() -> str:
    return r"""
(() => {
  const dataNode = document.getElementById("national-daily-data");
  const svg = document.getElementById("national-year-chart");
  const tooltip = document.getElementById("national-chart-tooltip");
  const select = document.getElementById("national-year-select");
  if (!dataNode || !svg || !tooltip || !select) return;

  const data = JSON.parse(dataNode.textContent);
  const years = [...new Set(data.map((row) => row.year))].sort((a, b) => a - b);
  select.innerHTML = years.map((year) => `<option value="${year}">${year}${year === 2026 ? " (partial)" : ""}</option>`).join("");
  select.value = String(years[years.length - 1]);

  const width = 980;
  const height = 430;
  const margin = { top: 34, right: 34, bottom: 54, left: 76 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const monthTicks = [
    { day: 1, label: "Jan" },
    { day: 32, label: "Feb" },
    { day: 60, label: "Mar" },
    { day: 91, label: "Apr" },
    { day: 121, label: "May" },
    { day: 152, label: "Jun" },
    { day: 182, label: "Jul" },
    { day: 213, label: "Aug" },
    { day: 244, label: "Sep" },
    { day: 274, label: "Oct" },
    { day: 305, label: "Nov" },
    { day: 335, label: "Dec" },
  ];

  const svgEl = (name, attrs = {}) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    return node;
  };
  const x = (day) => margin.left + ((day - 1) / 365) * plotWidth;
  const y = (value, maxValue) => margin.top + plotHeight - (value / maxValue) * plotHeight;
  const fmt = (value) => Number(value).toLocaleString(undefined, { maximumFractionDigits: 1 });
  const activeMetric = () => document.querySelector('input[name="national-trend-mode"]:checked')?.value || "alertHours";
  const metricLabel = (metric) => metric === "alertHours" ? "Daily alert-hours" : "7-day average";

  function render() {
    const year = Number(select.value);
    const metric = activeMetric();
    const rows = data.filter((row) => row.year === year);
    const maxValue = Math.max(1, ...rows.map((row) => row[metric])) * 1.08;
    const yTicks = Array.from({ length: 5 }, (_, index) => (maxValue / 4) * index);
    const stroke = metric === "alertHours" ? "#29413a" : "#a23d22";

    svg.replaceChildren();
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width, height, rx: 10, fill: "#fffdfa" }));

    yTicks.forEach((tick) => {
      const yy = y(tick, maxValue);
      svg.appendChild(svgEl("line", { x1: margin.left, y1: yy, x2: width - margin.right, y2: yy, class: "chart-grid" }));
      const label = svgEl("text", { x: margin.left - 12, y: yy + 4, "text-anchor": "end", class: "axis-label" });
      label.textContent = `${fmt(tick)} h`;
      svg.appendChild(label);
    });

    monthTicks.forEach((tick) => {
      const xx = x(tick.day);
      svg.appendChild(svgEl("line", { x1: xx, y1: margin.top, x2: xx, y2: height - margin.bottom, class: "chart-grid chart-grid-vertical" }));
      const label = svgEl("text", { x: xx, y: height - 18, "text-anchor": "middle", class: "axis-label" });
      label.textContent = tick.label;
      svg.appendChild(label);
    });

    svg.appendChild(svgEl("line", { x1: margin.left, y1: height - margin.bottom, x2: width - margin.right, y2: height - margin.bottom, class: "chart-axis" }));
    svg.appendChild(svgEl("line", { x1: margin.left, y1: margin.top, x2: margin.left, y2: height - margin.bottom, class: "chart-axis" }));

    const path = rows.map((row, index) => `${index === 0 ? "M" : "L"} ${x(row.dayOfYear).toFixed(2)} ${y(row[metric], maxValue).toFixed(2)}`).join(" ");
    svg.appendChild(svgEl("path", { d: path, fill: "none", stroke, "stroke-width": 2.6, "stroke-linejoin": "round", "stroke-linecap": "round" }));

    const hitLayer = svgEl("rect", {
      x: margin.left,
      y: margin.top,
      width: plotWidth,
      height: plotHeight,
      fill: "transparent",
      class: "chart-hit-layer",
    });
    const focusLine = svgEl("line", { y1: margin.top, y2: height - margin.bottom, class: "focus-line", visibility: "hidden" });
    const focusDot = svgEl("circle", { r: 5, fill: stroke, stroke: "#fffdfa", "stroke-width": 3, visibility: "hidden" });
    svg.appendChild(focusLine);
    svg.appendChild(focusDot);
    svg.appendChild(hitLayer);

    function move(event) {
      const point = svg.createSVGPoint();
      point.x = event.clientX;
      point.y = event.clientY;
      const cursor = point.matrixTransform(svg.getScreenCTM().inverse());
      const clampedDay = Math.max(1, Math.min(366, Math.round(((cursor.x - margin.left) / plotWidth) * 365 + 1)));
      const nearest = rows.reduce((best, row) => (
        Math.abs(row.dayOfYear - clampedDay) < Math.abs(best.dayOfYear - clampedDay) ? row : best
      ), rows[0]);
      const xx = x(nearest.dayOfYear);
      const yy = y(nearest[metric], maxValue);
      focusLine.setAttribute("x1", xx);
      focusLine.setAttribute("x2", xx);
      focusLine.setAttribute("visibility", "visible");
      focusDot.setAttribute("cx", xx);
      focusDot.setAttribute("cy", yy);
      focusDot.setAttribute("visibility", "visible");
      tooltip.hidden = false;
      tooltip.innerHTML = `<strong>${nearest.date}</strong><span>${metricLabel(metric)}: ${fmt(nearest[metric])} h</span><span>Alert count: ${nearest.alertCount.toLocaleString()}</span>`;
      const bounds = svg.getBoundingClientRect();
      tooltip.style.left = `${Math.min(bounds.width - 210, Math.max(12, event.clientX - bounds.left + 16))}px`;
      tooltip.style.top = `${Math.max(12, event.clientY - bounds.top - 76)}px`;
    }

    hitLayer.addEventListener("mousemove", move);
    hitLayer.addEventListener("mouseleave", () => {
      focusLine.setAttribute("visibility", "hidden");
      focusDot.setAttribute("visibility", "hidden");
      tooltip.hidden = true;
    });
  }

  select.addEventListener("change", render);
  document.querySelectorAll('input[name="national-trend-mode"]').forEach((input) => input.addEventListener("change", render));
  render();
})();
"""


def window_split_bars(windows: pd.DataFrame) -> str:
    split = windows.loc[windows["window"].isin(["Day", "Night"])]
    return horizontal_bars(split, "window", "alert_hours", {"Day": "#45675d", "Night": "#a23d22"})


def life_window_bars(windows: pd.DataFrame) -> str:
    life = windows.loc[windows["window"].isin(["Work", "School", "Night"])]
    colors = {"Work": "#29413a", "School": "#2f5f73", "Night": "#a23d22"}
    return horizontal_bars(life, "window", "alert_hours", colors)


def education_exposure_panel(education_exposure: pd.DataFrame) -> str:
    if education_exposure.empty:
        return """
        <div class="panel education-panel">
          <h2>Education infrastructure exposure</h2>
          <p class="panel-copy">Education denominator outputs are not available.</p>
        </div>
        """

    top_exposure = education_exposure.sort_values(
        "school_institution_alert_hours", ascending=False
    ).head(10)
    top_school_windows = education_exposure.sort_values(
        "total_school_alert_hours", ascending=False
    ).head(10)
    active_schools = int(education_exposure["schools_count"].sum())
    highest = top_exposure.iloc[0]

    return f"""
      <div class="education-panel">
        <div class="section-head compact-head">
          <p class="question">Education infrastructure exposure</p>
          <p class="answer">
            School-institution alert-hours multiply school-window alert time by active
            general-secondary institution rows from EDBO. This measures infrastructure
            exposure, not lost lessons or confirmed closures.
          </p>
        </div>
        <div class="education-ledger">
          <div class="panel exposure-ledger">
            <h2>Top school-institution exposure</h2>
            <div class="exposure-stamp">
              <span>{escape(str(highest["oblast"]))}</span>
              <strong>{fmt(float(highest["school_institution_alert_hours"]))} h</strong>
            </div>
            {rank_bars(top_exposure, "school_institution_alert_hours")}
          </div>
          <div class="panel">
            <h2>Exposure table</h2>
            {table_html(
                top_exposure,
                [
                    "oblast",
                    "total_school_alert_hours",
                    "schools_count",
                    "school_institution_alert_hours",
                ],
            )}
          </div>
        </div>
        <div class="two-col education-detail">
          <div class="panel">
            <h2>School-window alert-hours only</h2>
            {rank_bars(top_school_windows, "total_school_alert_hours")}
          </div>
          <div class="panel">
            <h2>Source and interpretation</h2>
            <p class="panel-copy">
              Current denominator table covers {len(education_exposure):,} regions and
              {active_schools:,} active school institution rows. Source:
              EDBO Registry general secondary education institutions export, 2026.
            </p>
            <p class="caveat">
              This layer does not use pupil counts, attendance data, school schedules by
              institution, or evidence that instruction stopped during each alert.
            </p>
          </div>
        </div>
      </div>
    """


def rank_bars(data: pd.DataFrame, value_column: str) -> str:
    return horizontal_bars(data, "oblast", value_column, {})


def choropleth_map_svg(regional: pd.DataFrame, geojson: dict) -> str:
    width, height = 720, 520
    margin = 18
    features = geojson["features"]
    bounds = geojson_bounds(features)
    min_lon, min_lat, max_lon, max_lat = bounds
    lon_span = max_lon - min_lon
    lat_span = max_lat - min_lat
    scale = min((width - margin * 2) / lon_span, (height - margin * 2) / lat_span)
    map_width = lon_span * scale
    map_height = lat_span * scale
    offset_x = (width - map_width) / 2
    offset_y = (height - map_height) / 2

    metrics = regional.set_index("oblast").to_dict("index")
    max_hours = max(float(regional["alert_hours"].max()), 1.0)
    paths = []

    for feature in features:
        shape_name = feature["properties"].get("shapeName", "Region")
        oblast = SHAPE_NAME_TO_OBLAST.get(shape_name)
        metric = metrics.get(oblast) if oblast else None
        alert_hours = float(metric["alert_hours"]) if metric else 0.0
        fill = alert_hours_color(alert_hours, max_hours)
        opacity = "0.88" if metric else "0.34"
        title = (
            f"{oblast}: {alert_hours:,.1f} alert-hours; "
            f"{int(metric['alert_count']):,} alerts"
            if metric
            else f"{shape_name}: no MVP v1 alert data"
        )
        path = feature_to_svg_path(
            feature,
            min_lon=min_lon,
            max_lat=max_lat,
            scale=scale,
            offset_x=offset_x,
            offset_y=offset_y,
        )
        paths.append(
            f"""
            <path class="ua-region" d="{path}" fill="{fill}" fill-opacity="{opacity}" tabindex="0">
              <title>{escape(title)}</title>
            </path>
            """
        )

    return f"""
    <svg class="ua-map" viewBox="0 0 {width} {height}" role="img" aria-label="Ukraine oblast choropleth map by alert-hours">
      <rect x="0" y="0" width="{width}" height="{height}" rx="18" fill="#eef3ef"/>
      {"".join(paths)}
    </svg>
    <div class="map-legend">
      <span><i class="legend-swatch low"></i> lower alert-hours</span>
      <span><i class="legend-swatch mid"></i> medium</span>
      <span><i class="legend-swatch high"></i> higher alert-hours</span>
      <span><i class="legend-swatch none"></i> no MVP data</span>
    </div>
    """


def geojson_bounds(features: list[dict]) -> tuple[float, float, float, float]:
    longitudes = []
    latitudes = []
    for feature in features:
        for lon, lat in iter_positions(feature["geometry"]):
            longitudes.append(lon)
            latitudes.append(lat)
    return min(longitudes), min(latitudes), max(longitudes), max(latitudes)


def feature_to_svg_path(
    feature: dict,
    *,
    min_lon: float,
    max_lat: float,
    scale: float,
    offset_x: float,
    offset_y: float,
) -> str:
    geometry = feature["geometry"]
    polygons = (
        geometry["coordinates"]
        if geometry["type"] == "MultiPolygon"
        else [geometry["coordinates"]]
    )
    path_parts = []
    for polygon in polygons:
        for ring in polygon:
            commands = []
            for index, (lon, lat) in enumerate(ring):
                x = offset_x + (lon - min_lon) * scale
                y = offset_y + (max_lat - lat) * scale
                command = "M" if index == 0 else "L"
                commands.append(f"{command}{x:.2f},{y:.2f}")
            commands.append("Z")
            path_parts.append(" ".join(commands))
    return " ".join(path_parts)


def iter_positions(geometry: dict):
    if geometry["type"] == "Polygon":
        for ring in geometry["coordinates"]:
            yield from ring
        return
    if geometry["type"] == "MultiPolygon":
        for polygon in geometry["coordinates"]:
            for ring in polygon:
                yield from ring


def alert_hours_color(alert_hours: float, max_hours: float) -> str:
    if alert_hours <= 0:
        return "#d7d0c1"
    value = min(alert_hours / max_hours, 1.0)
    if value > 0.82:
        return "#7f2416"
    if value > 0.62:
        return "#a23d22"
    if value > 0.42:
        return "#c1643c"
    if value > 0.24:
        return "#d98b62"
    return "#edc7a5"


def horizontal_bars(
    data: pd.DataFrame,
    label_column: str,
    value_column: str,
    colors: dict[str, str],
) -> str:
    max_value = max(float(data[value_column].max()), 1.0)
    rows = []
    for row in data.itertuples(index=False):
        label = str(getattr(row, label_column))
        value = float(getattr(row, value_column))
        width = max((value / max_value) * 100, 1.5)
        color = colors.get(label, "#29413a")
        rows.append(
            f"""
            <div class="bar-row">
              <div class="bar-label">{escape(label)}</div>
              <div class="bar-track"><div class="bar-fill" style="width:{width:.2f}%; background:{color};"></div></div>
              <div class="bar-value">{fmt(value)}</div>
            </div>
            """
        )
    return f'<div class="bars">{"".join(rows)}</div>'


def broad_events_svg(events: pd.DataFrame) -> str:
    if events.empty:
        return "<p>No broad strategic-alert events detected.</p>"
    data = events.copy()
    data["started_at"] = pd.to_datetime(data["started_at"], utc=True).dt.tz_convert(
        LOCAL_TIMEZONE
    )
    data["month"] = data["started_at"].dt.tz_localize(None).dt.to_period("M").astype(str)
    monthly = data.groupby("month", as_index=False).agg(
        duration_hours=("duration_minutes", lambda values: values.sum() / 60)
    )
    return vertical_svg_bars(monthly, "month", "duration_hours", "#a23d22")


def vertical_svg_bars(data: pd.DataFrame, label_column: str, value_column: str, color: str) -> str:
    width, height = 760, 300
    left, right, top, bottom = 42, 16, 16, 52
    plot_w, plot_h = width - left - right, height - top - bottom
    max_value = max(float(data[value_column].max()), 1.0)
    bar_w = plot_w / max(len(data), 1)
    bars = []
    for index, row in enumerate(data.itertuples(index=False)):
        value = float(getattr(row, value_column))
        label = str(getattr(row, label_column))
        x = left + index * bar_w + 1
        h = (value / max_value) * plot_h
        y = top + plot_h - h
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(bar_w - 2, 1):.1f}" height="{h:.1f}" fill="{color}"><title>{escape(label)}: {fmt(value)} h</title></rect>'
        )
    return f"""
    <svg class="line-chart" viewBox="0 0 {width} {height}" role="img" aria-label="Monthly broad-event hours">
      <rect x="0" y="0" width="{width}" height="{height}" rx="10" fill="#ffffff"/>
      <line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="#c9d2cc"/>
      <line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#c9d2cc"/>
      <text x="{left}" y="14" class="axis-label">{fmt(max_value)} h</text>
      {"".join(bars)}
    </svg>
    """


def table_html(data: pd.DataFrame, columns: list[str]) -> str:
    header = "".join(f"<th>{escape(label_column(column))}</th>" for column in columns)
    body_rows = []
    for row in data.loc[:, columns].itertuples(index=False):
        cells = []
        for value in row:
            if isinstance(value, float):
                column = columns[len(cells)]
                display = pct(value) if "share" in column else fmt(value)
            else:
                display = escape(str(value))
            cells.append(f"<td>{display}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def label_column(column: str) -> str:
    labels = {
        "oblast": "Oblast",
        "date": "Date",
        "started_at": "Started at",
        "alert_hours": "Alert-hours",
        "alert_count": "Alert count",
        "total_school_alert_hours": "School-window hours",
        "schools_count": "Schools",
        "school_institution_alert_hours": "School-institution hours",
        "work_share_of_alert_hours": "Work share",
        "school_share_of_alert_hours": "School share",
        "night_share_of_alert_hours": "Night share",
        "duration_minutes": "Duration, min",
        "max_region_coverage": "Max coverage",
        "alert_hours_oblast_rows": "Oblast-row hours",
        "alert_hours_any_raion": "Any-raion hours",
        "any_raion_minus_oblast_row_hours": "Any-raion minus oblast",
    }
    return labels.get(column, column.replace("_", " ").title())


def assumption_sentence(assumptions: pd.DataFrame) -> str:
    lookup = assumptions.set_index("metric")["assumption"].to_dict()
    return (
        "Assumed windows: work "
        f"{lookup.get('work_alert_hours', 'not available')}; school "
        f"{lookup.get('school_alert_hours', 'not available')}; night "
        f"{lookup.get('night_alert_hours', 'not available')}."
    )


def fmt(value: float) -> str:
    return f"{value:,.1f}"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def stylesheet() -> str:
    return """
    :root {
      --paper: #f7f4ec;
      --ink: #20231f;
      --muted: #687168;
      --line: #d7d0c1;
      --panel: #fffdfa;
      --deep: #29413a;
      --copper: #a23d22;
      --blue: #2f5f73;
      --soft: #eef3ef;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      background:
        linear-gradient(90deg, rgba(32,35,31,.04) 1px, transparent 1px),
        linear-gradient(0deg, rgba(32,35,31,.04) 1px, transparent 1px),
        var(--paper);
      background-size: 28px 28px;
      color: var(--ink);
      font-family: Charter, Georgia, 'Times New Roman', serif;
      line-height: 1.45;
    }
    .hero, main {
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
    }
    .hero {
      min-height: 92vh;
      padding: 28px 0 42px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      border-bottom: 1px solid var(--line);
    }
    .topline {
      position: fixed;
      top: 12px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 10;
      display: flex;
      gap: 6px;
      padding: 7px;
      background: rgba(255,253,250,.86);
      border: 1px solid var(--line);
      backdrop-filter: blur(12px);
    }
    .topline a {
      color: var(--deep);
      text-decoration: none;
      font: 700 12px ui-sans-serif, system-ui, sans-serif;
      padding: 8px 10px;
    }
    .topline a:hover { background: var(--soft); }
    .eyebrow {
      color: var(--copper);
      font: 800 12px ui-sans-serif, system-ui, sans-serif;
      letter-spacing: .11em;
      text-transform: uppercase;
      margin: 52px 0 8px;
    }
    h1 {
      font-size: clamp(46px, 7vw, 94px);
      line-height: .92;
      letter-spacing: 0;
      max-width: 880px;
      margin: 0;
    }
    .pitch {
      max-width: 790px;
      color: var(--deep);
      font-size: clamp(19px, 2.2vw, 29px);
      line-height: 1.18;
      margin: 24px 0 0;
    }
    .source {
      max-width: 760px;
      color: var(--muted);
      font: 600 14px ui-sans-serif, system-ui, sans-serif;
      margin-top: 22px;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-top: 34px;
    }
    .kpi-card, .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      box-shadow: 0 20px 55px rgba(32,35,31,.06);
    }
    .kpi-card {
      min-height: 138px;
      padding: 18px;
      border-top: 5px solid var(--deep);
    }
    .kpi-label {
      color: var(--muted);
      font: 800 11px ui-sans-serif, system-ui, sans-serif;
      letter-spacing: .08em;
      text-transform: uppercase;
    }
    .kpi-value {
      font-size: clamp(24px, 2.6vw, 36px);
      font-weight: 800;
      line-height: 1.02;
      margin-top: 12px;
      letter-spacing: 0;
    }
    .kpi-help {
      color: var(--muted);
      font: 600 13px ui-sans-serif, system-ui, sans-serif;
      margin-top: 12px;
    }
    .section {
      padding: 72px 0;
      border-bottom: 1px solid var(--line);
    }
    .section-head {
      max-width: 850px;
      margin-bottom: 22px;
    }
    .question {
      font-size: clamp(28px, 4vw, 52px);
      line-height: .98;
      letter-spacing: 0;
      font-weight: 800;
      margin: 0;
    }
    .compact-head {
      margin-top: 28px;
      margin-bottom: 16px;
    }
    .compact-head .question {
      font-size: clamp(25px, 3vw, 42px);
    }
    .answer {
      color: var(--muted);
      font: 600 17px ui-sans-serif, system-ui, sans-serif;
      max-width: 720px;
      margin: 14px 0 0;
    }
    .panel {
      padding: 20px;
      overflow: hidden;
    }
    .panel-copy {
      color: var(--muted);
      font: 600 14px/1.45 ui-sans-serif, system-ui, sans-serif;
      margin: 0 0 14px;
    }
    .raion-panel {
      margin-top: 18px;
    }
    .education-panel {
      margin-top: 28px;
    }
    .education-ledger {
      display: grid;
      grid-template-columns: 1fr 1.15fr;
      gap: 16px;
      align-items: stretch;
    }
    .education-detail {
      margin-top: 16px;
    }
    .exposure-ledger {
      position: relative;
      background:
        linear-gradient(135deg, rgba(47,95,115,.10), transparent 48%),
        var(--panel);
    }
    .exposure-stamp {
      display: grid;
      gap: 5px;
      margin: 2px 0 18px;
      padding: 14px;
      border: 1px solid #c9d2cc;
      background: #eef3ef;
    }
    .exposure-stamp span {
      color: var(--muted);
      font: 850 12px ui-sans-serif, system-ui, sans-serif;
      letter-spacing: .06em;
      text-transform: uppercase;
    }
    .exposure-stamp strong {
      color: var(--blue);
      font: 850 clamp(26px, 3.6vw, 44px)/1 ui-sans-serif, system-ui, sans-serif;
    }
    .chart-panel { padding: 14px; }
    .year-trend {
      position: relative;
    }
    .trend-toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
      margin-bottom: 12px;
    }
    .select-label {
      color: var(--muted);
      font: 800 12px ui-sans-serif, system-ui, sans-serif;
      letter-spacing: .08em;
      text-transform: uppercase;
    }
    .year-select {
      min-width: 148px;
      appearance: none;
      color: var(--ink);
      background: var(--panel);
      border: 1px solid var(--line);
      padding: 10px 34px 10px 12px;
      font: 800 14px ui-sans-serif, system-ui, sans-serif;
      background-image:
        linear-gradient(45deg, transparent 50%, var(--deep) 50%),
        linear-gradient(135deg, var(--deep) 50%, transparent 50%);
      background-position:
        calc(100% - 18px) 50%,
        calc(100% - 12px) 50%;
      background-size: 6px 6px, 6px 6px;
      background-repeat: no-repeat;
    }
    .trend-toggle {
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      margin: 0;
      background: #eee7db;
      border: 1px solid var(--line);
      font: 800 12px ui-sans-serif, system-ui, sans-serif;
      text-transform: uppercase;
      letter-spacing: .06em;
      min-width: 0;
    }
    .trend-toggle label {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      cursor: pointer;
      color: var(--deep);
      padding: 8px 11px;
      user-select: none;
      transition: background .16s ease, color .16s ease;
    }
    .trend-toggle input {
      accent-color: var(--copper);
      margin: 0;
    }
    .trend-toggle label:has(input:checked) {
      background: var(--panel);
      color: var(--copper);
      box-shadow: 0 1px 8px rgba(32,35,31,.09);
    }
    .interactive-chart-shell {
      position: relative;
      border-top: 1px solid #e4ded2;
      padding-top: 10px;
    }
    .interactive-year-chart {
      background: #fffefa;
      border: 1px solid #e4ded2;
    }
    .chart-grid {
      stroke: #e7e0d5;
      stroke-width: 1;
    }
    .chart-grid-vertical {
      stroke-dasharray: 2 5;
    }
    .chart-axis {
      stroke: #8a9288;
      stroke-width: 1.2;
    }
    .focus-line {
      stroke: rgba(162,61,34,.55);
      stroke-width: 1.4;
      stroke-dasharray: 4 4;
      pointer-events: none;
    }
    .chart-hit-layer {
      cursor: crosshair;
    }
    .chart-tooltip {
      position: absolute;
      z-index: 3;
      min-width: 190px;
      padding: 10px 11px;
      color: var(--panel);
      background: rgba(32,35,31,.94);
      border: 1px solid rgba(255,253,250,.18);
      box-shadow: 0 14px 34px rgba(32,35,31,.22);
      font: 750 12px ui-sans-serif, system-ui, sans-serif;
      pointer-events: none;
    }
    .chart-tooltip strong,
    .chart-tooltip span {
      display: block;
    }
    .chart-tooltip strong {
      color: #fff8ea;
      font-size: 13px;
      margin-bottom: 4px;
    }
    .chart-tooltip span {
      color: #d8dfd8;
      line-height: 1.45;
    }
    h2 {
      font: 850 15px ui-sans-serif, system-ui, sans-serif;
      letter-spacing: .06em;
      margin: 0 0 14px;
      text-transform: uppercase;
      color: var(--deep);
    }
    .two-col {
      display: grid;
      grid-template-columns: .9fr 1.1fr;
      gap: 16px;
      margin-top: 16px;
    }
    .map-rank {
      display: grid;
      grid-template-columns: 1.25fr .75fr;
      gap: 16px;
    }
    .ua-map {
      width: 100%;
      height: auto;
      display: block;
      border: 1px solid #d7d0c1;
      background: #eef3ef;
    }
    .ua-region {
      stroke: #7b7569;
      stroke-width: .75;
      vector-effect: non-scaling-stroke;
      transition: fill-opacity .16s ease, stroke-width .16s ease, filter .16s ease;
      outline: none;
    }
    .ua-region:hover,
    .ua-region:focus {
      fill-opacity: 1;
      stroke: #20231f;
      stroke-width: 2;
      filter: drop-shadow(0 3px 4px rgba(32,35,31,.22));
    }
    .map-legend {
      display: flex;
      justify-content: flex-end;
      gap: 18px;
      align-items: center;
      color: var(--muted);
      font: 750 12px ui-sans-serif, system-ui, sans-serif;
      margin-top: 10px;
    }
    .legend-swatch {
      display: inline-block;
      border: 1px solid #6d2817;
      vertical-align: middle;
      margin-right: 6px;
      width: 28px;
      height: 12px;
    }
    .legend-swatch.low { background: #edc7a5; }
    .legend-swatch.mid { background: #c1643c; }
    .legend-swatch.high { background: #7f2416; }
    .legend-swatch.none { background: #d7d0c1; border-color: #a69e90; }
    svg { display: block; width: 100%; height: auto; }
    .axis-label, .map-label {
      fill: var(--muted);
      font: 700 12px ui-sans-serif, system-ui, sans-serif;
    }
    .bars { display: grid; gap: 11px; }
    .bar-row {
      display: grid;
      grid-template-columns: minmax(110px, 180px) 1fr 74px;
      gap: 10px;
      align-items: center;
      font: 700 13px ui-sans-serif, system-ui, sans-serif;
    }
    .bar-label {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .bar-track {
      height: 14px;
      background: #e8e3d8;
      overflow: hidden;
    }
    .bar-fill { height: 100%; }
    .bar-value { text-align: right; color: var(--muted); }
    .soft-note, .caveat {
      font: 650 14px ui-sans-serif, system-ui, sans-serif;
      margin: 14px 0 0;
      padding: 12px 14px;
    }
    .soft-note {
      color: #243833;
      background: #eef3ef;
      border-left: 4px solid var(--blue);
    }
    .caveat {
      color: #3d2a14;
      background: #fff3dc;
      border-left: 4px solid #b66a16;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font: 650 13px ui-sans-serif, system-ui, sans-serif;
    }
    th, td {
      border-bottom: 1px solid #e4ded2;
      padding: 9px 6px;
      text-align: right;
    }
    th:first-child, td:first-child { text-align: left; }
    th {
      color: var(--muted);
      font-size: 11px;
      letter-spacing: .06em;
      text-transform: uppercase;
    }
    .method-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    li { margin: 8px 0; }
    @media (max-width: 900px) {
      .topline { display: none; }
      .hero { min-height: auto; padding-top: 36px; }
      .kpi-grid, .two-col, .map-rank, .method-grid, .education-ledger {
        grid-template-columns: 1fr;
      }
      .bar-row {
        grid-template-columns: 1fr;
        gap: 5px;
      }
      .bar-value { text-align: left; }
    }
    """


if __name__ == "__main__":
    main()
