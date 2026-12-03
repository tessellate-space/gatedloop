"""The ledger row's full field set, for every test that pins a row's keys
(change `ledger-field-pins`).

The one-place rule: a new ledger row field is added here and in
`bin/gates`'s `LEDGER_ROW_FIELDS`, and nowhere else in the suite. Every
row-shape test compares `set(row.keys())` with `set(LEDGER_FIELDS)`, so
until this literal names a new field those tests fail and name it in the
set difference -- that failure is the reminder.

It is written out, never derived from the shim (design D2): a list read
from `LEDGER_ROW_FIELDS` would make the comparison true by construction and
the tests would pin nothing. The tuple mirrors the shim's order so it reads
as the one place to look; no shared test depends on that order. The last
three fields' order (`v`, `disputes`, `cites`) is pinned separately by
`tests/test_cited_defects.py`, so a new field goes before `v`.

This module does not import `bin/gates`, and has no `test_` prefix, so
discovery never collects it.
"""

LEDGER_FIELDS = (
    # The original row: when it ran, which event (`gate` names the event,
    # and several values are not gates), and how it ended.
    "ts",
    "gate",
    "exit",
    "duration_ms",
    # What it ran for: rows key on (change, task), never on a commit SHA,
    # which a squash-merge orphans.
    "change",
    "task",
    # The staged tree the run saw, which a `ci` marker joins on.
    "tree",
    # A label only; the attempt budget is counted from the ledger.
    "attempt",
    # Who approved the plan the run implements.
    "approved_by",
    # The squash SHA, on the one merge row; `None` on every gate row.
    "sha",
    # fix-marker-mechanics design D7: the skip verdict on a resolved-empty
    # live-check row; `None` on every other row.
    "verdict",
    # gate-preconditions design D3: three additive fields for the
    # precondition-failure row kind; `None` on every other row.
    "outcome", "precondition", "precondition_exit",
    # scale-gate-cost design D2: "full" or a surface name on scoped ci/unit
    # rows; `None` on every other row.
    "scope",
    # escalation-outcomes design D2/D5: `cause`/`detail` on halt and
    # intervention rows (`None` elsewhere); `session` on every row, set by
    # the writer from the CLAUDECODE session marker.
    "cause", "detail", "session",
    # acceptance-gate design D2: who accepted the increment, on `acceptance`
    # rows only; `None` on every other row.
    "accepted_by",
    # split-test-author design D4: the handoff's author and blobs, on
    # authoring rows only; `None` on every other row.
    "author", "tests", "base", "no_behaviour",
    # retry-budget design D3: the four-field lesson, on `attempt-note` rows
    # only; `None` on every other row.
    "note",
    # retry-budget design D4: whether a fresh restart remains, on `stalled`
    # halt rows only; `None` on every other row.
    "restart_available",
    # authored-test-kinds design D1: the declared characterization tasks,
    # on authoring rows only; `None` on every other row.
    "characterization",
    # authored-test-kinds design D3: a test defect's kind, on
    # `test-defect` rows only; `None` on every other row.
    "kind",
    # token-ledger design D1: usage rows only.
    "tokens", "window", "messages", "source",
    # plan-preflight D5: plan-round / plan-review fields.
    "loop", "round", "plan_sha", "tasks_sha", "signals", "floor",
    "classifier", "override", "tier", "checker", "report", "snapshot",
    # review-provenance D1: the host-recorded subagent id and transcript
    # path, on `review-provenance` rows only; `None` on every other row kind.
    "agent_id", "transcript",
    # review-provenance D2: how a `review` row ran, `subagent` or `inline`;
    # `None` on every other row kind.
    "via",
    # plan-send-backs D2: the send-back row's sender, the sender's words and
    # the ref, on `plan-returned` rows only; `None` on every other row.
    "by", "words", "ref",
    # approved-tests design D3: the adopted snapshot's tree and the tasks
    # adopted from it, on `tests-handoff` rows only; `None` on every other row.
    "preflight_tree", "adopted",
    # author-read-provenance design D6: the classified reads and whether the
    # brief was a preflight one, on `author-reads` rows only; `None` on every
    # other row.
    "reads", "preflight",
    # stability-contract D1: the row version, set by the writer on every
    # row; a row without it was written before the field existed.
    "v",
    # checkable-disputes design D6: the dispute stamp on handoff rows and the
    # citations on defect and defence rows; `None` on every other row.
    "disputes", "cites",
)
