import json

from change_planner.cli import main
from change_planner.executor import execute
from change_planner.models import PlanItem
from change_planner.planner import build_plan
from change_planner.reconcile import Reconciliation, interpret_rule_based
from change_planner.rules import validate_case
from change_planner.sources import JsonCaseRepository
from change_planner.writer import ClaudeWriter, TemplateWriter, template_case
from conftest import DATA


def item(action="create", rule="Selected seats are held for 10 minutes.", **kw):
    base = dict(action=action, req_id="REQ-101", feature="Seat selection", rule=rule, priority="high")
    base.update(kw)
    return PlanItem(**base)


GOOD_ROW = {"i": 0, "title": "BOOK | Seat selection | Seat hold expires after 10 minutes", "type": "functional",
            "preconditions": ["User has selected a seat"],
            "steps": [{"action": "Wait 10 minutes", "expected": "The seat is released"}]}


def test_template_cases_pass_the_writing_rules(rules):
    case = template_case(item(), rules, "BOOK-1")
    assert validate_case(case, rules) == []
    assert case.metadata["source_ticket"] == "BOOK-1" and case.priority == "high"


def test_negative_rules_are_typed_negative(rules):
    assert template_case(item(rule='Shows the error "Nope".'), rules, "T").metadata["type"] == "negative"


def test_validator_catches_bad_cases(rules):
    case = template_case(item(), rules, "T")
    case.title, case.priority, case.steps = "no pipes here", "urgent", []
    assert len(validate_case(case, rules)) >= 3


def test_claude_writer_uses_valid_output_and_reports_real_usage(rules, make_llm):
    llm, client = make_llm(json.dumps([GOOD_ROW]), in_tokens=321, out_tokens=123)
    res = ClaudeWriter(llm).write([item()], rules, "BOOK-1")
    assert res.cases[0].title == GOOD_ROW["title"] and res.fallbacks == 0 and res.live
    assert (res.input_tokens, res.output_tokens) == (321, 123)
    assert "<items>" in client.calls[0]["messages"][0]["content"]


def test_invalid_claude_case_is_replaced_by_template(rules, make_llm):
    bad = dict(GOOD_ROW, title="wrong format")
    llm, _ = make_llm(json.dumps([bad]))
    res = ClaudeWriter(llm).write([item()], rules, "BOOK-1")
    assert res.fallbacks == 1 and validate_case(res.cases[0], rules) == []


def test_garbage_or_error_falls_back_for_whole_batch(rules, make_llm):
    for kwargs in ({"reply": "sorry, no"}, {"error": RuntimeError("down")}):
        llm, _ = make_llm(**kwargs)
        res = ClaudeWriter(llm).write([item(), item()], rules, "T")
        assert res.fallbacks == 2 and len(res.cases) == 2


def test_update_prompt_includes_previous_steps_only_for_updates(rules, make_llm):
    llm, client = make_llm(json.dumps([GOOD_ROW]))
    upd = item("update", test_id="TC-003", old_rule="old", existing={"title": "t", "steps": [{"action": "a", "expected": "b"}]})
    ClaudeWriter(llm).write([upd], rules, "T")
    prompt = client.calls[0]["messages"][0]["content"]
    assert "prev_steps" in prompt and '"was":"old"' in prompt


def full_plan(ticket, reqs, repo, rules, batch_size=3):
    rec = Reconciliation(interpret_rule_based(ticket), "rules")
    return build_plan(ticket, reqs, repo, rec, rules, "spec.txt", batch_size)


def test_execute_batches_assigns_ids_and_reports_usage(ticket, reqs, repo, rules):
    plan = full_plan(ticket, reqs, repo, rules)
    lines = []
    result = execute(plan, TemplateWriter(), repo, rules, report=lines.append)
    assert len(result.usages) == 3 and len(lines) == 3
    assert lines[0].startswith("Batch 1/3: 3 test(s)")
    assert result.created == ["TC-012", "TC-013", "TC-014", "TC-015"]
    assert sorted(result.updated) == ["TC-003", "TC-008", "TC-009"]
    assert repo.get("TC-010").status == "active"  # protected by the ticket comment
    assert "10 minutes" in repo.get("TC-003").rule


def test_execute_retires_when_not_protected(ticket, reqs, repo, rules):
    rec = Reconciliation([], "rules")  # no comments, so nothing protects TC-010
    plan = build_plan(ticket, reqs, repo, rec, rules, "spec.txt")
    result = execute(plan, TemplateWriter(), repo, rules, report=lambda s: None)
    assert result.retired == ["TC-010"] and repo.get("TC-010").status == "retired"


def test_batch_size_changes_batch_count(ticket, reqs, repo, rules):
    plan = full_plan(ticket, reqs, repo, rules, batch_size=2)
    assert len(execute(plan, TemplateWriter(), repo, rules, report=lambda s: None).usages) == 4


BASE = ["--spec", str(DATA / "booking_spec_v2.txt"), "--ticket", "BOOK-142",
        "--tickets", str(DATA / "tickets.json"), "--repo", str(DATA / "test_repo.json"), "--demo"]


def test_cli_plan_only_writes_no_tests(tmp_path):
    assert main(BASE + ["--out", str(tmp_path), "--plan-only"], out=lambda s: None) == 0
    assert (tmp_path / "plan.md").exists() and not (tmp_path / "test_repo_updated.json").exists()


def test_cli_without_approval_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    messages = []
    assert main(BASE + ["--out", str(tmp_path)], out=messages.append) == 0
    assert not (tmp_path / "test_repo_updated.json").exists()
    assert any("Not approved" in m for m in messages)


def test_cli_with_yes_writes_updated_repo_and_leaves_input_alone(tmp_path):
    before = (DATA / "test_repo.json").read_text()
    assert main(BASE + ["--out", str(tmp_path), "--yes"], out=lambda s: None) == 0
    updated = json.loads((tmp_path / "test_repo_updated.json").read_text())
    assert len(updated["tests"]) == 15
    assert (DATA / "test_repo.json").read_text() == before
    assert len(json.loads((tmp_path / "usage.json").read_text())) == 3


def test_cli_errors_return_2(tmp_path, capsys):
    bad = BASE.copy()
    bad[bad.index("BOOK-142")] = "NOPE-1"
    assert main(bad + ["--out", str(tmp_path)], out=lambda s: None) == 2
    assert "not found" in capsys.readouterr().err
