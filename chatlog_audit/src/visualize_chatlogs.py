"""
Generate metrics and visualizations for chatlogs.xlsx.

Outputs:
- outputs/metrics_summary.json
- outputs/metrics_summary.csv
- outputs/*.png charts
"""

from __future__ import annotations

import json
import math
import textwrap
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "src" / "data" / "raw" / "chatlogs.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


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

    # Access restriction responses are valid and should not be counted as errors.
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


def shorten(text: str, width: int = 80) -> str:
    text = " ".join(text.split())
    return textwrap.shorten(text, width=width, placeholder="…")


def barh_plot(series: pd.Series, title: str, xlabel: str, output_name: str, top_n: int = 10):
    data = series.head(top_n).sort_values(ascending=True)
    labels = [shorten(str(v), 80) for v in data.index]
    plt.figure(figsize=(10, 6))
    plt.barh(labels, data.values, color="#4C78A8")
    plt.title(title)
    plt.xlabel(xlabel)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / output_name, dpi=160)
    plt.close()


def line_plot(dates: pd.Series, values: pd.Series, title: str, ylabel: str, output_name: str):
    plt.figure(figsize=(10, 5))
    plt.plot(dates, values, marker="o", linewidth=1.5, color="#F58518")
    plt.title(title)
    plt.ylabel(ylabel)
    plt.xlabel("Date")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / output_name, dpi=160)
    plt.close()


