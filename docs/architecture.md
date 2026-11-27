# Architecture and design decisions

## Flow

```
CSV text
  │  runner.read_csv      every value read as a string (dtype=str)
  ▼
DataFrame of raw strings
  │  runner.prepare       parse dates / counts into side tables; bad values → NaT/NaN
  ▼
Submission(raw, dates, counts, school_year, prior_counts)
  │  S01 gate             missing columns → stop, report only S01
  │  every other check    each returns List[Finding]
  ▼
Report                    status, counts, findings grouped by check, per-school summary
  │
  ├─ cli.py               text / JSON / CSV, exit code for pipelines
  └─ api.py               JSON for the web UI (wrapped by api/*.py on Vercel)
```

## Decisions

**Read everything as strings.** `pd.read_csv` would happily turn `007` into
`7`, `N/A` into `NaN`, and `1` into an integer grade. The point of a validator
is to tell the school what *they* typed, so raw values are kept and parsed
copies live in separate `dates` and `counts` frames.

**Each problem is reported once.** If `days_present` is `-3`, S06 reports it
and the arithmetic checks (A01, A02) see `NaN` and skip that row. Same for
unparseable dates (S05 vs. E01/E03/E04) and implausible ages (E04 vs. E05).
Otherwise one typo would show up as three or four findings and bury the
real count.

**Structure gate.** Every check assumes the required columns exist. Rather
than make each check defensive, S01 runs first and the runner stops if it
fails.

**Checks are registered, not listed.** The `@check` decorator records each
rule's code, severity, description and fix-it text. The runner, the
`/api/checks` endpoint, the UI's reference section and `docs/checks.md` all
read from that registry, so documentation can't drift from behavior (a test
enforces it).

**Severity follows "who has to act."** *Error* means the row can't be loaded
as-is. *Warning* means it might be right but a person should confirm
(a retained student, a spring entrant, a school that grew 30%).

**School-level checks have a size floor.** A 12-student program can
legitimately have no ELL students; a 400-student school almost certainly
can't. G01–G03 skip schools under 20 students.

**Framework-free API.** `lea_validator/api.py` takes bytes and returns
`(status, dict)`. The Vercel handlers and the local dev server are a few
lines each, and the request logic is unit-tested without a server.

**Synthetic, seeded samples.** `lea_validator/samples.py` generates the
sample files from a fixed seed and records every planted error in a
manifest. Tests assert the clean file passes, every planted error is caught,
and the committed sample files match the generator.

## Adding a check

1. Pick the module by category (`checks/structural.py`, `enrollment.py`,
   `attendance.py`, `school.py`) and the next free code.
2. Write the function and decorate it with `@check(...)`. Use
   `row_findings(sub, mask, code, message)` for row-level rules.
3. Skip values another check already reports (see "reported once" above).
4. Add tests: one that fires, one edge case that should not.
5. If the error sample should exercise it, plant it in `samples.py` and
   regenerate: `python -m lea_validator.samples public/samples`.
6. Regenerate the docs: `python -m lea_validator.docs > docs/checks.md`.

## Running in a pipeline

The CLI's exit codes (0 pass, 1 errors, 2 warnings only, 3 unreadable) let it
gate a task directly. In Airflow, for example, a `BashOperator` running
`python -m lea_validator {{ params.file }} --school-year 2025-26 --format json`
fails the task on errors and stops downstream loads. A warning-only result
can go to a branch that notifies the data team instead of failing.
