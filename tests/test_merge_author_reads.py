"""The merge's author-reads advisory (change `author-read-provenance`, task
3.2, design D7): step 1 prints one line naming N, the number of real-run
`reads` entries classed `test` or `other` summed over the change's rows, and
never refuses for it.

Each case carries `_merge_fixture`'s change through the loop's own gates,
appends hand-written `author-reads` rows as trailing ledger rows, and runs
the real `gates merge`: whether the merge is refused is the merge's own
behaviour, which only a real merge shows.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import author_row, entry  # noqa: E402
from _merge_fixture import CHANGE, MergeRepo, combined  # noqa: E402

ADVISORY = re.compile(r"the test author read (\d+) path\(s\) outside its brief")


class MergeAdvisoryTest(unittest.TestCase):
    def merge_with(self, *rows: dict):
        """A change ready to merge with `rows` trailing in its ledger: the
        merge's result and its combined output."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = MergeRepo(Path(tmp))
            repo.start_change(lane=False)
            repo.task_commit("thing.txt", "the thing\n", "add the thing")
            repo.prove_head()
            for row in rows:
                repo.append_lane_row(row)
            r = repo.merge()
            return r, combined(r)

    def outside(self, out: str) -> list[int]:
        return [int(n) for n in ADVISORY.findall(out)]

    def test_three_outside_reads_are_named_and_the_merge_is_not_refused(self):
        r, out = self.merge_with(author_row(
            [entry("tests/test_a.py", "test"), entry("src/b.py", "other"),
             entry("cat", "other", tool="Bash"), entry("openspec/x.md", "brief"),
             entry("src/c.py", "interface", lines="1-9"), entry("**/*.py", "list", tool="Glob")],
            change=CHANGE))
        self.assertEqual(self.outside(out), [3], out)
        self.assertEqual(r.returncode, 0, out)

    def test_one_path_in_a_handoff_and_a_stop_row_counts_once_per_row(self):
        r, out = self.merge_with(
            author_row([entry("tests/test_a.py", "test", count=2)], change=CHANGE),
            author_row([entry("tests/test_a.py", "test")], change=CHANGE,
                       transcript="/t/agent.jsonl"))
        self.assertEqual(self.outside(out), [2], out)
        self.assertEqual(r.returncode, 0, out)

    def test_preflight_rows_are_not_counted(self):
        r, out = self.merge_with(author_row(
            [entry("tests/test_a.py", "test"), entry("src/b.py", "other")],
            preflight=True, change=CHANGE))
        self.assertEqual(self.outside(out), [], out)
        self.assertEqual(r.returncode, 0, out)

    def test_no_outside_read_prints_nothing(self):
        r, out = self.merge_with(author_row(
            [entry("openspec/x.md", "brief"), entry("src/c.py", "interface")], change=CHANGE))
        self.assertNotIn("outside its brief", out)
        self.assertEqual(r.returncode, 0, out)


if __name__ == "__main__":
    unittest.main()
