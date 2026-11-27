# LEA Submission Validator

Checks a school's student-level enrollment and attendance file for errors **before** it is loaded into a data warehouse, and tells the school exactly which rows to fix and how.

**Live demo:** https://lea-data-validator.vercel.app

> Independent portfolio project. Not affiliated with or endorsed by DC PCSB or OSSE. All schools, students and IDs in the sample data are fictional.

```
                ┌──────────────────────────────┐
  LEA uploads   │  public/  (HTML / CSS / JS)  │
  a CSV  ─────▶ │  drag-drop, results, export  │
                └──────────────┬───────────────┘
                               │ POST /api/validate  {csv, school_year, prior_counts}
                ┌──────────────▼───────────────┐
                │  api/validate.py  (Vercel)   │   thin HTTP wrapper
                └──────────────┬───────────────┘
                ┌──────────────▼───────────────┐
                │  lea_validator               │
                │   runner → 19 checks → Report│   pandas, fully unit-tested
                └──────────────┬───────────────┘
                               │ same package
                ┌──────────────▼───────────────┐
                │  CLI: exit code 0/1/2/3      │   gate an Airflow task or CI job
                └──────────────────────────────┘
```

## What it does

- Runs **19 checks** in four groups:
  - **Structure:** required columns and values; duplicate enrollments; valid grades, dates, day counts and Y/N flags
  - **Enrollment:** exit dates after entry dates, exit codes that match, dates inside the school year, plausible birth dates, age-for-grade
  - **Attendance:** present ≤ enrolled; present + absences = enrolled; days enrolled possible given the entry and exit dates
  - **School-wide:** zero absences across a whole school, implausible chronic absenteeism, subgroup flags all `N`, big swings from last year's enrollment
- Splits results into **errors** (the school must fix them) and **warnings** (the school must confirm them), with the spreadsheet row number, column, value and a plain-language fix for each one.
- Builds a per-school summary with attendance and chronic absenteeism rates.
- Exports findings as CSV for the school, or the full report as JSON.
- Runs the same checks from the command line, with exit codes a pipeline can act on.

Full rule list: [docs/checks.md](docs/checks.md) · File layout: [docs/data-spec.md](docs/data-spec.md) · Design notes: [docs/architecture.md](docs/architecture.md)

## Repo layout

```
lea_validator/
  schema.py            column spec, grade codes, exit codes, thresholds
  models.py            Severity, CheckSpec, Finding, Report
  runner.py            read CSV → prepare → run checks → Report
  checks/
    base.py            @check registry, Submission, row_findings helper
    structural.py      S01–S07
    enrollment.py      E01–E05
    attendance.py      A01–A03
    school.py          G01–G04
  api.py               framework-free request handling (unit-tested)
  cli.py               python -m lea_validator
  samples.py           seeded synthetic data + planted-error manifest
  docs.py              generates docs/checks.md from the registry
api/                   Vercel serverless functions (validate, checks)
public/                static front end + sample files
tests/                 pytest suite (112 tests)
docs/                  check reference, data spec, architecture
scripts/dev_server.py  local server that mirrors the Vercel routes
```

## Prerequisites

- Python 3.9+ (CI runs 3.10 and 3.12)
- (Deploy only) Vercel CLI: `npm i -g vercel`

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Run

Command line:

```bash
python -m lea_validator public/samples/submission_with_errors.csv \
  --school-year 2025-26 \
  --prior-counts public/samples/prior_year_counts.json
```

`--format json` or `--format csv` for machine-readable output. Exit codes: `0` pass, `1` errors, `2` warnings only, `3` file unreadable.

Web UI locally:

```bash
python scripts/dev_server.py     # http://localhost:8000
```

Tests and lint (the same commands CI runs):

```bash
pytest --cov=lea_validator
ruff check .
```

Regenerate the generated files after changing checks or the sample generator (tests fail if they're stale):

```bash
python -m lea_validator.samples public/samples
python -m lea_validator.docs > docs/checks.md
```

## Deploy

```bash
vercel --prod
```

Vercel serves `public/` as static files and builds each `api/*.py` as a Python function, installing `requirements.txt`. No environment variables are needed.

## Data handling

Uploaded files are processed in memory for the length of one request and are never written to disk or logged. Sample data is generated from a fixed seed and contains no real student records.

## Teardown

```bash
vercel remove lea-data-validator
```
