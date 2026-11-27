"""The existing stats views ignore send-back rows (openspec change
`plan-send-backs`, task 3.1). Stdlib only; real repositories, shim as subprocess.

The `plan-returned` rows are hand-written exactly as task 1.1's writer shapes
them, so the failure is the stats views' and not the writer's."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import (  # noqa: E402
    CHANGE, append_row, ledger_bytes, make_repo, open_round, returned_row, run,
)

VIEWS = {
    "economics": ("stats", "--change", CHANGE, "--json"),
    "economics-all": ("stats", "--all", "--json"),
    "cost": ("stats", "--change", CHANGE, "--cost", "--json"),
    "outcomes": ("stats", "--change", CHANGE, "--outcomes", "--json"),
    "outcomes-all": ("stats", "--all", "--outcomes", "--json"),
}


class TestStatsIgnoreSendBacks(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)
        for task in ("1.1", "1.2"):
            r = run(self.root, "run", "ci", "--change", CHANGE, "--task", task)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        open_round(self.root)

    def snapshot(self):
        out = {}
        for name, args in VIEWS.items():
            r = run(self.root, *args)
            self.assertEqual(r.returncode, 0, name + r.stdout + r.stderr)
            out[name] = r.stdout
        return out

    def test_every_view_prints_the_same_bytes_with_send_backs_appended(self):
        # Fails if a plan-returned row reads as a gate run, a first activity,
        # an intervention or a halt in any of the three views.
        before = self.snapshot()
        returned_row(self.root, by="human", cls="scope", words="Drop the export.")
        returned_row(self.root, by="reviewer", cls="collision", words="ADR clash",
                     ref="https://example.test/pr/1")
        self.assertIn(b"plan-returned", ledger_bytes(self.root))
        self.assertEqual(self.snapshot(), before)

    def test_a_send_back_dated_before_every_other_row_changes_nothing(self):
        # Fails if a send-back becomes the change's first activity.
        before = self.snapshot()
        returned_row(self.root, by="human", cls="nit", words="old",
                     ts="2000-01-01T00:00:00+00:00")
        self.assertEqual(self.snapshot(), before)

    def test_send_backs_with_no_session_or_exit_are_not_counted_as_anything(self):
        before = self.snapshot()
        append_row(self.root, gate="plan-returned", by="human", cause="scope",
                   words="no session", session=None)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
