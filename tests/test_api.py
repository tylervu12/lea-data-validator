import json

import pytest

from conftest import make_rows
from lea_validator import api


def body(**payload):
    return json.dumps(payload).encode()


def valid_csv():
    return make_rows({}).to_csv(index=False)


def test_list_checks():
    status, data = api.list_checks()
    assert status == 200
    assert data["checks"][0]["code"] == "S01"
    assert all(c["severity"] in ("error", "warning") for c in data["checks"])


def test_validate_success():
    status, data = api.handle_validate(body(csv=valid_csv(), school_year="2025-26"))
    assert status == 200 and data["status"] == "pass"
    assert all(c["truncated"] is False for c in data["checks"])


def test_strips_excel_byte_order_mark():
    status, data = api.handle_validate(body(csv="﻿" + valid_csv(), school_year="2025-26"))
    assert status == 200 and data["status"] == "pass"


def test_prior_counts_accepted_with_int_keys():
    status, data = api.handle_validate(body(csv=valid_csv(), school_year="2025-26", prior_counts={101: 10}))
    assert status == 200
    g04 = next(c for c in data["checks"] if c["code"] == "G04")
    assert g04["count"] == 1


@pytest.mark.parametrize(
    "raw,status,msg",
    [
        (b"not json", 400, "JSON"),
        (b"[1,2]", 400, "object"),
        (body(school_year="2025-26"), 400, "csv"),
        (body(csv="a,b", school_year="2025"), 400, "school_year"),
        (body(csv="a,b", school_year="2025-26", prior_counts={"101": "ten"}), 400, "prior_counts"),
        (body(csv="a,b", school_year="2025-26", prior_counts={"101": True}), 400, "prior_counts"),
        (body(csv="", school_year="2025-26"), 422, "empty"),
    ],
)
def test_validate_rejects_bad_requests(raw, status, msg):
    got_status, data = api.handle_validate(raw)
    assert got_status == status and msg in data["error"]


def test_body_size_limit(monkeypatch):
    monkeypatch.setattr(api, "MAX_BODY_BYTES", 10)
    status, data = api.handle_validate(body(csv=valid_csv(), school_year="2025-26"))
    assert status == 413


def test_findings_truncated(monkeypatch):
    monkeypatch.setattr(api, "MAX_FINDINGS_PER_CHECK", 2)
    csv = make_rows(*[{"grade": "1"}] * 5).to_csv(index=False)
    _, data = api.handle_validate(body(csv=csv, school_year="2025-26"))
    s04 = next(c for c in data["checks"] if c["code"] == "S04")
    assert s04["count"] == 5 and len(s04["findings"]) == 2 and s04["truncated"]
