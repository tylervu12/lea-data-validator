"""Enrollment checks: do the dates and codes describe a believable enrollment?"""

from __future__ import annotations

from typing import List

import pandas as pd

from lea_validator import schema
from lea_validator.checks.base import Submission, check, row_findings
from lea_validator.models import Finding, Severity

# Allowed distance from the typical age for a grade before we ask the LEA to
# confirm. Retention is common, acceleration is rare, so the band is lopsided.
AGE_BELOW_TOLERANCE = 1
AGE_ABOVE_TOLERANCE = 2
MIN_PLAUSIBLE_AGE = 2
MAX_PLAUSIBLE_AGE = 24


def age_on(birth: pd.Series, ref: pd.Timestamp) -> pd.Series:
    """Whole years of age on ``ref`` for each birth date (NaN if unknown)."""
    years = ref.year - birth.dt.year
    had_birthday = (birth.dt.month < ref.month) | (
        (birth.dt.month == ref.month) & (birth.dt.day <= ref.day)
    )
    return years - (~had_birthday).astype(int)


@check(
    code="E01",
    name="Exit date is on or after entry date",
    category="Enrollment",
    severity=Severity.ERROR,
    description="A student cannot leave a school before they enrolled.",
    how_to_fix="Check whether the entry and exit dates were swapped or mistyped.",
)
def exit_after_entry(sub: Submission) -> List[Finding]:
    entry, exit_ = sub.dates["entry_date"], sub.dates["exit_date"]
    bad = entry.notna() & exit_.notna() & (exit_ < entry)
    return row_findings(
        sub,
        bad,
        "E01",
        lambda r: f"Exit date {r['exit_date']} is before entry date {r['entry_date']}.",
        column="exit_date",
    )


@check(
    code="E02",
    name="Exit date and exit code go together",
    category="Enrollment",
    severity=Severity.ERROR,
    description="If a student exited, both exit_date and a valid exit_code are filled in. If not, both are blank. Valid codes: "
    + ", ".join(f"{k} ({v})" for k, v in schema.EXIT_CODES.items())
    + ".",
    how_to_fix="Add the missing exit_date or exit_code, or clear both if the student is still enrolled.",
)
def exit_code_consistent(sub: Submission) -> List[Finding]:
    has_date = sub.raw["exit_date"].str.strip() != ""
    code = sub.raw["exit_code"].str.strip()
    has_code = code != ""
    findings = row_findings(
        sub, has_date & ~has_code, "E02",
        lambda r: f"Student exited on {r['exit_date']} but exit_code is blank.", column="exit_code",
    )
    findings += row_findings(
        sub, has_code & ~has_date, "E02",
        lambda r: f"exit_code '{r['exit_code']}' is filled in but exit_date is blank.", column="exit_date",
    )
    findings += row_findings(
        sub, has_code & ~code.isin(list(schema.EXIT_CODES)), "E02",
        lambda r: f"'{r['exit_code']}' is not a valid exit code.", column="exit_code",
    )
    return findings


@check(
    code="E03",
    name="Dates fall inside the school year",
    category="Enrollment",
    severity=Severity.WARNING,
    description="entry_date and exit_date fall between July 1 and June 30 of the school year being submitted.",
    how_to_fix="Confirm the date. If the student enrolled in a prior year, use the first day of this school year as entry_date.",
)
def dates_in_school_year(sub: Submission) -> List[Finding]:
    start, end = schema.school_year_bounds(sub.school_year)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    findings: List[Finding] = []
    for col in ("entry_date", "exit_date"):
        d = sub.dates[col]
        bad = d.notna() & ((d < start) | (d > end))
        findings += row_findings(
            sub, bad, "E03",
            lambda r, c=col: f"{c} {r[c]} is outside the {sub.school_year} school year.",
            column=col,
        )
    return findings


@check(
    code="E04",
    name="Birth date is plausible",
    category="Enrollment",
    severity=Severity.ERROR,
    description=f"Students are between {MIN_PLAUSIBLE_AGE} and {MAX_PLAUSIBLE_AGE} years old on September 30.",
    how_to_fix="Check the birth year. A common cause is entering today's date or the entry date by mistake.",
)
def plausible_birth_date(sub: Submission) -> List[Finding]:
    ref = pd.Timestamp(schema.age_reference_date(sub.school_year))
    age = age_on(sub.dates["birth_date"], ref)
    bad = age.notna() & ((age < MIN_PLAUSIBLE_AGE) | (age > MAX_PLAUSIBLE_AGE))
    return row_findings(
        sub, bad, "E04",
        lambda r: f"Birth date {r['birth_date']} makes this student {int(age[r.name])} on Sept 30.",
        column="birth_date",
    )


@check(
    code="E05",
    name="Age matches grade",
    category="Enrollment",
    severity=Severity.WARNING,
    description=f"A student's age on September 30 is within {AGE_BELOW_TOLERANCE} year below or {AGE_ABOVE_TOLERANCE} years above the typical age for their grade.",
    how_to_fix="Confirm the grade and birth date. Retained or accelerated students are fine; just confirm them.",
)
def age_matches_grade(sub: Submission) -> List[Finding]:
    ref = pd.Timestamp(schema.age_reference_date(sub.school_year))
    age = age_on(sub.dates["birth_date"], ref)
    expected = sub.raw["grade"].str.strip().map(schema.EXPECTED_AGE)
    plausible = (age >= MIN_PLAUSIBLE_AGE) & (age <= MAX_PLAUSIBLE_AGE)  # E04 covers the rest
    off = (age < expected - AGE_BELOW_TOLERANCE) | (age > expected + AGE_ABOVE_TOLERANCE)
    bad = age.notna() & expected.notna() & plausible & off
    return row_findings(
        sub, bad, "E05",
        lambda r: f"Student is {int(age[r.name])} on Sept 30 but enrolled in grade {r['grade']} "
        f"(typical age {schema.EXPECTED_AGE[r['grade'].strip()]}).",
        column="grade",
    )
