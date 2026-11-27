import json

import pytest

from conftest import make_rows
from lea_validator.cli import main


@pytest.fixture
def csv_file(tmp_path):
    def write(df):
        p = tmp_path / "sub.csv"
        df.to_csv(p, index=False)
        return str(p)

    return write


def test_pass_exit_code(csv_file, capsys):
    assert main([csv_file(make_rows({})), "--school-year", "2025-26"]) == 0
    assert "Status: PASS" in capsys.readouterr().out


def test_fail_exit_code(csv_file):
    assert main([csv_file(make_rows({"grade": "1"})), "--school-year", "2025-26"]) == 1


def test_review_exit_code(csv_file):
    assert main([csv_file(make_rows({"entry_date": "2025-06-30"})), "--school-year", "2025-26"]) == 2


def test_json_output(csv_file, capsys):
    main([csv_file(make_rows({})), "--school-year", "2025-26", "--format", "json"])
    assert json.loads(capsys.readouterr().out)["status"] == "pass"


def test_csv_output(csv_file, capsys):
    main([csv_file(make_rows({"grade": "1"})), "--school-year", "2025-26", "--format", "csv"])
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("code,severity,row") and lines[1].startswith("S04,error,2")


def test_prior_counts_file(csv_file, tmp_path, capsys):
    prior = tmp_path / "prior.json"
    prior.write_text('{"101": 10}')
    assert main([csv_file(make_rows({})), "--school-year", "2025-26", "--prior-counts", str(prior)]) == 2


def test_unreadable_file(tmp_path, capsys):
    p = tmp_path / "empty.csv"
    p.write_text("")
    assert main([str(p), "--school-year", "2025-26"]) == 3
    assert "empty" in capsys.readouterr().err
