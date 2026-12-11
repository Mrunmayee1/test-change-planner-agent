import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from change_planner.llm import ClaudeLLM
from change_planner.rules import load_rules
from change_planner.sources import JsonCaseRepository, JsonTicketSource
from change_planner.spec import load_spec

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "sample_data"


@pytest.fixture
def rules():
    return load_rules(ROOT / "config" / "writing_rules.json")


@pytest.fixture
def reqs():
    return load_spec(DATA / "booking_spec_v2.txt")


@pytest.fixture
def ticket():
    return JsonTicketSource(DATA / "tickets.json").get_ticket("BOOK-142")


@pytest.fixture
def repo():
    return JsonCaseRepository(DATA / "test_repo.json")


class FakeClient:
    """Stands in for anthropic.Anthropic().messages.create. No network."""

    def __init__(self, reply="[]", error=None, in_tokens=100, out_tokens=50):
        self.messages = self
        self.calls = []
        self._reply, self._error = reply, error
        self._usage = SimpleNamespace(input_tokens=in_tokens, output_tokens=out_tokens)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self._reply)], usage=self._usage)


@pytest.fixture
def make_llm():
    def _make(reply="[]", error=None, **kw):
        client = FakeClient(reply, error, **kw)
        return ClaudeLLM(client, model="test-model"), client
    return _make
