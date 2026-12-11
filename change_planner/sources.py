"""Ticket source and test repository.

These are deliberately small interfaces. This repo ships JSON-file implementations so the
whole workflow runs offline on synthetic data. A real issue tracker or test-management
adapter would implement the same few methods.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from .models import Comment, TestCase, Ticket


class TicketSource(Protocol):
    def get_ticket(self, ticket_id: str) -> Ticket: ...


class JsonTicketSource:
    def __init__(self, path: Path):
        self._data = json.loads(Path(path).read_text(encoding="utf-8"))

    def get_ticket(self, ticket_id: str) -> Ticket:
        if ticket_id not in self._data:
            raise KeyError(f"Ticket {ticket_id} not found. Known: {', '.join(sorted(self._data))}")
        raw = self._data[ticket_id]
        comments = [Comment(c["author"], c["created"], c["text"]) for c in raw.get("comments", [])]
        return Ticket(ticket_id, raw.get("summary", ""), comments)


class CaseRepository(Protocol):
    campaign: str

    def active_tests(self) -> list[TestCase]: ...
    def next_id(self) -> str: ...
    def add(self, case: TestCase) -> None: ...
    def replace(self, case: TestCase) -> None: ...
    def retire(self, test_id: str, ticket_id: str) -> None: ...


class JsonCaseRepository:
    """Loads a campaign from JSON. Changes stay in memory until save() is called."""

    def __init__(self, path: Path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.campaign: str = data.get("campaign", "Campaign")
        self.tests: list[TestCase] = [TestCase(**t) for t in data["tests"]]

    def active_tests(self) -> list[TestCase]:
        return [t for t in self.tests if t.status == "active"]

    def get(self, test_id: str) -> TestCase | None:
        return next((t for t in self.tests if t.id == test_id), None)

    def next_id(self) -> str:
        nums = [int(t.id.split("-")[-1]) for t in self.tests if t.id.split("-")[-1].isdigit()]
        return f"TC-{(max(nums) if nums else 0) + 1:03d}"

    def add(self, case: TestCase) -> None:
        self.tests.append(case)

    def replace(self, case: TestCase) -> None:
        for i, t in enumerate(self.tests):
            if t.id == case.id:
                self.tests[i] = case
                return
        raise KeyError(case.id)

    def retire(self, test_id: str, ticket_id: str) -> None:
        test = self.get(test_id)
        if test is None:
            raise KeyError(test_id)
        test.status = "retired"
        test.metadata["retired_by_ticket"] = ticket_id

    def save(self, path: Path) -> None:
        payload = {"campaign": self.campaign, "tests": [asdict(t) for t in self.tests]}
        Path(path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
