"""Core data structures shared by every check and by the report."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    """How serious a finding is.

    ERROR   - the record cannot be loaded as submitted; the LEA must fix it.
    WARNING - the record may be correct but is unusual; the LEA must confirm it.
    """

    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class CheckSpec:
    """Metadata describing one validation rule."""

    code: str
    name: str
    category: str
    severity: Severity
    description: str
    how_to_fix: str

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class Finding:
    """One problem found in one row (or one school, for aggregate checks).

    ``row`` is the 1-based row number as the LEA sees it in a spreadsheet
    (header is row 1, so the first data row is row 2). It is ``None`` for
    school-level findings.
    """

    code: str
    severity: Severity
    message: str
    row: Optional[int] = None
    student_id: Optional[str] = None
    school_id: Optional[str] = None
    column: Optional[str] = None
    value: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class Report:
    """The result of validating one submission file."""

    school_year: str
    row_count: int
    school_count: int
    findings: List[Finding] = field(default_factory=list)
    checks_run: List[CheckSpec] = field(default_factory=list)
    school_summary: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity is Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity is Severity.WARNING)

    @property
    def status(self) -> str:
        """``fail`` if any error, ``review`` if only warnings, else ``pass``."""
        if self.error_count:
            return "fail"
        if self.warning_count:
            return "review"
        return "pass"

    def findings_by_check(self) -> List[Dict[str, Any]]:
        """One entry per check that ran, with its findings attached."""
        grouped: Dict[str, List[Finding]] = {}
        for f in self.findings:
            grouped.setdefault(f.code, []).append(f)
        out = []
        for spec in self.checks_run:
            hits = grouped.get(spec.code, [])
            entry = spec.to_dict()
            entry["count"] = len(hits)
            entry["findings"] = [h.to_dict() for h in hits]
            out.append(entry)
        return out

    def to_dict(self) -> Dict[str, Any]:
        return {
            "school_year": self.school_year,
            "status": self.status,
            "row_count": self.row_count,
            "school_count": self.school_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "checks": self.findings_by_check(),
            "schools": self.school_summary,
        }
