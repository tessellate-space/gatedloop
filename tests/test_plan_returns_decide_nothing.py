"""Send-back rows decide nothing (openspec change `plan-send-backs`, task 1.2).

A characterization: each scenario runs the same commands against two identical
repositories, one whose ledger also holds `plan-returned` rows (hand-written, so
the tests do not need the writer), and compares what the shim says.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import (  # noqa: E402
    CHANGE, git, make_repo, normalise, open_round, returned_row, run,
)


def strip_ts(value):
    if isinstance(value, dict):
        return {k: strip_ts(v) for k, v in value.items() if k != "ts"}
    if isinstance(value, list):
        return [strip_ts(v) for v in value]
    return value


def send_backs(root):
    returned_row(root, by="human", cls="scope", words="Drop the CSV export.",
                 ref="https://example.test/pr/1")
    returned_row(root, by="reviewer", cls="collision", words='ADR "7" is taken\nrename it')


def loop_script(with_rows):
    """Open round 1, optionally send the plan back, then walk the budget."""
    with tempfile.TemporaryDirectory() as tmp:
        root = make_repo(tmp)
        out = []
        r = open_round(root)
        out.append(("round1", r.returncode, normalise(r.stdout)))
        if with_rows:
            send_backs(root)
        s = run(root, "plan", "status", CHANGE, "--json")
        doc = json.loads(s.stdout)
        out.append(("status-open", s.returncode, doc["state"], strip_ts(doc["loops"])))
        r = run(root, "plan", "record", CHANGE, "--checker",
                "lens:gatedloop.implementability", "--verdict", "findings")
        out.append(("record", r.returncode, normalise(r.stdout)))
        if with_rows:
            send_backs(root)
        for n in (2, 3, 4, 5, 6):
            r = run(root, "plan", "round", CHANGE, "--tier", "full")
            out.append((f"round{n}", r.returncode, normalise(r.stdout + r.stderr)))
        s = run(root, "plan", "status", CHANGE, "--json")
        doc = json.loads(s.stdout)
        out.append(("status-end", doc["state"], strip_ts(doc["loops"])))
        return out


class TestPlanLoopIgnoresSendBacks(unittest.TestCase):
    def test_a_send_back_leaves_the_open_round_open_and_recordable(self):
        # Fails if a plan-returned row closes round 1 or blocks the record.
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            open_round(root)
            before = json.loads(run(root, "plan", "status", CHANGE, "--json").stdout)
            send_backs(root)
            after = json.loads(run(root, "plan", "status", CHANGE, "--json").stdout)
            self.assertEqual(after["state"], before["state"])
            self.assertEqual(strip_ts(after["loops"]), strip_ts(before["loops"]))
            r = run(root, "plan", "record", CHANGE, "--checker",
                    "lens:gatedloop.implementability", "--verdict", "clean")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_round_budget_is_counted_the_same_with_send_backs(self):
        # Fails if a send-back is counted as a round, an open or a resume.
        self.assertEqual(loop_script(False), loop_script(True))

    def test_the_budget_still_stalls_after_five_rounds(self):
        script = {x[0]: x for x in loop_script(True)}
        self.assertEqual(script["round2"][1], 0)
        self.assertEqual(script["round3"][1], 0)
        self.assertEqual(script["round4"][1], 0)
        self.assertEqual(script["round5"][1], 0)
        self.assertEqual(script["round6"][1], 1)
        self.assertEqual(script["status-end"][1], "stalled")


class TestApprovedPlanIgnoresSendBacks(unittest.TestCase):
    def approved(self, with_rows):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = make_repo(tmp.name)
        if with_rows:
            send_backs(root)
        att = run(root, "approval", "attest", CHANGE, "--local")
        self.assertEqual(att.returncode, 0, att.stdout + att.stderr)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "approve")
        return root

    def verdicts(self, root):
        out = {}
        for name, args in (
            ("handoff", ("handoff", CHANGE)),
            ("handoff-json", ("handoff", CHANGE, "--json")),
            ("check-implement", ("discipline", "check-implement", CHANGE)),
            ("approval-check", ("approval", "check", CHANGE)),
        ):
            r = run(root, *args)
            out[name] = (r.returncode, normalise(r.stdout), normalise(r.stderr))
        git(root, "checkout", "-q", "-b", CHANGE)
        r = run(root, "merge", CHANGE)
        out["merge"] = (r.returncode, normalise(r.stdout), normalise(r.stderr))
        return out

    def test_handoff_merge_proof_and_check_implement_give_the_same_verdicts(self):
        # Fails if any of them starts reading (or choking on) plan-returned rows.
        plain = self.verdicts(self.approved(False))
        sent_back = self.verdicts(self.approved(True))
        self.assertEqual(plain["handoff"][0], 0)
        self.assertEqual(plain["check-implement"][0], 0)
        self.assertEqual(plain["merge"][0], 1)  # the head is not proven: no markers
        self.assertEqual(sent_back, plain)


if __name__ == "__main__":
    unittest.main()
