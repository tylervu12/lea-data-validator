import pytest

from conftest import make_rows, run_check


def test_valid_row_passes_every_structural_check(valid_df):
    for code in ["S01", "S02", "S03", "S04", "S05", "S06", "S07"]:
        assert run_check(code, valid_df) == [], code


class TestRequiredColumns:
    def test_reports_each_missing_column(self):
        df = make_rows({}).drop(columns=["grade", "ell"])
        findings = run_check("S01", df)
        assert sorted(f.column for f in findings) == ["ell", "grade"]
        assert all(f.row is None for f in findings)

    def test_extra_columns_are_allowed(self):
        df = make_rows({}).assign(homeroom="12B")
        assert run_check("S01", df) == []


class TestRequiredValues:
    def test_blank_student_id_is_flagged(self):
        findings = run_check("S02", make_rows({"student_id": ""}))
        assert len(findings) == 1
        assert findings[0].column == "student_id"
        assert findings[0].row == 2  # first data row in a spreadsheet

    def test_whitespace_only_counts_as_blank(self):
        assert len(run_check("S02", make_rows({"grade": "   "}))) == 1

    def test_blank_exit_fields_are_allowed(self, valid_df):
        assert run_check("S02", valid_df) == []


class TestDuplicates:
    def test_two_open_enrollments_overlap(self):
        df = make_rows({"student_id": "S1"}, {"student_id": "S1"})
        findings = run_check("S03", df)
        assert [f.row for f in findings] == [3]

    def test_leave_and_return_is_not_a_duplicate(self):
        df = make_rows(
            {"student_id": "S1", "exit_date": "2025-11-14", "exit_code": "T1",
             "days_enrolled": "60", "days_present": "60", "days_absent_excused": "0", "days_absent_unexcused": "0"},
            {"student_id": "S1", "entry_date": "2026-01-05",
             "days_enrolled": "110", "days_present": "110", "days_absent_excused": "0", "days_absent_unexcused": "0"},
        )
        assert run_check("S03", df) == []

    def test_same_student_at_two_schools_is_allowed(self):
        df = make_rows({"student_id": "S1"}, {"student_id": "S1", "school_id": "102"})
        assert run_check("S03", df) == []

    def test_blank_ids_are_left_to_s02(self):
        df = make_rows({"student_id": ""}, {"student_id": ""})
        assert run_check("S03", df) == []


@pytest.mark.parametrize("grade", ["1", "13", "KG", "pk3", "Grade 3"])
def test_invalid_grade_codes(grade):
    findings = run_check("S04", make_rows({"grade": grade}))
    assert len(findings) == 1 and findings[0].value == grade


@pytest.mark.parametrize("grade", ["PK3", "PK4", "K", "01", "12", "AO"])
def test_valid_grade_codes(grade):
    assert run_check("S04", make_rows({"grade": grade})) == []


@pytest.mark.parametrize("value", ["2015-13-40", "05/01/2017", "2017-02-30", "unknown"])
def test_invalid_dates(value):
    findings = run_check("S05", make_rows({"birth_date": value}))
    assert len(findings) == 1 and findings[0].column == "birth_date"


@pytest.mark.parametrize("value", ["-3", "10.5", "ten", "1e2x"])
def test_invalid_day_counts(value):
    findings = run_check("S06", make_rows({"days_present": value}))
    assert len(findings) == 1 and findings[0].column == "days_present"


@pytest.mark.parametrize("value", ["Yes", "y", "TRUE", "1"])
def test_invalid_flags(value):
    findings = run_check("S07", make_rows({"sped": value}))
    assert len(findings) == 1 and findings[0].column == "sped"
