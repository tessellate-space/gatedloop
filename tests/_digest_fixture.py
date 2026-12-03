"""Shared fixture for the `ledger-digest` tests (`gates stats --digest`).

Builds on `_send_backs_fixture`: a throwaway git repository holding one
committed plan (`plan-x`), and full-width ledger rows written by hand, as the
shim's writer would write them. Every ledger the digest tests read is built
here, so no test module copies one (`gatedloop.test-quality` item 8).

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _send_backs_fixture as sb  # noqa: E402

CHANGE = sb.CHANGE
make_repo = sb.make_repo
ledger_path = sb.ledger_path
ledger_bytes = sb.ledger_bytes

# A free-text field longer than the digest's 200-character bound; its first
# 200 characters differ from its tail, so a cut at the wrong place shows.
LONG_DETAIL = ("0123456789" * 20) + ("abcdefghij" * 10)
WORDS = "SENDBACK-WORDS-MUST-NOT-APPEAR"
REF = "https://example.invalid/pull/SENDBACK-REF-MUST-NOT-APPEAR"


def stats(root, *args):
    """`gates stats <args>` in `root`."""
    return sb.run(root, "stats", *args)


def digest(root, *args, change=CHANGE):
    """`gates stats --digest --change <change> <args>` in `root`."""
    return sb.run(root, "stats", "--digest", "--change", change, *args)


def digest_json(test, root, change=CHANGE):
    """The digest's JSON document; fails `test` unless it exits 0."""
    r = digest(root, "--json", change=change)
    test.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    return json.loads(r.stdout)


def write_ledger(root, entries, change=CHANGE):
    """Append each entry to the change's ledger in order: a dict is one
    full-width row, a str is written as a raw line (an unparseable one)."""
    for e in entries:
        if isinstance(e, str):
            p = ledger_path(root, change)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a", encoding="utf-8") as fh:
                fh.write(e + "\n")
        else:
            sb.append_row(root, change, **e)


def state_files(root):
    """Every file under `.gatedloop/`, as sorted relative paths."""
    base = Path(root) / ".gatedloop"
    if not base.exists():
        return []
    return sorted(str(p.relative_to(root)) for p in base.rglob("*") if p.is_file())


# ---- row builders ------------------------------------------------------------

def gate(name, task, exit_, ts=None, **extra):
    row = {"gate": name, "task": task, "exit": exit_}
    if ts is not None:
        row["ts"] = ts
    row.update(extra)
    return row


def task_start(task):
    return {"gate": "task-start", "task": task, "exit": 0}


def halt(task, cause, detail):
    return {"gate": "halt", "task": task, "cause": cause, "detail": detail}


def defect(task, kind, cites, detail):
    """`cites` of None is stored as null, as the writer stores a `green` defect."""
    return {"gate": "test-defect", "task": task, "kind": kind,
            "cites": None if cites is None else list(cites), "detail": detail}


def defence(task, cites, detail):
    return {"gate": "test-defence", "task": task, "cites": list(cites), "detail": detail}


def restart(task):
    return {"gate": "restart", "task": task}


def review(task, exit_, via=None, scope="task", attempt=1):
    row = {"gate": "review", "task": task, "exit": exit_, "scope": scope,
           "attempt": attempt}
    if via is not None:
        row["via"] = via
    return row


# The `exit` the plan-round writer gives each outcome: a taskless row with an
# integer exit, which the digest must not read as a gate row.
PLAN_ROUND_EXIT = {"open": 0, "stalled": 1, "resume": None}


def plan_round(outcome, loop=1, round_=None):
    return {"gate": "plan-round", "outcome": outcome, "loop": loop, "round": round_,
            "exit": PLAN_ROUND_EXIT[outcome]}


def plan_review(checker, verdict, loop=1, round_=1):
    return {"gate": "plan-review", "checker": checker, "verdict": verdict,
            "loop": loop, "round": round_}


def plan_returned(by, cls, words=WORDS, ref=REF):
    """A send-back: the class is stored in the row's `cause` field."""
    return {"gate": "plan-returned", "by": by, "cause": cls, "words": words, "ref": ref,
            "loop": 1}


