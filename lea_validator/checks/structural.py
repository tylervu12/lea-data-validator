"""Structural checks: is the file shaped and typed the way the spec says?

These run first. If required columns are missing the runner stops after
S01, because every later check assumes those columns exist.
"""

from __future__ import annotations

from typing import List

import pandas as pd

from lea_validator import schema
from lea_validator.checks.base import Submission, check, row_findings
from lea_validator.models import Finding, Severity


@check(
    code="S01",
    name="Required columns present",
    category="Structure",
    severity=Severity.ERROR,
    description="Every column in the submission template must be in the file header.",
    how_to_fix="Download the current template and copy your data into it. Column names must match exactly.",
)
def required_columns(sub: Submission) -> List[Finding]:
    missing = [c for c in schema.REQUIRED_COLUMNS if c not in sub.raw.columns]
    return [
        Finding(
            code="S01",
            severity=Severity.ERROR,
            message=f"Column '{col}' is missing from the file header.",
            column=col,
        )
        for col in missing
    ]


@check(
    code="S02",
    name="Required values filled in",
    category="Structure",
    severity=Severity.ERROR,
    description="Every required field has a value. Only exit_date and exit_code may be blank (for students still enrolled).",
    how_to_fix="Fill in the blank field from your student information system.",
)
def required_values(sub: Submission) -> List[Finding]:
    findings: List[Finding] = []
    for col in schema.REQUIRED_COLUMNS:
        if col in schema.OPTIONAL_VALUE_COLUMNS:
            continue
        blank = sub.raw[col].str.strip() == ""
        findings += row_findings(
            sub, blank, "S02", lambda r, c=col: f"'{c}' is blank.", column=col
        )
    return findings


@check(
    code="S03",
    name="No duplicate students in a school",
    category="Structure",
    severity=Severity.ERROR,
    description="A student appears at most once per school, unless the enrollments do not overlap (a student who left and came back).",
    how_to_fix="Remove the duplicate row, or set the exit_date on the earlier enrollment.",
)
def duplicate_students(sub: Submission) -> List[Finding]:
    has_id = sub.raw["student_id"].str.strip() != ""
    df = pd.DataFrame(
        {
            "school_id": sub.raw["school_id"],
            "student_id": sub.raw["student_id"],
            "entry": sub.dates["entry_date"],
            "exit": sub.dates["exit_date"],
        }
    )[has_id].sort_values(["school_id", "student_id", "entry"])
    keys = ["school_id", "student_id"]
    prev_exit = df.groupby(keys)["exit"].shift()
    is_repeat = df.groupby(keys).cumcount() > 0
    # A repeat enrollment overlaps when the previous one has no exit date
    # (still open) or exits on/after this one's entry date.
    overlap = is_repeat & (prev_exit.isna() | (df["entry"] <= prev_exit))
    mask = pd.Series(False, index=sub.raw.index)
    mask[overlap[overlap].index] = True
    return row_findings(
        sub,
        mask,
        "S03",
        lambda r: f"Student {r['student_id']} has an overlapping enrollment at school {r['school_id']}.",
        column="student_id",
    )


@check(
    code="S04",
    name="Valid grade code",
    category="Structure",
    severity=Severity.ERROR,
    description="grade is one of: " + ", ".join(schema.GRADES) + ".",
    how_to_fix="Use two-digit grades (01-12), K, PK3, PK4, or AO. '1' should be '01'.",
)
def valid_grade(sub: Submission) -> List[Finding]:
    g = sub.raw["grade"].str.strip()
    bad = (g != "") & ~g.isin(schema.GRADES)
    return row_findings(
        sub, bad, "S04", lambda r: f"Grade '{r['grade']}' is not a valid grade code.", column="grade"
    )


@check(
    code="S05",
    name="Dates are valid",
    category="Structure",
    severity=Severity.ERROR,
    description="birth_date, entry_date and exit_date are real calendar dates in YYYY-MM-DD format.",
    how_to_fix="Re-export dates as YYYY-MM-DD (for example 2025-08-25).",
)
def valid_dates(sub: Submission) -> List[Finding]:
    findings: List[Finding] = []
    for col in schema.DATE_COLUMNS:
        typed = sub.raw[col].str.strip() != ""
        bad = typed & sub.dates[col].isna()
        findings += row_findings(
            sub, bad, "S05", lambda r, c=col: f"'{r[c]}' in {c} is not a valid YYYY-MM-DD date.", column=col
        )
    return findings


@check(
    code="S06",
    name="Day counts are whole, non-negative numbers",
    category="Structure",
    severity=Severity.ERROR,
    description="days_enrolled, days_present and both absence columns are whole numbers of 0 or more.",
    how_to_fix="Replace text, decimals or negative numbers with the correct whole-day count.",
)
def valid_counts(sub: Submission) -> List[Finding]:
    findings: List[Finding] = []
    for col in schema.COUNT_COLUMNS:
        typed = sub.raw[col].str.strip() != ""
        n = sub.counts[col]
        bad = typed & (n.isna() | (n < 0) | (n % 1 != 0))
        findings += row_findings(
            sub, bad, "S06", lambda r, c=col: f"'{r[c]}' in {c} is not a whole number of 0 or more.", column=col
        )
    return findings


@check(
    code="S07",
    name="Y/N flags are Y or N",
    category="Structure",
    severity=Severity.ERROR,
    description="at_risk, sped and ell contain only Y or N.",
    how_to_fix="Replace values like 'Yes', 'TRUE' or '1' with Y, and 'No', 'FALSE' or '0' with N.",
)
def valid_flags(sub: Submission) -> List[Finding]:
    findings: List[Finding] = []
    for col in schema.FLAG_COLUMNS:
        v = sub.raw[col].str.strip()
        bad = (v != "") & ~v.isin(schema.VALID_FLAGS)
        findings += row_findings(
            sub, bad, "S07", lambda r, c=col: f"'{r[c]}' in {c} must be Y or N.", column=col
        )
    return findings