def main():
    df = pd.read_excel(DATA_PATH)

    parsed_list = []
    parse_ok = []
    is_error = []
    error_type = []
    is_access_restriction = []
    answer_text = []
    is_greeting = []

    sql_time = []
    vs_time = []
    llm_time = []
    total_time = []
    input_tokens = []
    output_tokens = []
    total_tokens = []

    for raw in df["airesponse"]:
        parsed, ok = parse_airesponse(raw)
        parsed_list.append(parsed)
        parse_ok.append(ok)

        err_flag, err_type, access_flag = classify_response(parsed, raw)
        is_error.append(err_flag)
        error_type.append(err_type)
        is_access_restriction.append(access_flag)

        ans = parsed.get("answer") if isinstance(parsed, dict) else None
        answer_text.append(ans)

        greet = isinstance(parsed, dict) and parsed.get("greetings") is True
        is_greeting.append(greet)

        # Performance and token metrics.
        if isinstance(parsed, dict):
            sql_time.append(parsed.get("sql_execution_time"))
            vs_time.append(parsed.get("vector_store_search_time"))
            llm_time.append(parsed.get("llm_time"))
            total_time.append(parsed.get("total_execution_time"))

            tokens = parsed.get("tokens") if isinstance(parsed.get("tokens"), dict) else {}
            input_tokens.append(tokens.get("input_tokens"))
            output_tokens.append(tokens.get("output_tokens"))
            total_tokens.append(tokens.get("total_tokens"))
        else:
            sql_time.append(None)
            vs_time.append(None)
            llm_time.append(None)
            total_time.append(None)
            input_tokens.append(None)
            output_tokens.append(None)
            total_tokens.append(None)

    df["parse_ok"] = parse_ok
    df["is_error"] = is_error
    df["error_type"] = error_type
    df["is_access_restriction"] = is_access_restriction
    df["answer_text"] = answer_text
    df["is_greeting"] = is_greeting
    df["sql_execution_time"] = pd.to_numeric(sql_time, errors="coerce")
    df["vector_store_search_time"] = pd.to_numeric(vs_time, errors="coerce")
    df["llm_time"] = pd.to_numeric(llm_time, errors="coerce")
    df["total_execution_time"] = pd.to_numeric(total_time, errors="coerce")
    df["input_tokens"] = pd.to_numeric(input_tokens, errors="coerce")
    df["output_tokens"] = pd.to_numeric(output_tokens, errors="coerce")
    df["total_tokens"] = pd.to_numeric(total_tokens, errors="coerce")

    df["datetimecreate"] = pd.to_datetime(df["datetimecreate"], errors="coerce")
    df["date"] = df["datetimecreate"].dt.date

    # Metrics summary.
    metrics = {
        "rows": int(len(df)),
        "parse_ok": int(df["parse_ok"].sum()),
        "parse_fail": int((~df["parse_ok"]).sum()),
        "error_rows": int(df["is_error"].sum()),
        "error_rate": float(df["is_error"].mean()),
        "access_restriction_rows": int(df["is_access_restriction"].sum()),
        "greeting_rows": int(df["is_greeting"].sum()),
        "unique_username": int(df["username"].nunique(dropna=True)),
        "unique_cookieid": int(df["cookieid"].nunique(dropna=True)),
        "unique_cookiesid": int(df["cookiesid"].nunique(dropna=True)),
        "date_min": str(df["datetimecreate"].min()),
        "date_max": str(df["datetimecreate"].max()),
        "median_total_execution_time": float(df["total_execution_time"].median(skipna=True))
        if df["total_execution_time"].notna().any()
        else math.nan,
        "p90_total_execution_time": float(df["total_execution_time"].quantile(0.9))
        if df["total_execution_time"].notna().any()
        else math.nan,
        "median_llm_time": float(df["llm_time"].median(skipna=True))
        if df["llm_time"].notna().any()
        else math.nan,
        "median_input_tokens": float(df["input_tokens"].median(skipna=True))
        if df["input_tokens"].notna().any()
        else math.nan,
        "median_output_tokens": float(df["output_tokens"].median(skipna=True))
        if df["output_tokens"].notna().any()
        else math.nan,
    }

    (OUTPUT_DIR / "metrics_summary.json").write_text(json.dumps(metrics, indent=2))
    pd.Series(metrics).to_csv(OUTPUT_DIR / "metrics_summary.csv", header=["value"])

    # Visuals.
    top_questions = df["userrequest"].value_counts()
    barh_plot(top_questions, "Top Repeated Questions", "Count", "top_questions.png")

    top_answers = df["answer_text"].dropna().value_counts()
    barh_plot(top_answers, "Top Repeated Answers", "Count", "top_answers.png")

    top_error_types = df[df["is_error"]]["error_type"].value_counts()
    barh_plot(top_error_types, "Top Error Types", "Count", "top_error_types.png")

    top_error_questions = df[df["is_error"]]["userrequest"].value_counts()
    barh_plot(
        top_error_questions,
        "Questions That Most Often Trigger Errors",
        "Count",
        "top_error_questions.png",
    )

    # Volume over time.
    daily = df.groupby("date").size().reset_index(name="count")
    line_plot(daily["date"], daily["count"], "Requests per Day", "Requests", "requests_per_day.png")

    # Errors over time.
    daily_errors = df.groupby("date")["is_error"].sum().reset_index(name="errors")
    line_plot(
        daily_errors["date"],
        daily_errors["errors"],
        "Errors per Day",
        "Errors",
        "errors_per_day.png",
    )

    # Total execution time distribution.
    exec_times = df["total_execution_time"].dropna()
    if not exec_times.empty:
        plt.figure(figsize=(8, 5))
        plt.hist(exec_times, bins=25, color="#54A24B", edgecolor="white")
        plt.title("Total Execution Time Distribution (seconds)")
        plt.xlabel("Seconds")
        plt.ylabel("Count")
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "total_execution_time_hist.png", dpi=160)
        plt.close()

    # Input token distribution.
    in_tokens = df["input_tokens"].dropna()
    if not in_tokens.empty:
        plt.figure(figsize=(8, 5))
        plt.hist(in_tokens, bins=25, color="#B279A2", edgecolor="white")
        plt.title("Input Tokens Distribution")
        plt.xlabel("Tokens")
        plt.ylabel("Count")
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "input_tokens_hist.png", dpi=160)
        plt.close()


if __name__ == "__main__":
    main()
