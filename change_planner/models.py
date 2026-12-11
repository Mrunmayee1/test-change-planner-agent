from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Requirement:
    id: str
    title: str
    rules: list[str]  # rules[0] is the main statement, the rest are bullet rules


@dataclass
class TestCase:
    __test__ = False  # not a pytest class

    id: str
    title: str
    requirement_id: str
    rule: str  # the spec rule this test covers
    priority: str = "medium"
    preconditions: list[str] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)  # {"action": ..., "expected": ...}
    metadata: dict = field(default_factory=dict)
    status: str = "active"  # active | retired


@dataclass
class Comment:
    author: str
    created: str
    text: str


@dataclass
class Ticket:
    id: str
    summary: str
    comments: list[Comment]


@dataclass
class Change:
    kind: str  # create | update | retire | unchanged | review
    req_id: str
    rule: str | None = None  # new rule text from the spec
    old_rule: str | None = None  # rule text the existing test was written for
    test_id: str | None = None
    similarity: float | None = None


@dataclass
class Decision:
    req_id: str
    action: str  # skip | restore | no_retire | priority | note
    reason: str  # the sentence from the ticket comment
    author: str = ""
    created: str = ""
    value: str | None = None


@dataclass
class PlanItem:
    action: str  # create | update | retire | skip | unchanged | review
    req_id: str
    feature: str
    rule: str | None = None
    old_rule: str | None = None
    test_id: str | None = None
    priority: str = "medium"
    original: str = ""  # the change kind before ticket comments were applied
    reasons: list[str] = field(default_factory=list)
    existing: dict | None = None  # title + steps of the current test, for updates


@dataclass
class Plan:
    ticket_id: str
    ticket_summary: str
    spec_name: str
    campaign: str
    modes: list[str]
    items: list[PlanItem]
    decisions: list[Decision]
    interpretation_source: str
    est_input_tokens: int
    est_output_tokens: int
    batch_size: int

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for it in self.items:
            out[it.action] = out.get(it.action, 0) + 1
        return out

    def work_items(self) -> list[PlanItem]:
        return [i for i in self.items if i.action in ("create", "update")]

    def retire_items(self) -> list[PlanItem]:
        return [i for i in self.items if i.action == "retire"]
