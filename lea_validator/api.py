"""Framework-free request handling for the web API.

The Vercel functions in ``api/`` are thin wrappers around these functions,
so the request logic can be unit-tested without a server.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Tuple

from lea_validator import __version__
from lea_validator.checks import CHECKS
from lea_validator.runner import SubmissionError, validate_csv

MAX_BODY_BYTES = 4 * 1024 * 1024  # Vercel's request body limit is 4.5 MB
MAX_FINDINGS_PER_CHECK = 250
SCHOOL_YEAR_RE = re.compile(r"^\d{4}-\d{2}$")

Response = Tuple[int, Dict[str, Any]]


def _error(status: int, message: str) -> Response:
    return status, {"error": message}


def list_checks() -> Response:
    return 200, {"version": __version__, "checks": [c.spec.to_dict() for c in CHECKS]}


def handle_validate(body: bytes) -> Response:
    """Validate a JSON request: ``{"csv": str, "school_year": str, "prior_counts": {..}?}``."""
    if len(body) > MAX_BODY_BYTES:
        return _error(413, "File is larger than 4 MB. Split it by school and validate each part.")
    try:
        payload = json.loads(body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _error(400, "Request body must be JSON.")
    if not isinstance(payload, dict):
        return _error(400, "Request body must be a JSON object.")

    csv_text = payload.get("csv")
    school_year = payload.get("school_year", "")
    prior = payload.get("prior_counts")

    if not isinstance(csv_text, str):
        return _error(400, "'csv' must be the file contents as a string.")
    if not isinstance(school_year, str) or not SCHOOL_YEAR_RE.match(school_year):
        return _error(400, "'school_year' must look like 2025-26.")
    if prior is not None:
        if not isinstance(prior, dict) or not all(
            isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in prior.values()
        ):
            return _error(400, "'prior_counts' must map school_id to a whole number of students.")
        prior = {str(k): v for k, v in prior.items()}

    try:
        report = validate_csv(csv_text.lstrip("﻿"), school_year, prior)
    except SubmissionError as exc:
        return _error(422, str(exc))

    out = report.to_dict()
    for chk in out["checks"]:
        chk["truncated"] = len(chk["findings"]) > MAX_FINDINGS_PER_CHECK
        chk["findings"] = chk["findings"][:MAX_FINDINGS_PER_CHECK]
    return 200, out