# ---- the ledgers -------------------------------------------------------------

def rich_ledger():
    """One ledger holding every row kind the digest reads, task by task:

    - 1.1: `unit` red, red, green and a first-run-green `ci`;
    - 1.2: `ci` green, red, red, with timestamps running backwards, so only
      file order says the streak is unresolved;
    - 1.3: `ci` red, green, red, green (two streaks);
    - 1.4: a `ci` precondition refusal (exit 75), then a green `ci`;
    - 2.1: a `stalled` halt followed by a `task-start`;
    - (none): an `environment` halt with no task;
    - 4.1: a `setup` defect, a defence and two restarts;
    - 4.2: a `green` defect whose `cites` is null;
    - 5.1: three reviews (`inline` findings, `subagent` clean, no `via`) and
      nothing else, so 5.1 is no task of the digest;
    - the plan loop: rounds open, open, stalled, resume, open, with the
      writer's exits (taskless rows the digest must not count as gate rows);
      one send-back;
      checker returns from one lens and the test author, and one clean lens;
    - 3.1: a halt with a 300-character detail, last, with no later task-start.
    """
    return [
        task_start("1.1"),
        gate("unit", "1.1", 1), gate("unit", "1.1", 1), gate("unit", "1.1", 0),
        gate("ci", "1.1", 0),
        gate("ci", "1.2", 0, ts="2026-11-20T10:05:00+00:00"),
        gate("ci", "1.2", 1, ts="2026-11-20T10:04:00+00:00"),
        gate("ci", "1.2", 1, ts="2026-11-20T10:03:00+00:00"),
        gate("ci", "1.3", 1), gate("ci", "1.3", 0), gate("ci", "1.3", 1), gate("ci", "1.3", 0),
        gate("ci", "1.4", 75, outcome="precondition-failed", precondition="lock-busy"),
        gate("ci", "1.4", 0),
        halt("2.1", "stalled", "waited on the oracle"),
        task_start("2.1"),
        halt(None, "environment", "no stack"),
        defect("4.1", "setup", ["tests/a.py"], "import path is wrong"),
        defence("4.1", ["specs/x"], "the scenario requires it"),
        restart("4.1"), restart("4.1"),
        defect("4.2", "green", None, "passed before any implementation"),
        review("5.1", 1, via="inline", attempt=1),
        review("5.1", 0, via="subagent", attempt=2),
        review("5.1", 0, attempt=3),
        plan_round("open", round_=1), plan_round("open", round_=2),
        plan_round("stalled", round_=None), plan_round("resume", loop=2),
        plan_round("open", loop=2, round_=1),
        plan_returned("human", "scope"),
        plan_review("lens:gatedloop.implementability", "findings"),
        plan_review("lens:gatedloop.zero-decision", "clean"),
        plan_review("test-author", "question", loop=2),
        halt("3.1", "weak-spec", LONG_DETAIL),
    ]


def green_ledger():
    """Only the loop's gate rows, every one green."""
    return [
        task_start("1.1"), gate("unit", "1.1", 0), gate("ci", "1.1", 0),
        task_start("1.2"), gate("ci", "1.2", 0),
    ]


def malformed_ledger():
    """An unparseable line, a review row with no `via`, and a gate row with no
    task, beside one ordinary green gate row."""
    return [
        gate("ci", "1.1", 0),
        "{this is not json",
        review("1.1", 0),
        gate("ci", None, 0),
    ]


def human_report_ledger():
    """The human report's scenario: a `unit` streak (1, 0) at 1.1, a resolved
    `stalled` halt at 2.1, one `subagent` clean review, one open round and one
    unparseable line."""
    return [
        task_start("1.1"), gate("unit", "1.1", 1), gate("unit", "1.1", 0),
        halt("2.1", "stalled", "waited on the oracle"), task_start("2.1"),
        review("1.1", 0, via="subagent"),
        plan_round("open", round_=1),
        "not a json row",
    ]
