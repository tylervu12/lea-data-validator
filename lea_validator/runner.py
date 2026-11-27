"""Load a submission, run every check, and assemble the report."""

from __future__ import annotations

import io
from typing import Dict, List, Optional

import pandas as pd

from lea_validator import schema
from lea_validator.checks import CHECKS, REGISTRY, Submission
from lea_validator.checks.school import chronic_absence_rate
from lea_validator.models import Finding, Report, Severity

MAX_ROWS = 200_000


class SubmissionError(ValueError):
    """The file cannot be read at all (not CSV, empty, too large)."""


def read_csv(text: str) -> pd.DataFrame:
    """Read CSV text with every value kept as a string.

    Keeping strings means a value like ``007`` or ``N/A`` reaches the checks
    exactly as the LEA typed it, instead of being silently converted.
    """
    if not text or not text.strip():
        raise SubmissionError("The file is empty.")
    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise SubmissionError(f"The file could not be read as CSV: {exc}") from None
    if len(df) == 0:
        raise SubmissionError("The file has a header but no student rows.")
    if len(df) > MAX_ROWS:
        raise SubmissionError(f"The file has {len(df):,} rows; the limit is {MAX_ROWS:,}.")
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def prepare(df: pd.DataFrame, school_year: str, prior_counts: Optional[Dict[str, int]] = None) -> Submission:
    """Parse dates and counts alongside the raw strings."""
    raw = df.apply(lambda s: s.str.strip())
    dates = pd.DataFrame(index=raw.index)
    for col in schema.DATE_COLUMNS:
        dates[col] = pd.to_datetime(raw.get(col, pd.Series("", index=raw.index)), format="%Y-%m-%d", errors="coerce")
    counts = pd.DataFrame(index=raw.index)
    for col in schema.COUNT_COLUMNS:
        n = pd.to_numeric(raw.get(col, pd.Series("", index=raw.index)), errors="coerce")
        # Negative or fractional counts are reported by S06; hide them from
        # the arithmetic checks so one bad value is reported once.
        counts[col] = n.where((n >= 0) & (n % 1 == 0))
    return Submission(raw=raw, dates=dates, counts=counts, school_year=school_year, prior_counts=prior_counts)


def school_summary(sub: Submission, findings: List[Finding]) -> List[Dict]:
    """Per-school row counts, issue counts and headline attendance figures."""
    raw = sub.raw
    chronic = chronic_absence_rate(sub)
    c = sub.counts
    present_rate = c["days_present"] / c["days_enrolled"].where(c["days_enrolled"] > 0)
    out = []
    for school_id, g in raw.groupby("school_id", sort=True):
        idx = g.index
        rows = set((idx + 2).tolist())
        mine = [f for f in findings if f.row in rows or (f.row is None and f.school_id == school_id)]
        errors = sum(f.severity is Severity.ERROR for f in mine)
        warnings = sum(f.severity is Severity.WARNING for f in mine)
        chronic_known = chronic[idx].dropna()
        attend_known = present_rate[idx].dropna()
        out.append({
            "school_id": school_id,
            "school_name": g["school_name"].iloc[0] if "school_name" in g else "",
            "students": int(g["student_id"].nunique()),
            "errors": errors,
            "warnings": warnings,
            "status": "fail" if errors else ("review" if warnings else "pass"),
            "attendance_rate": round(float(attend_known.mean()), 4) if len(attend_known) else None,
            "chronic_absence_rate": round(float(chronic_known.astype(float).mean()), 4) if len(chronic_known) else None,
        })
    return out


def validate_dataframe(
    df: pd.DataFrame,
    school_year: str,
    prior_counts: Optional[Dict[str, int]] = None,
) -> Report:
    """Run every check against an already-loaded DataFrame of strings."""
    schema.school_year_bounds(school_year)  # fail fast on a bad year string
    sub = prepare(df, school_year, prior_counts)

    structure_gate = REGISTRY["S01"]
    rest = [c for c in CHECKS if c is not structure_gate]
    findings = structure_gate.run(sub)
    if findings:
        # Missing columns: nothing else can run safely.
        return Report(
            school_year=school_year,
            row_count=len(df),
            school_count=0,
            findings=findings,
            checks_run=[structure_gate.spec],
        )

    for registered in rest:
        findings.extend(registered.run(sub))

    findings.sort(key=lambda f: (f.row is None, f.row or 0, f.code))
    return Report(
        school_year=school_year,
        row_count=len(df),
        school_count=int(sub.raw["school_id"].nunique()),
        findings=findings,
        checks_run=[c.spec for c in CHECKS],
        school_summary=school_summary(sub, findings),
    )


def validate_csv(
    text: str,
    school_year: str,
    prior_counts: Optional[Dict[str, int]] = None,
) -> Report:
    """Validate CSV text. Raises :class:`SubmissionError` if unreadable."""
    return validate_dataframe(read_csv(text), school_year, prior_counts)
