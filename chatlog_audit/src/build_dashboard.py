"""
Build an interactive HTML dashboard from chatlogs.xlsx.

Output: outputs/dashboard.html
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "src" / "data" / "raw" / "chatlogs.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)
OUTPUT_HTML = OUTPUT_DIR / "dashboard.html"


def parse_airesponse(value: object):
    if not isinstance(value, str):
        return None, False
    try:
        return json.loads(value), True
    except Exception:
        return None, False


def is_access_restriction_message(message: str | None) -> bool:
    if not message:
        return False
    text = message.strip().lower()
    return (
        text == "access denied"
        or text == "unknown role"
        or (
            "for security and compliance reasons" in text
            and "authorized users" in text
        )
    )


def classify_response(parsed: dict | None, raw: object) -> tuple[bool, str, bool]:
    err_msg = None
    msg = None
    if isinstance(parsed, dict):
        err = parsed.get("error")
        if isinstance(err, dict):
            err_msg = str(err.get("message", "")).strip() or None
        raw_msg = parsed.get("message")
        if isinstance(raw_msg, str):
            msg = raw_msg.strip() or None

    raw_text = raw if isinstance(raw, str) else ""
    raw_text_lower = raw_text.lower()

    # Access restriction responses are expected behavior, not system errors.
    if (
        is_access_restriction_message(err_msg)
        or is_access_restriction_message(msg)
        or "unknown role" in raw_text_lower
        or (
            "for security and compliance reasons" in raw_text_lower
            and "authorized users" in raw_text_lower
        )
    ):
        return False, "none", True

    if err_msg:
        return True, err_msg, False
    if msg and "error" in msg.lower():
        return True, msg, False
    if "invalid or expired token" in raw_text_lower:
        return True, "Invalid or expired token", False
    if "error sending message" in raw_text_lower:
        return True, "Error sending message", False
    if "error" in raw_text_lower:
        return True, "error", False

    return False, "none", False


def build_dataframe() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH)

    parse_ok = []
    is_error = []
    error_type = []
    is_access_restriction = []
    answer_text = []
    is_greeting = []
    total_time = []
    input_tokens = []

    for raw in df["airesponse"]:
        parsed, ok = parse_airesponse(raw)
        parse_ok.append(ok)

        err_flag, err_type, access_flag = classify_response(parsed, raw)
        is_error.append(err_flag)
        error_type.append(err_type)
        is_access_restriction.append(access_flag)

        ans = parsed.get("answer") if isinstance(parsed, dict) else None
        answer_text.append(ans)
        greet = isinstance(parsed, dict) and parsed.get("greetings") is True
        is_greeting.append(greet)

        if isinstance(parsed, dict):
            total_time.append(parsed.get("total_execution_time"))
            tokens = parsed.get("tokens") if isinstance(parsed.get("tokens"), dict) else {}
            input_tokens.append(tokens.get("input_tokens"))
        else:
            total_time.append(None)
            input_tokens.append(None)

    df["parse_ok"] = parse_ok
    df["is_error"] = is_error
    df["error_type"] = error_type
    df["is_access_restriction"] = is_access_restriction
    df["answer_text"] = answer_text
    df["is_greeting"] = is_greeting
    df["total_execution_time"] = pd.to_numeric(total_time, errors="coerce")
    df["input_tokens"] = pd.to_numeric(input_tokens, errors="coerce")
    df["datetimecreate"] = pd.to_datetime(df["datetimecreate"], errors="coerce")
    df["date"] = df["datetimecreate"].dt.strftime("%Y-%m-%d")

    return df


def render_html(records_json: str, real_error_types_json: str, metrics: dict) -> str:
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Chatlog Audit Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #0b1220;
      --bg-soft: #111b2e;
      --panel: #0f182a;
      --text: #e7edf7;
      --muted: #93a1b5;
      --line: #1f2a40;
      --accent: #42b3f5;
      --ok: #4ab08f;
    }}
    * {{
      box-sizing: border-box;
    }}
    body {{
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at 10% 10%, #12223d 0%, rgba(18,34,61,0) 35%),
        radial-gradient(circle at 90% 15%, #1b2f4b 0%, rgba(27,47,75,0) 30%),
        linear-gradient(180deg, #0b1220 0%, #0a101c 100%);
    }}
    .wrap {{
      max-width: 1280px;
      margin: 0 auto;
      padding: 24px;
    }}
    .title {{
      font-size: 28px;
      margin: 0;
      font-weight: 700;
      letter-spacing: 0.3px;
    }}
    .subtitle {{
      margin-top: 6px;
      color: var(--muted);
    }}
    .panel {{
      background: rgba(15, 24, 42, 0.85);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 14px;
      backdrop-filter: blur(6px);
      margin-top: 14px;
    }}
    .filters {{
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      align-items: end;
    }}
    .input-group label {{
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
      letter-spacing: 0.2px;
    }}
    input, select, button {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #0b1220;
      color: var(--text);
      padding: 9px 10px;
      font-size: 14px;
    }}
    button {{
      cursor: pointer;
      background: linear-gradient(90deg, #0d5ea6, #1693d2);
      border: 0;
      font-weight: 600;
    }}
    .cards {{
      margin-top: 14px;
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    }}
    .card {{
      background: rgba(17, 27, 46, 0.9);
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 12px;
    }}
    .card .label {{
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 5px;
    }}
    .card .value {{
      font-size: 22px;
      font-weight: 700;
    }}
    .charts {{
      margin-top: 14px;
      display: grid;
      gap: 18px;
      grid-template-columns: 1fr;
    }}
    .chart {{
      background: #ffffff;
      border-radius: 10px;
      padding: 6px;
      min-height: 78vh;
      border: 1px solid #dce3ec;
    }}
    .footer-note {{
      color: var(--muted);
      font-size: 12px;
      margin-top: 12px;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1 class="title">Chatlog Audit Dashboard</h1>
    <div class="subtitle">Interactive export with date and error-type slicers</div>

    <div class="panel">
      <div class="filters">
        <div class="input-group">
          <label for="dateStart">Start Date</label>
          <input id="dateStart" type="date" />
        </div>
        <div class="input-group">
          <label for="dateEnd">End Date</label>
          <input id="dateEnd" type="date" />
        </div>
        <div class="input-group">
          <label for="errorType">Error Type</label>
          <select id="errorType"></select>
        </div>
        <div class="input-group">
          <label>&nbsp;</label>
          <button id="resetFilters" type="button">Reset Filters</button>
        </div>
      </div>
    </div>

    <div class="cards">
      <div class="card"><div class="label">Rows</div><div id="kpiRows" class="value">{metrics["rows"]:,}</div></div>
      <div class="card"><div class="label">Error Rate</div><div id="kpiErrorRate" class="value">{metrics["error_rate"]*100:.1f}%</div></div>
      <div class="card"><div class="label">Error Rows</div><div id="kpiErrorRows" class="value">{metrics["error_rows"]:,}</div></div>
      <div class="card"><div class="label">Access Restriction Rows</div><div id="kpiAccess" class="value">{metrics["access_restriction_rows"]:,}</div></div>
      <div class="card"><div class="label">Parse Fail</div><div id="kpiParseFail" class="value">{metrics["parse_fail"]:,}</div></div>
      <div class="card"><div class="label">Median Total Time (s)</div><div id="kpiMedianTotal" class="value">{metrics["median_total_execution_time"]:.2f}</div></div>
    </div>

    <div class="charts">
      <div id="chartTopQuestions" class="chart"></div>
      <div id="chartTopAnswers" class="chart"></div>
      <div id="chartTopErrorTypes" class="chart"></div>
      <div id="chartTopErrorQuestions" class="chart"></div>
      <div id="chartRequestsPerDay" class="chart"></div>
      <div id="chartErrorsPerDay" class="chart"></div>
      <div id="chartExecHist" class="chart"></div>
      <div id="chartInputHist" class="chart"></div>
    </div>

    <div class="footer-note">
      Access-denied and compliance restriction responses are treated as valid responses, not system errors.
    </div>
  </div>

  <script>
    const records = {records_json};
    const realErrorTypes = {real_error_types_json};

    const dateStartEl = document.getElementById("dateStart");
    const dateEndEl = document.getElementById("dateEnd");
    const errorTypeEl = document.getElementById("errorType");
    const resetBtn = document.getElementById("resetFilters");

    function asNumber(value) {{
      const n = Number(value);
      return Number.isFinite(n) ? n : null;
    }}

    function median(values) {{
      if (!values.length) return 0;
      const sorted = [...values].sort((a, b) => a - b);
      const mid = Math.floor(sorted.length / 2);
      if (sorted.length % 2 === 0) {{
        return (sorted[mid - 1] + sorted[mid]) / 2;
      }}
      return sorted[mid];
    }}

    function shorten(text, maxLen = 70) {{
      if (!text) return "";
      const oneLine = String(text).replace(/\\s+/g, " ").trim();
      return oneLine.length > maxLen ? oneLine.slice(0, maxLen - 3) + "..." : oneLine;
    }}

    function countBy(rows, key, skipEmpty = true) {{
      const map = new Map();
      for (const row of rows) {{
        const raw = row[key];
        const k = raw == null ? "" : String(raw);
        if (skipEmpty && !k.trim()) continue;
        map.set(k, (map.get(k) || 0) + 1);
      }}
      return map;
    }}

    function topEntries(map, n = 10) {{
      return Array.from(map.entries())
        .sort((a, b) => b[1] - a[1])
        .slice(0, n);
    }}

    function dailySeries(rows, valueSelector) {{
      const map = new Map();
      for (const row of rows) {{
        const date = row.date;
        if (!date) continue;
        map.set(date, (map.get(date) || 0) + valueSelector(row));
      }}
      return Array.from(map.entries()).sort((a, b) => a[0].localeCompare(b[0]));
    }}

    function plotBarH(targetId, title, entries, xTitle, yTitle) {{
      const chartHeight = Math.max(620, Math.floor(window.innerHeight * 0.82));
      const sorted = [...entries].sort((a, b) => a[1] - b[1]);
      const y = sorted.map((e) => shorten(e[0]));
      const x = sorted.map((e) => e[1]);
      Plotly.react(targetId, [{{
        type: "bar",
        orientation: "h",
        y,
        x,
        marker: {{ color: "#2D7FF9" }},
      }}], {{
        title,
        margin: {{ l: 300, r: 20, t: 45, b: 50 }},
        xaxis: {{ title: xTitle }},
        yaxis: {{ title: yTitle }},
        height: chartHeight,
      }}, {{ responsive: true, displayModeBar: false }});
    }}

    function plotLine(targetId, title, series, yTitle) {{
      const chartHeight = Math.max(620, Math.floor(window.innerHeight * 0.82));
      const x = series.map((e) => e[0]);
      const y = series.map((e) => e[1]);
      Plotly.react(targetId, [{{
        type: "scatter",
        mode: "lines+markers",
        x,
        y,
        line: {{ width: 2, color: "#2D7FF9" }},
        marker: {{ size: 7 }},
      }}], {{
        title,
        margin: {{ l: 60, r: 20, t: 45, b: 55 }},
        yaxis: {{ title: yTitle }},
        xaxis: {{ title: "Date" }},
        height: chartHeight,
      }}, {{ responsive: true, displayModeBar: false }});
    }}

    function plotHistogram(targetId, title, values, xTitle, color) {{
      const chartHeight = Math.max(620, Math.floor(window.innerHeight * 0.82));
      Plotly.react(targetId, [{{
        type: "histogram",
        x: values,
        nbinsx: 25,
        marker: {{ color }},
      }}], {{
        title,
        margin: {{ l: 60, r: 20, t: 45, b: 55 }},
        xaxis: {{ title: xTitle }},
        yaxis: {{ title: "Count" }},
        height: chartHeight,
      }}, {{ responsive: true, displayModeBar: false }});
    }}

    function applyFilters() {{
      const start = dateStartEl.value;
      const end = dateEndEl.value;
      const selectedError = errorTypeEl.value;

      let rows = records.filter((row) => {{
        if (!row.date) return !start && !end;
        if (start && row.date < start) return false;
        if (end && row.date > end) return false;
        return true;
      }});

      if (selectedError !== "ALL") {{
        rows = rows.filter((row) => row.is_error && row.error_type === selectedError);
      }}

      return rows;
    }}

    function updateCards(rows) {{
      const errorRows = rows.filter((r) => r.is_error);
      const parseFail = rows.filter((r) => !r.parse_ok).length;
      const accessRows = rows.filter((r) => r.is_access_restriction).length;
      const totalTimes = rows.map((r) => asNumber(r.total_execution_time)).filter((v) => v != null);
      const errorRate = rows.length ? (errorRows.length / rows.length) * 100 : 0;

      document.getElementById("kpiRows").textContent = rows.length.toLocaleString();
      document.getElementById("kpiErrorRate").textContent = `${{errorRate.toFixed(1)}}%`;
      document.getElementById("kpiErrorRows").textContent = errorRows.length.toLocaleString();
      document.getElementById("kpiAccess").textContent = accessRows.toLocaleString();
      document.getElementById("kpiParseFail").textContent = parseFail.toLocaleString();
      document.getElementById("kpiMedianTotal").textContent = median(totalTimes).toFixed(2);
    }}

    function render() {{
      const filtered = applyFilters();
      const errorRows = filtered.filter((r) => r.is_error);

      updateCards(filtered);

      plotBarH(
        "chartTopQuestions",
        "Top Repeated Questions",
        topEntries(countBy(filtered, "userrequest"), 10),
        "Count",
        "Question"
      );
      plotBarH(
        "chartTopAnswers",
        "Top Repeated Answers",
        topEntries(countBy(filtered, "answer_text"), 10),
        "Count",
        "Answer"
      );
      plotBarH(
        "chartTopErrorTypes",
        "Top Error Types",
        topEntries(countBy(errorRows, "error_type"), 10),
        "Count",
        "Error Type"
      );
      plotBarH(
        "chartTopErrorQuestions",
        "Questions That Most Often Trigger Errors",
        topEntries(countBy(errorRows, "userrequest"), 10),
        "Count",
        "Question"
      );

      plotLine(
        "chartRequestsPerDay",
        "Requests per Day",
        dailySeries(filtered, () => 1),
        "Requests"
      );
      plotLine(
        "chartErrorsPerDay",
        "Errors per Day",
        dailySeries(filtered, (row) => (row.is_error ? 1 : 0)),
        "Errors"
      );

      const totalTimes = filtered
        .map((r) => asNumber(r.total_execution_time))
        .filter((v) => v != null);
      const inputTokens = filtered
        .map((r) => asNumber(r.input_tokens))
        .filter((v) => v != null);

      plotHistogram(
        "chartExecHist",
        "Total Execution Time Distribution (s)",
        totalTimes,
        "Seconds",
        "#2EA37A"
      );
      plotHistogram(
        "chartInputHist",
        "Input Tokens Distribution",
        inputTokens,
        "Tokens",
        "#C37DD8"
      );
    }}

    function init() {{
      const validDates = records.map((r) => r.date).filter((d) => !!d).sort();
      const minDate = validDates.length ? validDates[0] : "";
      const maxDate = validDates.length ? validDates[validDates.length - 1] : "";

      dateStartEl.min = minDate;
      dateStartEl.max = maxDate;
      dateEndEl.min = minDate;
      dateEndEl.max = maxDate;
      dateStartEl.value = minDate;
      dateEndEl.value = maxDate;

      errorTypeEl.innerHTML = "";
      const allOption = document.createElement("option");
      allOption.value = "ALL";
      allOption.textContent = "All Error Types";
      errorTypeEl.appendChild(allOption);

      for (const err of realErrorTypes) {{
        const option = document.createElement("option");
        option.value = err;
        option.textContent = err;
        errorTypeEl.appendChild(option);
      }}

      const rerender = () => render();
      dateStartEl.addEventListener("change", rerender);
      dateEndEl.addEventListener("change", rerender);
      errorTypeEl.addEventListener("change", rerender);
      window.addEventListener("resize", rerender);
      resetBtn.addEventListener("click", () => {{
        dateStartEl.value = minDate;
        dateEndEl.value = maxDate;
        errorTypeEl.value = "ALL";
        render();
      }});

      render();
    }}

    init();
  </script>
</body>
</html>
"""


def main():
    df = build_dataframe()

    metrics = {
        "rows": int(len(df)),
        "parse_fail": int((~df["parse_ok"]).sum()),
        "error_rows": int(df["is_error"].sum()),
        "error_rate": float(df["is_error"].mean()),
        "access_restriction_rows": int(df["is_access_restriction"].sum()),
        "median_total_execution_time": float(df["total_execution_time"].median(skipna=True))
        if df["total_execution_time"].notna().any()
        else math.nan,
    }

    records = df[
        [
            "date",
            "userrequest",
            "answer_text",
            "parse_ok",
            "is_error",
            "error_type",
            "is_access_restriction",
            "total_execution_time",
            "input_tokens",
        ]
    ].copy()
    records = records.where(pd.notnull(records), None)

    real_error_types = sorted(
        df.loc[df["is_error"], "error_type"].dropna().astype(str).unique().tolist()
    )

    html = render_html(
        records.to_json(orient="records"),
        json.dumps(real_error_types),
        metrics,
    )
    OUTPUT_HTML.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
