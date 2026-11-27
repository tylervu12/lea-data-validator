"""Synthetic sample submissions.

All students, IDs and school names here are made up. The generator is
seeded so every run produces identical files, which lets the tests assert
that the clean file passes and that every planted error is caught.

    python -m lea_validator.samples public/samples
"""

from __future__ import annotations

import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from lea_validator import schema

SCHOOL_YEAR = "2025-26"
FIRST_DAY = date(2025, 8, 25)
LAST_DAY = date(2026, 6, 12)
INSTRUCTIONAL_DAYS = 180

SCHOOLS = [
    ("101", "Riverside Academy PCS (fictional)", ["PK3", "PK4", "K", "01", "02", "03", "04", "05"]),
    ("102", "Cedar Hill Prep PCS (fictional)", ["06", "07", "08"]),
    ("103", "Northgate STEM PCS (fictional)", ["09", "10", "11", "12"]),
]
STUDENTS_PER_SCHOOL = 80


def _weekdays(start: date, end: date) -> int:
    return int(np.busday_count(start, end + timedelta(days=1)))


def _student(rng: random.Random, sid: int, school_id: str, school_name: str, grades: List[str]) -> Dict[str, str]:
    grade = rng.choice(grades)
    age = schema.EXPECTED_AGE[grade] + rng.choice([0, 0, 0, 0, 1])
    birth = date(2025 - age, 9, 30) - timedelta(days=rng.randint(1, 360))

    entry = FIRST_DAY
    if rng.random() < 0.10:  # mid-year entrant
        entry = FIRST_DAY + timedelta(days=rng.randint(20, 150))
        while entry.weekday() >= 5:
            entry += timedelta(days=1)
    exit_date, exit_code = "", ""
    end = LAST_DAY
    if rng.random() < 0.08:  # mid-year exit
        end = entry + timedelta(days=rng.randint(30, 120))
        exit_date, exit_code = end.isoformat(), rng.choice(["T1", "T1", "T2", "T3", "O1"])

    share = _weekdays(entry, end) / _weekdays(FIRST_DAY, LAST_DAY)
    enrolled = max(1, round(INSTRUCTIONAL_DAYS * min(share, 1.0)))
    absence_rate = rng.betavariate(1.2, 14)  # mean ~8%, long right tail
    absent = min(enrolled, round(enrolled * absence_rate))
    excused = round(absent * rng.uniform(0.3, 0.7))
    unexcused = absent - excused

    return {
        "student_id": f"S{sid:07d}",
        "school_id": school_id,
        "school_name": school_name,
        "grade": grade,
        "birth_date": birth.isoformat(),
        "entry_date": entry.isoformat(),
        "exit_date": exit_date,
        "exit_code": exit_code,
        "days_enrolled": str(enrolled),
        "days_present": str(enrolled - absent),
        "days_absent_excused": str(excused),
        "days_absent_unexcused": str(unexcused),
        "at_risk": "Y" if rng.random() < 0.45 else "N",
        "sped": "Y" if rng.random() < 0.17 else "N",
        "ell": "Y" if rng.random() < 0.12 else "N",
    }


def clean_submission(seed: int = 2025) -> pd.DataFrame:
    """A submission that passes every check."""
    rng = random.Random(seed)
    rows, sid = [], 1000001
    for school_id, name, grades in SCHOOLS:
        for _ in range(STUDENTS_PER_SCHOOL):
            rows.append(_student(rng, sid, school_id, name, grades))
            sid += 1
    return pd.DataFrame(rows, columns=schema.REQUIRED_COLUMNS)


def _first(df: pd.DataFrame, school_id: str, *, open_only: bool = False, grade: str = None) -> int:
    m = df["school_id"] == school_id
    if open_only:
        m &= df["exit_date"] == ""
    if grade:
        m &= df["grade"] == grade
    return int(df.index[m][0])


