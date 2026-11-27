"""Check registry and helpers shared across check modules.

A check is a plain function that takes a :class:`Submission` and returns a
list of :class:`Finding`. Registering it with :func:`check` attaches its
metadata so the runner, the API, and the docs all read from one source.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

import pandas as pd

from lea_validator.models import CheckSpec, Finding, Severity

CheckFn = Callable[["Submission"], List[Finding]]


@dataclass
class RegisteredCheck:
    spec: CheckSpec
    fn: CheckFn

    def run(self, submission: Submission) -> List[Finding]:
        return self.fn(submission)


REGISTRY: Dict[str, RegisteredCheck] = {}


def check(
    code: str,
    name: str,
    category: str,
    severity: Severity,
    description: str,
    how_to_fix: str,
) -> Callable[[CheckFn], CheckFn]:
    """Decorator that registers a check function under ``code``."""

    def decorator(fn: CheckFn) -> CheckFn:
        if code in REGISTRY:
            raise ValueError(f"Duplicate check code {code}")
        spec = CheckSpec(code, name, category, severity, description, how_to_fix)
        REGISTRY[code] = RegisteredCheck(spec=spec, fn=fn)
        fn.spec = spec  # type: ignore[attr-defined]
        return fn

    return decorator


@dataclass
class Submission:
    """A submission file prepared for checking.

    ``raw`` holds every value as the LEA typed it (all strings, blanks as
    ``""``) so messages can quote the original value. ``dates`` and
    ``counts`` hold parsed versions; unparseable values become ``NaT``/``NaN``
    and are reported by the structural checks, so other checks can skip them.
    """

    raw: pd.DataFrame
    dates: pd.DataFrame
    counts: pd.DataFrame
    school_year: str
    prior_counts: Optional[Dict[str, int]] = None

    @property
    def rows(self) -> pd.Series:
        """Spreadsheet row numbers (header is row 1)."""
        return pd.Series(self.raw.index + 2, index=self.raw.index)


def row_findings(
    sub: Submission,
    mask: pd.Series,
    code: str,
    message: Callable[[pd.Series], str],
    column: Optional[str] = None,
) -> List[Finding]:
    """Build one Finding per row where ``mask`` is True.

    ``message`` receives the raw row and returns the text shown to the LEA.
    """
    spec = REGISTRY[code].spec
    out: List[Finding] = []
    for idx in sub.raw.index[mask.fillna(False).astype(bool)]:
        row = sub.raw.loc[idx]
        out.append(
            Finding(
                code=code,
                severity=spec.severity,
                message=message(row),
                row=int(idx) + 2,
                student_id=row.get("student_id") or None,
                school_id=row.get("school_id") or None,
                column=column,
                value=None if column is None else str(row.get(column, "")),
            )
        )
    return out
