import pytest

from change_planner.diffing import diff_requirements, norm
from change_planner.spec import load_spec, parse_spec_text
from conftest import DATA


def test_parses_requirements_and_rules(reqs):
    assert [r.id for r in reqs] == ["REQ-101", "REQ-102", "REQ-103", "REQ-104", "REQ-105"]
    assert reqs[0].title == "Seat selection"
    assert reqs[0].rules[0] == "A user can select up to 6 seats per booking."
    assert len(reqs[0].rules) == 4


def test_pdf_and_text_give_the_same_requirements(reqs):
    pytest.importorskip("pypdf")
    from_pdf = load_spec(DATA / "booking_spec_v2.pdf")
    assert [(r.id, r.rules) for r in from_pdf] == [(r.id, r.rules) for r in reqs]


def test_wrapped_bullets_are_joined():
    text = "REQ-1 Thing\nStatement.\n- A bullet that\nwraps onto a second line.\n"
    assert parse_spec_text(text)[0].rules == ["Statement.", "A bullet that wraps onto a second line."]


def test_spec_without_requirements_is_an_error(tmp_path):
    f = tmp_path / "empty.txt"
    f.write_text("just prose, no headings")
    with pytest.raises(ValueError):
        load_spec(f)


def kinds(changes):
    out = {}
    for c in changes:
        out.setdefault(c.kind, []).append(c)
    return out


def test_diff_on_sample_data(reqs, repo):
    k = kinds(diff_requirements(reqs, repo.active_tests()))
    assert len(k["unchanged"]) == 6
    assert sorted(c.test_id for c in k["update"]) == ["TC-003", "TC-008", "TC-009"]
    assert len(k["create"]) == 6  # 1 promo + 2 accessibility + 3 refunds
    assert [c.test_id for c in k["retire"]] == ["TC-010"]
    assert [c.test_id for c in k["review"]] == ["TC-011"]


def test_updates_pair_the_closest_rules(reqs, repo):
    updates = {c.test_id: c for c in diff_requirements(reqs, repo.active_tests()) if c.kind == "update"}
    assert "8 characters" in updates["TC-009"].rule
    assert "seat numbers" in updates["TC-008"].rule


def test_unrelated_rule_is_create_plus_retire_not_update():
    from change_planner.models import Requirement, TestCase
    req = [Requirement("REQ-1", "X", ["Completely new behaviour about invoices."])]
    old = [TestCase("TC-001", "t", "REQ-1", "Seats can be selected on the map.")]
    k = kinds(diff_requirements(req, old))
    assert "create" in k and "retire" in k and "update" not in k


def test_retired_tests_are_ignored(reqs, repo):
    repo.retire("TC-010", "X")
    assert "retire" not in kinds(diff_requirements(reqs, repo.active_tests()))


def test_norm_ignores_case_spacing_and_trailing_period():
    assert norm("  Hello   World. ") == norm("hello world")
