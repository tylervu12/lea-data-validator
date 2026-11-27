import pytest

from conftest import SCHOOL_YEAR, make_rows
from lea_validator import CHECKS, validate_csv, validate_dataframe
from lea_validator.runner import MAX_ROWS, SubmissionError, read_csv


def test_checks_run_in_category_order():
    prefixes = [c.spec.code[0] for c in CHECKS]
    assert prefixes == sorted(prefixes, key="SEAG".index)
    assert CHECKS[0].spec.code == "S01"


def test_every_check_has_documentation():
    for c in CHECKS:
        assert c.spec.description and c.spec.how_to_fix, c.spec.code


def test_clean_submission_passes(valid_df):
    report = validate_dataframe(valid_df, SCHOOL_YEAR)
    assert report.status == "pass"
    assert report.row_count == 1 and report.school_count == 1
    assert len(report.checks_run) == len(CHECKS)


def test_missing_columns_stops_after_s01():
    report = validate_dataframe(make_rows({}).drop(columns=["grade"]), SCHOOL_YEAR)
    assert report.status == "fail"
    assert [c.code for c in report.checks_run] == ["S01"]
    assert report.school_summary == []


def test_warning_only_is_review():
    report = validate_dataframe(make_rows({"entry_date": "2025-06-30"}), SCHOOL_YEAR)
    assert report.status == "review" and report.warning_count == 1 and report.error_count == 0


def test_school_summary_attributes_findings():
    df = make_rows({}, {"school_id": "102", "grade": "1"})
    report = validate_dataframe(df, SCHOOL_YEAR)
    by_school = {s["school_id"]: s for s in report.school_summary}
    assert by_school["101"]["status"] == "pass"
    assert by_school["102"]["status"] == "fail" and by_school["102"]["errors"] == 1
    assert by_school["101"]["attendance_rate"] == pytest.approx(170 / 180, abs=1e-4)


def test_findings_sorted_by_row_with_school_findings_last():
    df = make_rows(*([{}] * 20))
    df.loc[5, "grade"] = "1"
    df.loc[2, "sped"] = "Yes"
    report = validate_dataframe(df, SCHOOL_YEAR)
    rows = [f.row for f in report.findings]
    row_part = [r for r in rows if r is not None]
    assert row_part == sorted(row_part)
    assert rows[-1] is None  # G03 all-N flags


def test_report_to_dict_shape(valid_df):
    d = validate_dataframe(valid_df, SCHOOL_YEAR).to_dict()
    assert set(d) >= {"status", "row_count", "error_count", "warning_count", "checks", "schools"}
    assert {"code", "severity", "count", "findings"} <= set(d["checks"][0])


def test_values_are_stripped_and_headers_normalised():
    text = make_rows({}).to_csv(index=False).replace("student_id", " Student_ID ").replace(",03,", ", 03 ,")
    assert validate_csv(text, SCHOOL_YEAR).status == "pass"


@pytest.mark.parametrize("text,msg", [("", "empty"), ("student_id,grade\n", "no student rows")])
def test_unreadable_files(text, msg):
    with pytest.raises(SubmissionError, match=msg):
        read_csv(text)


def test_row_limit(monkeypatch):
    monkeypatch.setattr("lea_validator.runner.MAX_ROWS", 2)
    with pytest.raises(SubmissionError, match="limit"):
        read_csv(make_rows({}, {}, {}).to_csv(index=False))
    assert MAX_ROWS > 2


def test_bad_school_year_rejected(valid_df):
    with pytest.raises(ValueError, match="2025-26"):
        validate_dataframe(valid_df, "last year")
