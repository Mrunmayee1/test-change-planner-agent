"""Write approved changes in batches and report token use after each batch."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .models import Plan
from .sources import JsonCaseRepository
from .tokens import BatchUsage
from .writer import Writer


@dataclass
class ExecutionResult:
    usages: list[BatchUsage] = field(default_factory=list)
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    retired: list[str] = field(default_factory=list)

    @property
    def total_input(self) -> int:
        return sum(u.input_tokens for u in self.usages)

    @property
    def total_output(self) -> int:
        return sum(u.output_tokens for u in self.usages)


def execute(
    plan: Plan,
    writer: Writer,
    repo: JsonCaseRepository,
    rules: dict,
    report: Callable[[str], None] = print,
) -> ExecutionResult:
    result = ExecutionResult()
    work = plan.work_items()
    size = plan.batch_size
    total = -(-len(work) // size) if work else 0

    for n in range(total):
        batch = work[n * size : (n + 1) * size]
        written = writer.write(batch, rules, plan.ticket_id)
        for item, case in zip(batch, written.cases):
            if item.action == "create":
                case.id = repo.next_id()
                repo.add(case)
                result.created.append(case.id)
            else:
                case.id = item.test_id or case.id
                case.metadata["last_changed_by_ticket"] = plan.ticket_id
                repo.replace(case)
                result.updated.append(case.id)
        usage = BatchUsage(n + 1, len(batch), written.input_tokens, written.output_tokens,
                           written.live, written.fallbacks)
        result.usages.append(usage)
        report(usage.line(total))

    for item in plan.retire_items():
        repo.retire(item.test_id, plan.ticket_id)
        result.retired.append(item.test_id)
    if result.retired:
        report(f"Retired {len(result.retired)} test(s): {', '.join(result.retired)}")
    return result
