"""All validation checks.

Importing this package registers every check. ``CHECKS`` lists them in the
order they run: structure first, then enrollment, attendance, and school.
"""

from lea_validator.checks import attendance, enrollment, school, structural  # noqa: F401
from lea_validator.checks.base import REGISTRY, RegisteredCheck, Submission

_CATEGORY_ORDER = {"S": 0, "E": 1, "A": 2, "G": 3}

CHECKS = sorted(REGISTRY.values(), key=lambda c: (_CATEGORY_ORDER[c.spec.code[0]], c.spec.code))

__all__ = ["CHECKS", "REGISTRY", "RegisteredCheck", "Submission"]
