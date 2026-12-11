"""Build the change plan: diff the spec against existing tests, then apply ticket decisions."""
from __future__ import annotations

from dataclasses import asdict

from .diffing import diff_requirements
from .models import Decision, Plan, PlanItem, Requirement, Ticket
from .reconcile import Reconciliation, resolve
from .sources import CaseRepository
from .writer import estimate_tokens_for


def _cite(d: Decision) -> str:
    who = f"{d.author}, {d.created}" if d.author else "ticket"
    return f"{d.action} per {who}: \"{d.reason}\""


def build_plan(
    ticket: Ticket,
    requirements: list[Requirement],
    repo: CaseRepository,
    reconciliation: Reconciliation,
    rules: dict,
    spec_name: str,
    batch_size: int = 3,
) -> Plan:
    tests = repo.active_tests()
    by_id = {t.id: t for t in tests}
    titles = {r.id: r.title for r in requirements}
    state = resolve(reconciliation.decisions)
    items: list[PlanItem] = []

    for c in diff_requirements(requirements, tests):
        st = state.get(c.req_id)
        action, reasons = c.kind, []
        priority = rules["default_priority"]
        if c.test_id and c.test_id in by_id and by_id[c.test_id].priority in rules["allowed_priorities"]:
            priority = by_id[c.test_id].priority  # keep the current priority unless a comment changes it
        if st and st.priority:
            priority = st.priority.value or priority
            if c.kind in ("create", "update"):
                reasons.append(f"priority {priority} ({_cite(st.priority)})")
        if st and st.skip and c.kind in ("create", "update", "retire"):
            action = "skip"
            reasons.append(_cite(st.skip))
        elif st and st.no_retire and c.kind == "retire":
            action = "skip"
            reasons.append(_cite(st.no_retire))
        if c.kind == "review":
            reasons.append("requirement not in this spec; a person should decide")
        existing = None
        if c.test_id and c.test_id in by_id:
            existing = {"title": by_id[c.test_id].title, "steps": by_id[c.test_id].steps}
        items.append(PlanItem(
            action=action, req_id=c.req_id, feature=titles.get(c.req_id, c.req_id), rule=c.rule,
            old_rule=c.old_rule, test_id=c.test_id, priority=priority, original=c.kind,
            reasons=reasons, existing=existing,
        ))

    spec_ids = {r.id for r in requirements}
    has_existing = any(t.requirement_id in spec_ids for t in tests)
    creates = any(i.action == "create" for i in items)
    edits = any(i.action in ("update", "retire") for i in items)
    modes: list[str] = []
    if creates and not has_existing:
        modes.append("new_campaign")
    else:
        if creates:
            modes.append("add_tests")
        if edits:
            modes.append("edit_tests")

    work = [i for i in items if i.action in ("create", "update")]
    est_in, est_out = estimate_tokens_for(work, rules, batch_size)
    return Plan(ticket.id, ticket.summary, spec_name, repo.campaign, modes, items,
                reconciliation.decisions, reconciliation.source, est_in, est_out, batch_size)


def render_plan(plan: Plan) -> str:
    c = plan.counts()
    lines = [
        f"# Change plan for {plan.ticket_id}",
        "",
        f"- **Ticket:** {plan.ticket_summary}",
        f"- **Spec:** `{plan.spec_name}` | **Campaign:** {plan.campaign}",
        f"- **Detected mode:** {', '.join(plan.modes) if plan.modes else 'no changes needed'}",
        f"- **Summary:** create {c.get('create', 0)} | update {c.get('update', 0)} | "
        f"retire {c.get('retire', 0)} | skipped {c.get('skip', 0)} | unchanged {c.get('unchanged', 0)} | "
        f"needs review {c.get('review', 0)}",
        f"- **Estimated cost to write (live mode, rough):** ~{plan.est_input_tokens} input + "
        f"~{plan.est_output_tokens} output tokens in {-(-len(plan.work_items()) // plan.batch_size)} batch(es)",
        f"- **Comments interpreted by:** {plan.interpretation_source}",
        "",
    ]
    order = {"create": 0, "update": 1, "retire": 2, "skip": 3, "review": 4}
    shown = [i for i in plan.items if i.action != "unchanged"]
    for req_id in dict.fromkeys(i.req_id for i in shown):
        group = sorted((i for i in shown if i.req_id == req_id), key=lambda i: order.get(i.action, 9))
        feature = group[0].feature
        lines += [f"## {req_id}" + (f" {feature}" if feature != req_id else " (not in this spec)"), ""]
        for i in group:
            tag = i.action.upper() if i.action != "skip" else f"SKIP (was {i.original})"
            if i.action == "create":
                lines.append(f"- **{tag}** new test, priority {i.priority}: \"{i.rule}\"")
            elif i.action == "update":
                lines.append(f"- **{tag}** {i.test_id}, priority {i.priority}: \"{i.old_rule}\" -> \"{i.rule}\"")
            elif i.action == "retire":
                lines.append(f"- **{tag}** {i.test_id}: rule no longer in spec: \"{i.old_rule}\"")
            elif i.action == "review":
                lines.append(f"- **{tag}** {i.test_id}: \"{i.old_rule}\"")
            else:
                target = i.test_id or "new test"
                lines.append(f"- **{tag}** {target}: \"{i.rule or i.old_rule}\"")
            lines += [f"  - {r}" for r in i.reasons if not r.startswith("priority")] if i.action != "create" else []
        lines.append("")

    lines += ["## Decision log (from ticket comments)", ""]
    if plan.decisions:
        for n, d in enumerate(plan.decisions, 1):
            value = f" ({d.value})" if d.value else ""
            lines.append(f"{n}. {d.req_id} **{d.action}**{value}, {d.author} {d.created}: \"{d.reason}\"")
    else:
        lines.append("No decisions found in the ticket comments.")
    lines += ["", "Nothing has been written. Approve this plan to start writing test cases.", ""]
    return "\n".join(lines)


def plan_to_dict(plan: Plan) -> dict:
    data = asdict(plan)
    for item in data["items"]:
        item.pop("existing", None)
    return data
