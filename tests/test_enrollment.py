import pandas as pd
import pytest

from conftest import make_rows, run_check
from lea_validator.checks.enrollment import age_on


def test_age_on_counts_birthday_correctly():
    births = pd.to_datetime(pd.Series(["2017-09-30", "2017-10-01", "2017-01-15"]))
    ref = pd.Timestamp("2025-09-30")
    assert age_on(births, ref).tolist() == [8, 7, 8]


class TestExitAfterEntry:
    def test_exit_before_entry_is_an_error(self):
        f = run_check("E01", make_rows({"exit_date": "2025-08-01", "exit_code": "T1"}))
        assert len(f) == 1 and f[0].severity.value == "error"

    def test_same_day_entry_and_exit_is_allowed(self):
        assert run_check("E01", make_rows({"exit_date": "2025-08-25", "exit_code": "T1"})) == []


class TestExitCode:
    def test_exit_date_without_code(self):
        f = run_check("E02", make_rows({"exit_date": "2026-01-16"}))
        assert len(f) == 1 and f[0].column == "exit_code"

    def test_code_without_exit_date(self):
        f = run_check("E02", make_rows({"exit_code": "T1"}))
        assert len(f) == 1 and f[0].column == "exit_date"

    def test_unknown_code(self):
        f = run_check("E02", make_rows({"exit_date": "2026-01-16", "exit_code": "ZZ"}))
        assert len(f) == 1 and "ZZ" in f[0].message

    def test_valid_exit(self):
        assert run_check("E02", make_rows({"exit_date": "2026-01-16", "exit_code": "T2"})) == []


class TestSchoolYearWindow:
    @pytest.mark.parametrize("col,value", [("entry_date", "2025-06-30"), ("exit_date", "2026-07-01")])
    def test_outside_window_warns(self, col, value):
        row = {col: value}
        if col == "exit_date":
            row["exit_code"] = "T1"
        f = run_check("E03", make_rows(row))
        assert len(f) == 1 and f[0].severity.value == "warning" and f[0].column == col

    def test_summer_start_inside_window(self):
        assert run_check("E03", make_rows({"entry_date": "2025-07-01"})) == []


class TestBirthDate:
    def test_infant_is_implausible(self):
        f = run_check("E04", make_rows({"birth_date": "2025-08-25"}))
        assert len(f) == 1 and "0 on Sept 30" in f[0].message

    def test_thirty_year_old_is_implausible(self):
        assert len(run_check("E04", make_rows({"birth_date": "1995-01-01"}))) == 1

    def test_unparseable_birth_date_is_left_to_s05(self):
        assert run_check("E04", make_rows({"birth_date": "not a date"})) == []


class TestAgeForGrade:
    def test_far_too_old_warns(self):
        f = run_check("E05", make_rows({"birth_date": "2011-03-14"}))  # 14 in grade 03
        assert len(f) == 1 and f[0].severity.value == "warning"

    def test_one_year_retained_is_fine(self):
        assert run_check("E05", make_rows({"birth_date": "2016-05-01"})) == []  # 9 in grade 03

    def test_two_years_young_warns(self):
        assert len(run_check("E05", make_rows({"birth_date": "2019-05-01"}))) == 1  # 6 in grade 03

    def test_adult_program_is_skipped(self):
        assert run_check("E05", make_rows({"grade": "AO", "birth_date": "2003-01-01"})) == []

    def test_implausible_ages_are_left_to_e04(self):
        assert run_check("E05", make_rows({"birth_date": "2025-08-25"})) == []
