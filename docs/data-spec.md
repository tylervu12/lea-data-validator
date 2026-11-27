# Submission file spec

One CSV per LEA per submission window. One row per student enrollment: a
student who leaves and re-enrolls at the same school appears twice, with
non-overlapping dates.

- Encoding: UTF-8 (a leading byte-order mark from Excel is fine)
- Header: required, column names case-insensitive, surrounding spaces ignored
- Extra columns: allowed and ignored
- Dates: `YYYY-MM-DD`
- Blank values: empty cell. Only `exit_date` and `exit_code` may be blank.

| Column | Type | Rules |
|--------|------|-------|
| `student_id` | text | State student ID. Unique per school for overlapping enrollments. |
| `school_id` | text | School (campus) code. |
| `school_name` | text | Display name. |
| `grade` | code | `PK3`, `PK4`, `K`, `01`–`12`, `AO` (adult/alternative). Two digits for 1–9. |
| `birth_date` | date | Student is 2–24 years old on Sept 30 of the school year. |
| `entry_date` | date | Within July 1 – June 30 of the school year. |
| `exit_date` | date or blank | Blank if still enrolled. On or after `entry_date`. |
| `exit_code` | code or blank | Required when `exit_date` is set. See below. |
| `days_enrolled` | whole number | Days on the school's roll this year. |
| `days_present` | whole number | ≤ `days_enrolled`. |
| `days_absent_excused` | whole number | |
| `days_absent_unexcused` | whole number | present + excused + unexcused = enrolled. |
| `at_risk` | `Y`/`N` | |
| `sped` | `Y`/`N` | Has an IEP. |
| `ell` | `Y`/`N` | English learner. |

## Exit codes

| Code | Meaning |
|------|---------|
| T1 | Transferred to another DC public or charter school |
| T2 | Transferred out of DC |
| T3 | Transferred to private school |
| G1 | Graduated |
| D1 | Dropped out |
| X1 | Deceased |
| O1 | Other |

## Prior-year counts (optional)

A JSON object mapping `school_id` to last year's student count, used by
check G04:

```json
{"101": 412, "102": 288}
```

## Where these values live in code

All reference values (grades, typical ages, exit codes, the 10% chronic
absence threshold) are in [`lea_validator/schema.py`](../lea_validator/schema.py).
Changing the spec should mean editing that file, then the tests.