def submission_with_errors(seed: int = 2025) -> Tuple[pd.DataFrame, List[Dict[str, str]]]:
    """The clean submission with one known problem planted per check.

    Returns the DataFrame and a manifest of what was planted where, so tests
    (and people reading the sample) can see exactly what should be flagged.
    """
    df = clean_submission(seed)
    manifest: List[Dict[str, str]] = []
    used = set()

    def pick(school: str, **kw) -> int:
        m = (df["school_id"] == school) & ~df.index.isin(list(used))
        if kw.get("open_only"):
            m &= df["exit_date"] == ""
        if kw.get("grade"):
            m &= df["grade"] == kw["grade"]
        if kw.get("full_year"):
            m &= df["entry_date"] == FIRST_DAY.isoformat()
        i = int(df.index[m][0])
        used.add(i)
        return i

    def plant(code: str, i: int, note: str, **changes: str) -> None:
        for col, val in changes.items():
            df.at[i, col] = val
        manifest.append({"code": code, "row": str(i + 2), "note": note})

    plant("S02", pick("101"), "student_id left blank", student_id="")
    plant("S04", pick("101", grade="01"), "grade typed as '1' instead of '01'", grade="1")
    plant("S05", pick("101"), "impossible birth date", birth_date="2015-13-40")
    plant("S07", pick("101"), "at_risk typed as 'Yes'", at_risk="Yes")
    plant("E04", pick("101"), "birth date set to the first day of school", birth_date="2025-08-25")

    i = pick("102", open_only=True, full_year=True)
    r = df.loc[i]
    plant("S06", i, "negative days_present", days_present="-3",
          days_absent_excused=str(int(r.days_enrolled) + 3 - int(r.days_absent_unexcused)))
    i = pick("102", open_only=True, full_year=True)
    plant("E01", i, "exit date before entry date", exit_date="2025-08-01", exit_code="T1")
    plant("E02", pick("102", open_only=True), "exit_date filled in, exit_code blank", exit_date="2026-01-16")
    i = pick("102")
    if df.at[i, "exit_code"] == "":
        df.at[i, "exit_date"] = "2026-02-02"
    plant("E02", i, "exit code 'ZZ' is not a valid code", exit_code="ZZ")
    plant("E03", pick("102", full_year=True), "entry date from the prior school year", entry_date="2024-08-20")

    i = pick("101", grade="03")
    plant("E05", i, "14-year-old enrolled in grade 03", birth_date="2011-03-14")

    i = pick("103", open_only=True, full_year=True)
    e = int(df.at[i, "days_enrolled"])
    plant("A01", i, "days_present larger than days_enrolled",
          days_present=str(e + 12), days_absent_excused="0", days_absent_unexcused="0")
    i = pick("103", open_only=True, full_year=True)
    plant("A02", i, "absences do not add up to days enrolled",
          days_absent_unexcused=str(int(df.at[i, "days_absent_unexcused"]) + 4))
    i = pick("103", open_only=True)
    plant("A03", i, "spring entrant reported 175 enrolled days",
          entry_date="2026-03-02", days_enrolled="175",
          days_present=str(175 - int(df.at[i, "days_absent_excused"]) - int(df.at[i, "days_absent_unexcused"])))

    # Overlapping duplicate: copy an open full-year enrollment.
    i = pick("101", open_only=True, full_year=True)
    df = pd.concat([df, df.loc[[i]]], ignore_index=True)
    manifest.append({"code": "S03", "row": str(len(df) + 1), "note": f"duplicate of row {i + 2}"})

    # School-level: Cedar Hill's ELL flag defaulted to N for everyone.
    df.loc[df["school_id"] == "102", "ell"] = "N"
    manifest.append({"code": "G03", "row": "", "note": "school 102: ell is N for every student"})

    return df, manifest


def prior_year_counts() -> Dict[str, int]:
    """Prior-year counts: school 101 grew from 60 to 80 students (+33%)."""
    return {"101": 60, "102": 82, "103": 78}


def write_samples(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_submission().to_csv(out_dir / "submission_clean.csv", index=False)
    errors, manifest = submission_with_errors()
    errors.to_csv(out_dir / "submission_with_errors.csv", index=False)
    manifest.append({"code": "G04", "row": "", "note": "school 101: 80 students vs 60 last year"})
    (out_dir / "submission_with_errors.manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out_dir / "prior_year_counts.json").write_text(json.dumps(prior_year_counts(), indent=2) + "\n")


if __name__ == "__main__":  # pragma: no cover
    write_samples(Path(sys.argv[1] if len(sys.argv) > 1 else "public/samples"))
