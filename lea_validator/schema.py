"""The submission file layout and the reference values checks rely on.

Keeping these in one module means a change to the data spec (a new grade
code, a new exit code) is a one-line edit, not a hunt through every check.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Tuple

# Columns every submission must contain, in the documented order.
REQUIRED_COLUMNS: List[str] = [
    "student_id",
    "school_id",
    "school_name",
    "grade",
    "birth_date",
    "entry_date",
    "exit_date",
    "exit_code",
    "days_enrolled",
    "days_present",
    "days_absent_excused",
    "days_absent_unexcused",
    "at_risk",
    "sped",
    "ell",
]

DATE_COLUMNS: List[str] = ["birth_date", "entry_date", "exit_date"]

# exit_date is blank for students still enrolled, so it may be empty.
OPTIONAL_VALUE_COLUMNS: List[str] = ["exit_date", "exit_code"]

COUNT_COLUMNS: List[str] = [
    "days_enrolled",
    "days_present",
    "days_absent_excused",
    "days_absent_unexcused",
]

FLAG_COLUMNS: List[str] = ["at_risk", "sped", "ell"]
VALID_FLAGS = {"Y", "N"}

GRADES: List[str] = [
    "PK3", "PK4", "K",
    "01", "02", "03", "04", "05", "06",
    "07", "08", "09", "10", "11", "12",
    "AO",  # adult / alternative program
]

# Typical age on September 30 for each grade. Age-grade checks allow a
# tolerance on either side (see checks.enrollment).
EXPECTED_AGE: Dict[str, int] = {
    "PK3": 3, "PK4": 4, "K": 5,
    "01": 6, "02": 7, "03": 8, "04": 9, "05": 10, "06": 11,
    "07": 12, "08": 13, "09": 14, "10": 15, "11": 16, "12": 17,
}

EXIT_CODES: Dict[str, str] = {
    "T1": "Transferred to another DC public or charter school",
    "T2": "Transferred out of DC",
    "T3": "Transferred to private school",
    "G1": "Graduated",
    "D1": "Dropped out",
    "X1": "Deceased",
    "O1": "Other",
}

# Share of enrolled days a student must miss to count as chronically absent.
CHRONIC_ABSENCE_THRESHOLD = 0.10


def school_year_bounds(school_year: str) -> Tuple[date, date]:
    """Return (first allowed date, last allowed date) for ``"YYYY-YY"``.

    The window runs July 1 through June 30 so summer-start programs are not
    flagged.

    >>> school_year_bounds("2025-26")
    (datetime.date(2025, 7, 1), datetime.date(2026, 6, 30))
    """
    try:
        start_year = int(school_year.split("-")[0])
    except (ValueError, IndexError):
        raise ValueError(
            f"school_year must look like '2025-26', got {school_year!r}"
        ) from None
    return date(start_year, 7, 1), date(start_year + 1, 6, 30)


def age_reference_date(school_year: str) -> date:
    """September 30 of the school year, the date age-for-grade is measured."""
    start, _ = school_year_bounds(school_year)
    return date(start.year, 9, 30)
