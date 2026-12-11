"""Compare spec rules with existing tests and classify each difference."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .models import Change, Requirement, TestCase

SIMILARITY_THRESHOLD = 0.55  # a changed rule must still look like the old one to count as an update


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower()).rstrip(".")


def diff_requirements(
    requirements: list[Requirement], tests: list[TestCase], threshold: float = SIMILARITY_THRESHOLD
) -> list[Change]:
    by_req: dict[str, list[TestCase]] = {}
    for t in tests:
        if t.status == "active":
            by_req.setdefault(t.requirement_id, []).append(t)

    changes: list[Change] = []
    spec_ids = {r.id for r in requirements}

    for req in requirements:
        unmatched = list(by_req.get(req.id, []))
        remaining: list[str] = []

        for rule in req.rules:  # 1. exact matches are unchanged
            hit = next((t for t in unmatched if norm(t.rule) == norm(rule)), None)
            if hit:
                unmatched.remove(hit)
                changes.append(Change("unchanged", req.id, rule, hit.rule, hit.id, 1.0))
            else:
                remaining.append(rule)

        pairs = sorted(  # 2. best textual matches among the rest are updates
            ((SequenceMatcher(None, norm(r), norm(t.rule)).ratio(), i, j)
             for i, r in enumerate(remaining) for j, t in enumerate(unmatched)),
            reverse=True,
        )
        used_r: set[int] = set()
        used_t: set[int] = set()
        for score, i, j in pairs:
            if score < threshold:
                break
            if i in used_r or j in used_t:
                continue
            used_r.add(i)
            used_t.add(j)
            changes.append(Change("update", req.id, remaining[i], unmatched[j].rule, unmatched[j].id, round(score, 2)))

        for i, rule in enumerate(remaining):  # 3. leftovers: new rules / removed rules
            if i not in used_r:
                changes.append(Change("create", req.id, rule))
        for j, test in enumerate(unmatched):
            if j not in used_t:
                changes.append(Change("retire", req.id, None, test.rule, test.id))

    for t in tests:  # tests for requirements this spec does not mention: a human decides
        if t.status == "active" and t.requirement_id not in spec_ids:
            changes.append(Change("review", t.requirement_id, None, t.rule, t.id))
    return changes
