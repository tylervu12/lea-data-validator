from conftest import make_rows, run_check


def counts(enrolled, present, excused, unexcused, **extra):
    return dict(
        days_enrolled=str(enrolled),
        days_present=str(present),
        days_absent_excused=str(excused),
        days_absent_unexcused=str(unexcused),
        **extra,
    )


class TestPresentNotOverEnrolled:
    def test_present_over_enrolled(self):
        f = run_check("A01", make_rows(counts(180, 192, 0, 0)))
        assert len(f) == 1 and "192" in f[0].message

    def test_present_equal_enrolled_is_fine(self):
        assert run_check("A01", make_rows(counts(180, 180, 0, 0))) == []

    def test_bad_numbers_are_left_to_s06(self):
        assert run_check("A01", make_rows(counts(180, "-3", 0, 0))) == []


class TestAddsUp:
    def test_mismatch(self):
        f = run_check("A02", make_rows(counts(180, 170, 6, 8)))
        assert len(f) == 1 and "184" in f[0].message

    def test_matches(self, valid_df):
        assert run_check("A02", valid_df) == []


class TestEnrollmentWindow:
    def test_spring_entrant_with_full_year_days(self):
        f = run_check("A03", make_rows(counts(175, 170, 5, 0, entry_date="2026-03-02")))
        assert len(f) == 1 and f[0].severity.value == "warning"

    def test_spring_entrant_with_matching_days(self):
        assert run_check("A03", make_rows(counts(70, 65, 5, 0, entry_date="2026-03-02"))) == []

    def test_uses_exit_date_when_present(self):
        # Aug 25 to Sep 26 is 25 weekdays; 40 enrolled days is too many.
        row = counts(40, 40, 0, 0, exit_date="2025-09-26", exit_code="T1")
        assert len(run_check("A03", make_rows(row))) == 1

    def test_exit_before_entry_is_left_to_e01(self):
        row = counts(40, 40, 0, 0, exit_date="2025-08-01", exit_code="T1")
        assert run_check("A03", make_rows(row)) == []
