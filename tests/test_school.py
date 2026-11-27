from conftest import make_rows, run_check
from lea_validator.checks.school import MIN_SCHOOL_SIZE


def school(n, **row):
    return make_rows(*[dict(row) for _ in range(n)])


class TestAbsencesExported:
    def test_large_school_with_zero_absences(self):
        df = school(MIN_SCHOOL_SIZE, days_present="180", days_absent_excused="0", days_absent_unexcused="0")
        f = run_check("G01", df)
        assert len(f) == 1 and f[0].school_id == "101" and f[0].row is None

    def test_small_school_is_skipped(self):
        df = school(MIN_SCHOOL_SIZE - 1, days_present="180", days_absent_excused="0", days_absent_unexcused="0")
        assert run_check("G01", df) == []

    def test_one_absence_is_enough(self):
        df = school(MIN_SCHOOL_SIZE, days_present="180", days_absent_excused="0", days_absent_unexcused="0")
        df.loc[0, ["days_present", "days_absent_excused"]] = ["179", "1"]
        assert run_check("G01", df) == []


class TestChronicRate:
    def test_implausibly_high_rate(self):
        df = school(MIN_SCHOOL_SIZE, days_present="100", days_absent_excused="40", days_absent_unexcused="40")
        f = run_check("G02", df)
        assert len(f) == 1 and "100%" in f[0].message

    def test_normal_rate(self):
        assert run_check("G02", school(MIN_SCHOOL_SIZE)) == []  # 10/180 = 5.6% absent each


class TestFlagsVary:
    def test_all_n_flags_each_reported(self):
        f = run_check("G03", school(MIN_SCHOOL_SIZE))
        assert sorted(x.message.split(" has ")[1] for x in f) == ["at_risk = N.", "ell = N.", "sped = N."]

    def test_a_single_y_clears_it(self):
        df = school(MIN_SCHOOL_SIZE)
        df.loc[0, ["at_risk", "sped", "ell"]] = "Y"
        assert run_check("G03", df) == []


class TestEnrollmentVsPrior:
    def test_skipped_without_prior_counts(self):
        assert run_check("G04", school(5)) == []

    def test_large_growth_warns(self):
        f = run_check("G04", school(10), prior={"101": 5})
        assert len(f) == 1 and "+100%" in f[0].message

    def test_small_change_is_fine(self):
        assert run_check("G04", school(10), prior={"101": 9}) == []

    def test_school_missing_from_submission(self):
        f = run_check("G04", school(10), prior={"101": 10, "999": 40})
        assert [x.school_id for x in f] == ["999"]

    def test_zero_prior_is_skipped(self):
        assert run_check("G04", school(10), prior={"101": 0}) == []
