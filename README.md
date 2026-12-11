# Test Change Planner Agent

Give it a spec (PDF) and a ticket ID. It works out what changed, adjusts that using the ticket's comments, shows you a plan, and only after you approve does it write the test cases, in small batches, reporting token use after each one.

> Everything in this repository is synthetic: an invented ticketing app ("BookIt"), invented requirements, a fake ticket, and a made-up test case format. No employer or client data, tools or naming conventions are included. The ticket source and test repository are JSON-file mocks behind small interfaces.

## The problem

When a spec changes, someone has to compare it with the existing test suite, work out which tests are now wrong, which are missing and which are obsolete, then check the ticket discussion (scope cuts, priority changes, "don't delete that yet"), and finally write or edit the tests. It is slow, and easy to get subtly wrong. This project automates that loop but keeps a human in control of what gets written.

## How it works

```
spec (PDF) ─┐
            ├─> 1. DETECT: diff spec rules vs existing tests
ticket ID ──┤   2. RECONCILE: apply ticket comments (latest wins), keep a decision log
test repo ──┘   3. PLAN: show the plan + estimated token cost, then STOP
                4. APPROVE: only with a "y" or --yes
                5. WRITE: batch by batch, token usage reported after each batch
                6. SAVE: updated repository written to a new file
```

### The three modes are outcomes of step 1, not separate commands

| Detected mode | When | What gets written |
|---|---|---|
| `new_campaign` | No existing tests cover the spec | Tests for every rule |
| `add_tests` | The spec has rules no test covers | Only the missing tests |
| `edit_tests` | A rule changed or was removed | Existing tests updated in place (ids kept); removed rules retire their tests |

A single run can be both `add_tests` and `edit_tests`, as in the sample.

### Reconciling with ticket comments

Comments can override what the spec diff says. The planner reads them in order and the latest decision wins:

- "REQ-103 is out of scope for this release" → its changes are **skipped**, with the reason shown
- "REQ-105 can wait" followed later by "REQ-105 is back in scope, priority: critical" → **restored**, written with priority critical
- "keep the old QR code test, do not delete it" → the retire is **blocked**
- "REQ-102 priority: high" → new tests get that priority

Every applied decision is quoted in the plan with who said it and when, so the plan is auditable. Comments are treated as data, never as instructions to the model.

### Token efficiency

- Claude is only asked to write the **changed** rules. The whole spec and whole suite are never sent.
- An update sends just the old rule, the new rule and the existing steps, so the model edits rather than starts over.
- Tests are written in batches (`--batch-size`, default 3), with a compact JSON prompt and a capped `max_tokens`.
- The plan shows a rough estimate before anything is spent. After each batch the real usage from the API is printed, and the final summary compares actual against estimate.

### Approval gate

The plan is always printed and saved (`plan.md`, `plan.json`) first. Writing happens only if you answer `y` at the prompt or pass `--yes`. In a non-interactive run without `--yes`, nothing is written. The input repository file is never modified; results go to a new file.

## Quick start

```bash
git clone https://github.com/Mrunmayee1/test-change-planner-agent.git
cd test-change-planner-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# Plan only
python -m change_planner --spec sample_data/booking_spec_v2.pdf --ticket BOOK-142 --plan-only

# Plan, approve at the prompt, write (demo mode if no API key)
python -m change_planner --spec sample_data/booking_spec_v2.pdf --ticket BOOK-142

# Skip the prompt
python -m change_planner --spec sample_data/booking_spec_v2.pdf --ticket BOOK-142 --yes

# Live Claude mode: set a key (otherwise demo mode is used automatically)
export ANTHROPIC_API_KEY=your-key-here               # Windows: set ANTHROPIC_API_KEY=your-key-here
python -m change_planner --spec sample_data/booking_spec_v2.pdf --ticket BOOK-142 --batch-size 3
```

Outputs go to `out/`: `plan.md`, `plan.json`, `test_repo_updated.json`, `usage.json`. See [`examples/`](examples/) for a full sample plan, run transcript and updated repository.

### Sample result on the synthetic data

```
create 4 | update 3 | retire 0 | skipped 3 | unchanged 6 | needs review 1
```
- 3 existing tests updated (e.g. hold time 15 → 10 minutes, booking reference 6 → 8 characters)
- 4 new tests created (1 promo rule + 3 refund rules, the refunds at priority critical)
- 3 changes skipped because of ticket comments (accessible seating out of scope; QR test protected)
- 1 test flagged for a human because its requirement does not appear in this spec

## Demo mode vs live mode

| | Demo mode (no key) | Live mode (`ANTHROPIC_API_KEY`) |
|---|---|---|
| Comment interpretation | Keyword rules | Claude, validated, falls back to rules on error |
| Test writing | Deterministic template scaffold | Claude writes specific steps; edits existing steps for updates |
| Token report | "0 tokens used (demo mode)" | Real usage from the API per batch |

In live mode every generated test is checked against the writing rules (title format, step limit, allowed priorities, required metadata). A test that fails validation is replaced by the template version and counted as a fallback in that batch's report line. A failed API call falls back too, so a run never crashes halfway.

## Writing rules

`config/writing_rules.json` holds the (invented) title format `<AREA> | <Feature> | <Scenario>`, max steps, allowed priorities and required metadata fields. Change that file to change what "valid" means.

## Plugging in real systems

`change_planner/sources.py` defines two small interfaces: a ticket source (`get_ticket`) and a test repository (`active_tests`, `next_id`, `add`, `replace`, `retire`). The JSON implementations here are mocks. Connecting an issue tracker or a test-management tool means implementing those methods. No real integrations are included.

## Tests

```bash
python -m pytest -q
```

36 tests cover spec parsing (PDF and text), the diff (unchanged, update, create, retire, review), comment interpretation including overrides, plan counts and modes, rule validation, the Claude paths using a fake client (valid output, invalid output, malformed output, API errors, token reporting), batching, and the CLI approval gate. CI runs them on every push.

## Limitations

- Demo-mode tests are scaffolds, and updating a test in demo mode regenerates its steps. Live mode is meant to edit the existing steps instead.
- The Claude paths are covered by unit tests with a mocked client. Quality on real specs depends on the model and the spec's clarity.
- The spec parser expects `REQ-<n>` headings with a statement and bullet rules. Other layouts need a different parser.
- A rule counts as "changed" when its text is similar enough to an old rule (similarity ≥ 0.55). Heavy rewrites are treated as one create plus one retire.
- Token estimates are rough (about 4 characters per token).
- Ticket comment interpretation is best-effort; the plan shows every decision so you can catch mistakes before approving.

## License

MIT
