"""Attendance checks: do the day counts add up?"""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from lea_validator import schema
from lea_validator.checks.base import Submission, check, row_findings
from lea_validator.models import Finding, Severity

# Small allowance for half days, Saturday school, and calendar differences.
ENROLLMENT_WINDOW_SLACK_DAYS = 5


@check(
    code="A01",
    name="Days present does not exceed days enrolled",
    category="Attendance",
    severity=Severity.ERROR,
    description="A student cannot be present on more days than they were enrolled.",
    how_to_fix="Check whether days_present and days_enrolled were swapped, or recount from the attendance system.",
)
def present_le_enrolled(sub: Submission) -> List[Finding]:
    c = sub.counts
    bad = c["days_present"] > c["days_enrolled"]
    return row_findings(
        sub, bad, "A01",
        lambda r: f"days_present ({r['days_present']}) is more than days_enrolled ({r['days_enrolled']}).",
        column="days_present",
    )


@check(
    code="A02",
    name="Attendance days add up",
    category="Attendance",
    severity=Severity.ERROR,
    description="days_present + days_absent_excused + days_absent_unexcused = days_enrolled.",
    how_to_fix="Recount the three attendance columns. A gap usually means an absence type was not exported.",
)
def attendance_adds_up(sub: Submission) -> List[Finding]:
    c = sub.counts
    total = c["days_present"] + c["days_absent_excused"] + c["days_absent_unexcused"]
    bad = total.notna() & c["days_enrolled"].notna() & (total != c["days_enrolled"])
    return row_findings(
        sub, bad, "A02",
        lambda r: f"Present + absences = {int(total[r.name])}, but days_enrolled is {r['days_enrolled']}.",
        column="days_enrolled",
    )


@check(
    code="A03",
    name="Days enrolled fits the enrollment window",
    category="Attendance",
    severity=Severity.WARNING,
    description=f"days_enrolled is no more than the weekdays between entry_date and exit_date (or June 30), plus {ENROLLMENT_WINDOW_SLACK_DAYS} days of slack.",
    how_to_fix="Confirm the entry and exit dates, or recount days enrolled for this student.",
)
def enrolled_fits_window(sub: Submission) -> List[Finding]:
    _, year_end = schema.school_year_bounds(sub.school_year)
    entry = sub.dates["entry_date"]
    end = sub.dates["exit_date"].fillna(pd.Timestamp(year_end))
    ok = entry.notna() & (end >= entry) & sub.counts["days_enrolled"].notna()
    possible = pd.Series(np.nan, index=sub.raw.index)
    if ok.any():
        possible[ok] = np.busday_count(
            entry[ok].values.astype("datetime64[D]"),
            (end[ok] + pd.Timedelta(days=1)).values.astype("datetime64[D]"),
        )
    bad = ok & (sub.counts["days_enrolled"] > possible + ENROLLMENT_WINDOW_SLACK_DAYS)
    return row_findings(
        sub, bad, "A03",
        lambda r: f"days_enrolled is {r['days_enrolled']}, but there are only {int(possible[r.name])} "
        "weekdays between entry and exit.",
        column="days_enrolled",
    )
