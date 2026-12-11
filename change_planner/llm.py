"""Thin wrapper around the Claude API so everything else can be tested with a fake client."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

DEFAULT_MODEL = "claude-sonnet-5-5"  # override with --model or PLANNER_MODEL


@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int


class ClaudeLLM:
    def __init__(self, client: Any, model: str = DEFAULT_MODEL):
        self.client = client
        self.model = model

    def complete(self, system: str, user: str, max_tokens: int = 1000) -> LLMResult:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        usage = getattr(response, "usage", None)
        return LLMResult(
            text,
            int(getattr(usage, "input_tokens", 0) or 0),
            int(getattr(usage, "output_tokens", 0) or 0),
        )


def get_llm(force_demo: bool = False, model: str | None = None) -> ClaudeLLM | None:
    """Return a Claude wrapper, or None for demo mode (no key, no SDK, or --demo)."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if force_demo or not key:
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return ClaudeLLM(anthropic.Anthropic(api_key=key), model or os.environ.get("PLANNER_MODEL") or DEFAULT_MODEL)


def extract_json(text: str, opener: str = "{", closer: str = "}"):
    import json

    start, end = text.find(opener), text.rfind(closer)
    if start == -1 or end <= start:
        raise ValueError("no JSON in model response")
    return json.loads(text[start : end + 1])
