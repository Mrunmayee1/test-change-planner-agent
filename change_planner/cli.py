from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable

from .executor import execute
from .llm import get_llm
from .planner import build_plan, plan_to_dict, render_plan
from .reconcile import reconcile
from .rules import load_rules
from .sources import JsonCaseRepository, JsonTicketSource
from .spec import load_spec
from .writer import ClaudeWriter, TemplateWriter


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="change_planner", description="Plan and write test changes from a spec and a ticket.")
    p.add_argument("--spec", type=Path, required=True, help="Spec file (.pdf, .txt or .md)")
    p.add_argument("--ticket", required=True, help="Ticket id, e.g. BOOK-142")
    p.add_argument("--tickets", type=Path, default=Path("sample_data/tickets.json"), help="Ticket JSON (mock source)")
    p.add_argument("--repo", type=Path, default=Path("sample_data/test_repo.json"), help="Test repository JSON (mock)")
    p.add_argument("--rules", type=Path, default=Path("config/writing_rules.json"), help="Writing rules JSON")
    p.add_argument("--out", type=Path, default=Path("out"), help="Output folder")
    p.add_argument("--batch-size", type=int, default=3, help="Tests written per batch")
    p.add_argument("--model", help="Claude model name")
    p.add_argument("--demo", action="store_true", help="Force demo mode (no API calls)")
    p.add_argument("--plan-only", action="store_true", help="Stop after showing the plan")
    p.add_argument("--yes", action="store_true", help="Approve the plan without prompting")
    return p


def ask_approval(assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if sys.stdin.isatty():
        return input("Approve this plan and start writing? [y/N] ").strip().lower() in {"y", "yes"}
    return False  # non-interactive and no --yes: never write without approval


def main(argv: list[str] | None = None, out: Callable[[str], None] = print) -> int:
    args = build_parser().parse_args(argv)
    try:
        requirements = load_spec(args.spec)
        ticket = JsonTicketSource(args.tickets).get_ticket(args.ticket)
        repo = JsonCaseRepository(args.repo)
        rules = load_rules(args.rules if args.rules.is_file() else None)
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    llm = get_llm(args.demo, args.model)
    reconciliation = reconcile(ticket, [r.id for r in requirements], llm)
    plan = build_plan(ticket, requirements, repo, reconciliation, rules, args.spec.name, args.batch_size)

    args.out.mkdir(parents=True, exist_ok=True)
    markdown = render_plan(plan)
    (args.out / "plan.md").write_text(markdown, encoding="utf-8")
    (args.out / "plan.json").write_text(json.dumps(plan_to_dict(plan), indent=2) + "\n", encoding="utf-8")
    out(markdown)

    if args.plan_only or not plan.work_items() and not plan.retire_items():
        out(f"Plan saved to {args.out}/plan.md. No changes written.")
        return 0
    if not ask_approval(args.yes):
        out("Not approved. No changes written. Re-run with --yes (or answer y) to approve.")
        return 0

    writer = ClaudeWriter(llm) if llm else TemplateWriter()
    out(f"\nWriting in {writer.mode} mode...")
    result = execute(plan, writer, repo, rules, report=out)
    repo.save(args.out / "test_repo_updated.json")
    (args.out / "usage.json").write_text(json.dumps(
        [u.__dict__ for u in result.usages], indent=2) + "\n", encoding="utf-8")
    out(f"\nDone: {len(result.created)} created, {len(result.updated)} updated, {len(result.retired)} retired.")
    if writer.mode == "claude":
        out(f"Total tokens used: {result.total_input} in / {result.total_output} out "
            f"(plan estimated ~{plan.est_input_tokens} in / ~{plan.est_output_tokens} out).")
    out(f"Updated repository saved to {args.out}/test_repo_updated.json (the input file was not modified).")
    return 0
