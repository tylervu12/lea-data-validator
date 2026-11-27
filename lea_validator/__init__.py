"""LEA Submission Validator.

Validates student-level enrollment and attendance submissions from Local
Education Agencies (LEAs) before they are loaded into a data warehouse.

Typical use::

    from lea_validator import validate_csv

    report = validate_csv(open("submission.csv").read(), school_year="2025-26")
    print(report.status, report.error_count, report.warning_count)
"""

from lea_validator.checks import CHECKS
from lea_validator.models import Finding, Report, Severity
from lea_validator.runner import validate_csv, validate_dataframe

__all__ = [
    "CHECKS",
    "Finding",
    "Report",
    "Severity",
    "validate_csv",
    "validate_dataframe",
]

__version__ = "1.0.0"
