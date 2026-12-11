from __future__ import annotations

import math
from dataclasses import dataclass


def estimate_tokens(text: str) -> int:
    """Rough estimate (about 4 characters per token). Real usage comes from the API."""
    return max(1, math.ceil(len(text) / 4))


@dataclass
class BatchUsage:
    batch_no: int
    items: int
    input_tokens: int
    output_tokens: int
    live: bool  # True when the numbers came from the API, False in demo mode
    fallbacks: int = 0

    def line(self, total_batches: int) -> str:
        if self.live:
            tokens = f"{self.input_tokens} in / {self.output_tokens} out tokens"
        else:
            tokens = "0 tokens used (demo mode, no API call)"
        extra = f" | {self.fallbacks} used template fallback" if self.fallbacks else ""
        return f"Batch {self.batch_no}/{total_batches}: {self.items} test(s) written | {tokens}{extra}"
