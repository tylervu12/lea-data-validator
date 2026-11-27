"""Shared fixtures: a builder for small, hand-written submissions.

Each test starts from one valid row and overrides only the fields it cares
about, so a failing test points straight at the rule being exercised.
"""

from __future__ import annotations

from typing import Dict, List

import pandas as pd
import pytest

from lea_validator import schema
from lea_validator.checks import REGISTRY
from lea_validator.runner import prepare

SCHOOL_YEAR = "2025-26"

VALID_ROW: Dict[str, str] = {
    "student_id": "S0000001",
    "school_id": "101",
    "school_name": "Test PCS",
    "grade": "03",
    "birth_date": "2017-05-01",  # 8 on 2025-09-30, typical for grade 03
    "entry_date": "2025-08-25",
    "exit_date": "",
    "exit_code": "",
    "days_enrolled": "180",
    "days_present": "170",
    "days_absent_excused": "6",
    "days_absent_unexcused": "4",
    "at_risk": "N",
    "sped": "N",
    "ell": "N",
}


def make_rows(*overrides: Dict[str, str]) -> pd.DataFrame:
    """One row per override dict, each starting from VALID_ROW.

    Student IDs are made unique automatically unless a test sets them.
    """
    rows: List[Dict[str, str]] = []
    for i, o in enumerate(overrides or ({},)):
        row = dict(VALID_ROW, student_id=f"S{i + 1:07d}")
        row.update(o)
        rows.append(row)
    return pd.DataFrame(rows, columns=schema.REQUIRED_COLUMNS)


def run_check(code: str, df: pd.DataFrame, prior=None):
    """Run a single registered check against ``df``."""
    return REGISTRY[code].run(prepare(df, SCHOOL_YEAR, prior))


@pytest.fixture
def valid_df() -> pd.DataFrame:
    return make_rows({})
