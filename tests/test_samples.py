"""End-to-end: the shipped sample files behave as documented."""

import json
from pathlib import Path

import pandas as pd

from lea_validator import validate_dataframe
from lea_validator.samples import (
    SCHOOL_YEAR,
    clean_submission,
    prior_year_counts,
    submission_with_errors,
    write_samples,
)

SAMPLES = Path(__file__).resolve().parents[1] / "public" / "samples"


def test_clean_sample_passes():
    report = validate_dataframe(clean_submission(), SCHOOL_YEAR, prior_year_counts())
    # Only the planted prior-year growth for school 101 should show.
    assert report.error_count == 0
    assert {f.code for f in report.findings} == {"G04"}


def test_clean_sample_passes_without_prior_counts():
    assert validate_dataframe(clean_submission(), SCHOOL_YEAR).status == "pass"


def test_every_planted_error_is_caught():
    df, manifest = submission_with_errors()
    report = validate_dataframe(df, SCHOOL_YEAR, prior_year_counts())
    found = {(f.code, str(f.row) if f.row else "") for f in report.findings}
    for item in manifest:
        assert (item["code"], item["row"]) in found, item


def test_every_check_is_exercised_by_the_error_sample():
    df, _ = submission_with_errors()
    report = validate_dataframe(df, SCHOOL_YEAR, prior_year_counts())
    fired = {f.code for f in report.findings}
    # S01 needs a broken header and G01/G02 need a broken school; both are
    # covered in unit tests rather than in the sample file.
    assert fired == {c.code for c in report.checks_run} - {"S01", "G01", "G02"}


def test_generator_is_deterministic():
    pd.testing.assert_frame_equal(clean_submission(), clean_submission())


def test_committed_samples_are_up_to_date(tmp_path):
    write_samples(tmp_path)
    for f in tmp_path.iterdir():
        assert (SAMPLES / f.name).read_text() == f.read_text(), (
            f"{f.name} is stale; run: python -m lea_validator.samples public/samples"
        )
    assert json.loads((SAMPLES / "prior_year_counts.json").read_text()) == prior_year_counts()
