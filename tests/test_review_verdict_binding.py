"""`gates review record` binds to the subagent's verdict (change
`review-verdict-binding`, task 1.2; design D3).

The last `review-provenance` row for the tree being stamped decides: no row
reads `inline`; a matching verdict reads `subagent`; no verdict reads `inline`
with a stderr notice; a different verdict is refused. Black-box.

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

from _provenance_fixture import ProvRepo, tree_of  # noqa: E402

SCOPES = {"per-task": ("--task", "1.1"), "authored": ("--scope", "authored")}


def _reviews(repo):
    return [x for x in repo.rows() if x["gate"] == "review"]


def _msg(verdict):
    return f"Reviewed.\n\nverdict: {verdict}"


class _Cases:
    """Each case runs for both record kinds."""

    def each(self, fn):
        for name, args in SCOPES.items():
            with self.subTest(scope=name), tempfile.TemporaryDirectory() as tmp:
                fn(ProvRepo(tmp), args)


class TestBinding(_Cases, unittest.TestCase):
    def test_a_matching_clean_reads_subagent(self):
        # Fails if a matching verdict is not stamped subagent.
        def run(repo, args):
            repo.stage()
            repo.provenance(message=_msg("clean"))
            r = repo.review("clean", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "subagent")
            self.assertTrue(r.stdout.strip().splitlines()[-1].endswith(" via: subagent"))
        self.each(run)

    def test_a_matching_findings_reads_subagent(self):
        # Fails if findings matching findings is refused or read inline.
        def run(repo, args):
            repo.stage()
            repo.provenance(message=_msg("findings"))
            r = repo.review("findings", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "subagent")
        self.each(run)

    def test_no_verdict_reads_inline_and_says_so(self):
        # Fails if a verdict-less row vouches as subagent, or the caller is not told to re-dispatch.
        def run(repo, args):
            repo.stage()
            repo.provenance(message=None)
            r = repo.review("clean", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "inline")
            self.assertTrue(r.stdout.strip().splitlines()[-1].endswith(" via: inline"))
            self.assertIn("returned no verdict", r.stderr)
            self.assertIn("re-dispatch", r.stderr)
        self.each(run)


class TestContradiction(_Cases, unittest.TestCase):
    def refused(self, subagent_said, recording):
        def run(repo, args):
            tree = repo.stage()
            repo.provenance(agent_id="agent-42", message=_msg(subagent_said))
            before = len(_reviews(repo))
            r = repo.review(recording, *args)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertEqual(r.stdout, "")
            self.assertIn(tree, r.stderr)
            self.assertIn(subagent_said, r.stderr)
            self.assertIn("agent-42", r.stderr)
            self.assertEqual(len(_reviews(repo)), before, "no review row is written")
        self.each(run)

    def test_clean_over_a_findings_verdict_is_refused(self):
        # Fails if the caller can record clean over the subagent's findings.
        self.refused("findings", "clean")

    def test_findings_over_a_clean_verdict_is_refused(self):
        # Fails if the binding is one-directional.
        self.refused("clean", "findings")


class TestLatestRowDecides(_Cases, unittest.TestCase):
    def test_a_later_clean_row_supersedes_a_no_verdict_row(self):
        # Fails if an older verdict-less row on the tree outranks the later one.
        def run(repo, args):
            repo.stage()
            repo.provenance(agent_id="agent-1", message=None)
            repo.provenance(agent_id="agent-2", message=_msg("clean"))
            r = repo.review("clean", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "subagent")
        self.each(run)

    def test_a_later_findings_row_supersedes_a_clean_row(self):
        # Fails if an earlier clean row lets clean be recorded after findings.
        def run(repo, args):
            repo.stage()
            repo.provenance(agent_id="agent-1", message=_msg("clean"))
            repo.provenance(agent_id="agent-2", message=_msg("findings"))
            r = repo.review("clean", *args)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("agent-2", r.stderr)
            self.assertEqual(_reviews(repo), [])
        self.each(run)


if __name__ == "__main__":
    unittest.main()
