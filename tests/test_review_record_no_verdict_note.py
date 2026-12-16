"""The stderr note for a review recorded over a provenance row with no verdict
(change `review-verdict-handback`, task 1.2): it names whose record is missing
and what to do in each case.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _provenance_fixture import ProvRepo  # noqa: E402

NO_VERDICT = "I could not finish: git diff failed."


class TestNoVerdictNote(unittest.TestCase):
    def _repo(self, tmp, message):
        repo = ProvRepo(tmp)
        repo.stage()
        r = repo.provenance(message=message)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return repo

    def test_no_verdict_row_note_for_task_and_authored_records(self):
        # Fails if the note does not tell a caller whose reply had a verdict to continue,
        # so the implementer halts a review that was fine.
        for args in (("--task", "1.1"), ("--scope", "authored")):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(tmp, NO_VERDICT)
                r = repo.review("clean", *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                rows = [x for x in repo.rows() if x["gate"] == "review"]
                self.assertEqual(rows[-1]["via"], "inline")
                for needle in ("returned no verdict", "the reply you received",
                               "continue", "re-dispatch"):
                    self.assertIn(needle, r.stderr)

    def test_matching_verdict_prints_no_note(self):
        # Fails if the new note is printed for a review that did carry a verdict.
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp, "Reviewed.\n\nverdict: clean")
            r = repo.review("clean", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("the reply you received", r.stderr)
            self.assertNotIn("re-dispatch", r.stderr)


if __name__ == "__main__":
    unittest.main()
