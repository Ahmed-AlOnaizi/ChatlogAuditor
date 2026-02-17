# Chatlog Audit Project

This project audits chatbot logs from an Excel file, calculates reliability and usage metrics, and generates:

- Static charts (`.png`) and summary metrics (`.json`, `.csv`)
- An interactive HTML dashboard with slicers for date and error type


## 1. Repository Layout

- `src/data/raw/chatlogs.xlsx`: source chatlog data
- `src/visualize_chatlogs.py`: static metrics + PNG charts generator
- `src/build_dashboard.py`: interactive dashboard HTML generator
- `outputs/`: generated artifacts


## 2. Input Data Expectations

The main input file is:

- `src/data/raw/chatlogs.xlsx`

Expected columns:

- `datetimecreate`: request timestamp
- `userrequest`: user question text
- `airesponse`: JSON string returned by chatbot backend
- plus identity/session columns (`username`, `cookieid`, `cookiesid`, etc.)

`airesponse` is parsed per row to extract:

- `answer` (final text answer)
- `error.message` / `message` (error and status responses)
- `tokens.input_tokens`
- `total_execution_time`


## 3. Response Classification Rules

The scripts classify each row into:

- `is_error = True`: technical/system error
- `is_access_restriction = True`: valid access-control response
- normal response: neither error nor access restriction

Important rule in this repo:

- `"Access Denied"` and compliance messages like
  - `"For security and compliance reasons ... authorized users ..."`
  are treated as valid access-control behavior and **not counted as system errors**.


## 4. Setup

From project root:

```powershell
cd 'your project path'
python -m pip install pandas openpyxl matplotlib plotly
```

If you use a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install pandas openpyxl matplotlib plotly
```


## 5. Generate Static Outputs

Run:

```powershell
python src\visualize_chatlogs.py
```

Generated files in `outputs/`:

- `metrics_summary.json`
- `metrics_summary.csv`
- `top_questions.png`
- `top_answers.png`
- `top_error_types.png`
- `top_error_questions.png`
- `requests_per_day.png`
- `errors_per_day.png`
- `total_execution_time_hist.png`
- `input_tokens_hist.png`


## 6. Generate Interactive Dashboard

Run:

```powershell
python src\build_dashboard.py
```

Output:

- `outputs/dashboard.html`

Open in browser:

```powershell
start outputs\dashboard.html
```


## 7. How to Use Dashboard Slicers

The dashboard has:

- `Start Date`
- `End Date`
- `Error Type` (real error types only; access restrictions are excluded)
- `Reset Filters`

Behavior:

- Date slicer filters all cards and charts to the selected period.
- Error-type slicer filters to a specific technical error type.
- KPI cards and all visuals recalculate on every filter change.


## 8. Common Troubleshooting

1. No output appears after script run
- Check `outputs/` for newly created files.
- For dashboard, open `outputs/dashboard.html` manually.

2. `ModuleNotFoundError`
- Install missing dependency with `python -m pip install <package>`.

3. Matplotlib cache warning on Windows
- Set a writable matplotlib config directory:
  - PowerShell:
    ```powershell
    $env:MPLCONFIGDIR = "$PWD\.matplotlib"
    python src\visualize_chatlogs.py
    ```

4. File path issues
- Run scripts from repository root.
- Scripts use absolute project-relative paths internally.


## 9. Extending the Project

Recommended extensions:

1. Add user-level slices (`username`, `denodorole`) in dashboard filters.
2. Add time-window presets (last 7 days, last 30 days).
3. Add latency SLA metrics (P50/P90/P95) as separate KPI cards.
4. Export filtered dashboard data to CSV from the browser.


## 10. End-to-End Run Checklist

1. Confirm source file exists: `src/data/raw/chatlogs.xlsx`
2. Install dependencies
3. Run `python src\visualize_chatlogs.py`
4. Run `python src\build_dashboard.py`
5. Open `outputs/dashboard.html`
6. Verify date + error-type slicers update cards/charts
