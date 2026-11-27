from pathlib import Path

from lea_validator.docs import render_check_docs

DOCS = Path(__file__).resolve().parents[1] / "docs" / "checks.md"


def test_check_docs_are_up_to_date():
    assert DOCS.read_text() == render_check_docs(), (
        "docs/checks.md is stale; run: python -m lea_validator.docs > docs/checks.md"
    )
