"""Writing rules: title format, limits, required metadata. Loaded from JSON so they are easy to change."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .models import TestCase

DEFAULT_RULES = {
    "area_code": "BOOK",
    "title_format": "<AREA> | <Feature> | <Scenario>",
    "title_pattern": r"^[A-Z]{2,6} \| [^|]+ \| [^|]+$",
    "max_steps": 6,
    "allowed_priorities": ["critical", "high", "medium", "low"],
    "default_priority": "medium",
    "required_metadata": ["type", "priority", "requirement", "source_ticket"],
    "style_notes": [
        "One behaviour per test.",
        "Steps are short imperative sentences; each step has an expected result.",
        "Do not repeat the title inside the steps.",
    ],
}


def load_rules(path: Path | None = None) -> dict:
    if path is None:
        return dict(DEFAULT_RULES)
    return {**DEFAULT_RULES, **json.loads(Path(path).read_text(encoding="utf-8"))}


def validate_case(case: TestCase, rules: dict) -> list[str]:
    errors: list[str] = []
    if not re.match(rules["title_pattern"], case.title or ""):
        errors.append(f"title does not match {rules['title_format']}")
    if not 1 <= len(case.steps) <= rules["max_steps"]:
        errors.append(f"needs 1 to {rules['max_steps']} steps")
    for n, step in enumerate(case.steps, 1):
        if not str(step.get("action", "")).strip() or not str(step.get("expected", "")).strip():
            errors.append(f"step {n} needs an action and an expected result")
    if case.priority not in rules["allowed_priorities"]:
        errors.append(f"priority '{case.priority}' not allowed")
    for key in rules["required_metadata"]:
        if not str(case.metadata.get(key, "")).strip():
            errors.append(f"metadata '{key}' missing")
    return errors
