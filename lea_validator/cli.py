"""Command-line entry point.

    python -m lea_validator data/samples/submission_with_errors.csv --school-year 2025-26

Exit codes: 0 pass, 1 errors found, 2 warnings only, 3 file unreadable.
This lets the validator gate a pipeline step (Airflow, CI) without parsing
output.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import List, Optional

from lea_validator.runner import SubmissionError, validate_csv

EXIT_CODES = {"pass": 0, "fail": 1, "review": 2}


def format_text(report) -> str:
    lines = [
        f"School year: {report.school_year}",
        f"Rows: {report.row_count:,}   Schools: {report.school_count}",
        f"Status: {report.status.upper()}   Errors: {report.error_count}   Warnings: {report.warning_count}",
        "",
    ]
    for chk in report.findings_by_check():
        mark = "OK " if chk["count"] == 0 else ("ERR" if chk["severity"] == "error" else "WRN")
        lines.append(f"[{mark}] {chk['code']} {chk['name']}: {chk['count']}")
        for f in chk["findings"][:5]:
            where = f"row {f['row']}" if f["row"] else f"school {f['school_id']}"
            lines.append(f"        {where}: {f['message']}")
        if chk["count"] > 5:
            lines.append(f"        ... and {chk['count'] - 5} more")
    return "\n".join(lines)


def write_findings_csv(report, out) -> None:
    fields = ["code", "severity", "row", "school_id", "student_id", "column", "value", "message"]
    w = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for f in report.findings:
        w.writerow(f.to_dict())


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="lea_validator", description="Validate an LEA enrollment and attendance submission.")
    p.add_argument("file", type=Path, help="Submission CSV")
    p.add_argument("--school-year", required=True, help="School year, e.g. 2025-26")
    p.add_argument("--prior-counts", type=Path, help="JSON file of {school_id: prior-year student count}")
    p.add_argument("--format", choices=["text", "json", "csv"], default="text")
    args = p.parse_args(argv)

    prior = json.loads(args.prior_counts.read_text()) if args.prior_counts else None
    try:
        report = validate_csv(args.file.read_text(encoding="utf-8-sig"), args.school_year, prior)
    except (SubmissionError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif args.format == "csv":
        write_findings_csv(report, sys.stdout)
    else:
        print(format_text(report))
    return EXIT_CODES[report.status]


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
