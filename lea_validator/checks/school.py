"""School-level checks: patterns across a whole school that usually mean an
export problem rather than a real fact about students.

These produce one finding per school, not per row.
"""

from __future__ import annotations

from typing import List

import pandas as pd

from lea_validator import schema
from lea_validator.checks.base import Submission, check
from lea_validator.models import Finding, Severity

# Schools smaller than this are skipped: a few students can legitimately all
# share a flag or have perfect attendance.
MIN_SCHOOL_SIZE = 20
MAX_PLAUSIBLE_CHRONIC_RATE = 0.60
ENROLLMENT_CHANGE_THRESHOLD = 0.25


def chronic_absence_rate(sub: Submission) -> pd.Series:
    """Per-student True/False for chronically absent (NaN if counts missing)."""
    c = sub.counts
    absent = c["days_absent_excused"] + c["days_absent_unexcused"]
    rate = absent / c["days_enrolled"].where(c["days_enrolled"] > 0)
    return (rate >= schema.CHRONIC_ABSENCE_THRESHOLD).where(rate.notna())


def _school_finding(code: str, severity: Severity, school_id: str, message: str) -> Finding:
    return Finding(code=code, severity=severity, message=message, school_id=school_id)


@check(
    code="G01",
    name="Absences were exported",
    category="School",
    severity=Severity.WARNING,
    description=f"A school with {MIN_SCHOOL_SIZE}+ students where no student has a single absence usually means absences were left out of the export.",
    how_to_fix="Confirm the attendance export includes excused and unexcused absences.",
)
def absences_exported(sub: Submission) -> List[Finding]:
    c = sub.counts
    absent = (c["days_absent_excused"].fillna(0) + c["days_absent_unexcused"].fillna(0))
    df = pd.DataFrame({"school_id": sub.raw["school_id"], "absent": absent})
    out = []
    for school_id, g in df.groupby("school_id"):
        if len(g) >= MIN_SCHOOL_SIZE and (g["absent"] == 0).all():
            out.append(_school_finding(
                "G01", Severity.WARNING, school_id,
                f"All {len(g)} students at school {school_id} have zero absences.",
            ))
    return out


@check(
    code="G02",
    name="Chronic absenteeism rate is plausible",
    category="School",
    severity=Severity.WARNING,
    description=f"A school's chronic absenteeism rate (students missing {schema.CHRONIC_ABSENCE_THRESHOLD:.0%}+ of enrolled days) is above {MAX_PLAUSIBLE_CHRONIC_RATE:.0%}.",
    how_to_fix="Confirm days_enrolled is correct. Inflated enrollment days make absence rates look higher than they are.",
)
def chronic_rate_plausible(sub: Submission) -> List[Finding]:
    df = pd.DataFrame({"school_id": sub.raw["school_id"], "chronic": chronic_absence_rate(sub)})
    out = []
    for school_id, g in df.groupby("school_id"):
        known = g["chronic"].dropna()
        if len(known) < MIN_SCHOOL_SIZE:
            continue
        rate = known.astype(float).mean()
        if rate > MAX_PLAUSIBLE_CHRONIC_RATE:
            out.append(_school_finding(
                "G02", Severity.WARNING, school_id,
                f"{rate:.0%} of students at school {school_id} are chronically absent.",
            ))
    return out


@check(
    code="G03",
    name="Student group flags vary",
    category="School",
    severity=Severity.WARNING,
    description=f"In a school with {MIN_SCHOOL_SIZE}+ students, at_risk, sped or ell is not 'N' for every single student.",
    how_to_fix="Confirm the flag was exported. An all-N column often means the field defaulted to N.",
)
def flags_vary(sub: Submission) -> List[Finding]:
    out = []
    for school_id, g in sub.raw.groupby("school_id"):
        if len(g) < MIN_SCHOOL_SIZE:
            continue
        for col in schema.FLAG_COLUMNS:
            if (g[col].str.strip() == "N").all():
                out.append(_school_finding(
                    "G03", Severity.WARNING, school_id,
                    f"Every student at school {school_id} has {col} = N.",
                ))
    return out


@check(
    code="G04",
    name="Enrollment is in line with last year",
    category="School",
    severity=Severity.WARNING,
    description=f"A school's student count changed by no more than {ENROLLMENT_CHANGE_THRESHOLD:.0%} from the prior-year count. Runs only when prior-year counts are provided.",
    how_to_fix="Confirm all students were included, or explain the change (new grade added, campus merge).",
)
def enrollment_vs_prior(sub: Submission) -> List[Finding]:
    if not sub.prior_counts:
        return []
    current = sub.raw.groupby("school_id")["student_id"].nunique()
    out = []
    for school_id, prior in sub.prior_counts.items():
        if not prior:
            continue
        now = int(current.get(school_id, 0))
        change = (now - prior) / prior
        if abs(change) > ENROLLMENT_CHANGE_THRESHOLD:
            out.append(_school_finding(
                "G04", Severity.WARNING, school_id,
                f"School {school_id} has {now} students, {change:+.0%} vs {prior} last year.",
            ))
    return out
