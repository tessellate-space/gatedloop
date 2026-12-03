"""The reads summary in `gates tests show` (change `author-read-provenance`,
task 3.1, design D7): counts by class and each read outside the brief, for
real-run rows by default and preflight rows under `--preflight`, in text and
in `--json`; and, under `record`, a handoff without a record is reported as
not recorded rather than read as clean.

The `author-reads` rows are hand-written (`_author_reads_fixture.author_row`),
so the reader is tested apart from the writer.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _adopt_fixture import AdoptRepo  # noqa: E402
from _author_reads_fixture import (  # noqa: E402
    CHANGE, DESIGN, NAMED, ReadsRepo, author_row, entry, manifest,
)

OUTSIDE_TEST = "tests/test_x.py"
PREFLIGHT_PATH = "tests/test_pre.py"
NO_HANDOFF = "no handoff recorded"
NOTHING_HELD = "nothing held in the preflight store"


def count(text: str, word: str) -> int:
    """The number before `<word>` on the summary line (`2 outside`)."""
    m = re.search(rf"author reads:.*?(\d+) {word}\b", text)
    if m is None:
        raise AssertionError(f"no `<n> {word}` on an `author reads:` line in:\n{text}")
    return int(m.group(1))


class ShowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = ReadsRepo(tmp.name)

    def show(self, *extra) -> str:
        r = self.repo.gates("tests", "show", CHANGE, *extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_an_outside_test_read_is_named_after_the_no_handoff_line(self):
        self.repo.append(author_row([entry(DESIGN, "brief"), entry(NAMED, "interface", lines="1-20"),
                                     entry(OUTSIDE_TEST, "test")]))
        out = self.show()
        self.assertIn(NO_HANDOFF, out)
        self.assertLess(out.index(NO_HANDOFF), out.index("author reads:"))
        self.assertEqual((count(out, "brief"), count(out, "interface"), count(out, "outside")),
                         (1, 1, 1))
        [line] = [x for x in out.splitlines() if OUTSIDE_TEST in x]
        self.assertIn("test", line.replace(OUTSIDE_TEST, ""))
        self.assertIn("Read", line)

    def test_one_outside_path_in_two_rows_counts_twice(self):
        self.repo.append(author_row([entry(OUTSIDE_TEST, "test")], agent_id="agent-1"),
                         author_row([entry(OUTSIDE_TEST, "test", count=3)], agent_id="agent-1",
                                    transcript="/t/agent.jsonl"))
        self.assertEqual(count(self.show(), "outside"), 2)

    def test_a_preflight_row_shows_only_under_preflight_even_with_an_empty_store(self):
        self.repo.append(author_row([entry(PREFLIGHT_PATH, "test")], preflight=True))
        pre = self.show("--preflight")
        self.assertIn(NOTHING_HELD, pre)
        self.assertLess(pre.index(NOTHING_HELD), pre.index("author reads:"))
        self.assertIn(PREFLIGHT_PATH, pre)
        plain = self.show()
        self.assertNotIn(PREFLIGHT_PATH, plain)
        self.assertNotIn("author reads:", plain)

    def test_json_carries_only_the_rows_of_its_kind(self):
        self.repo.append(author_row([entry(OUTSIDE_TEST, "test")], agent_id="real"),
                         author_row([entry(PREFLIGHT_PATH, "test")], preflight=True,
                                    agent_id="pre"))
        for extra, wanted in (((), ["real"]), (("--preflight",), ["pre"])):
            with self.subTest(extra=extra):
                doc = json.loads(self.show(*extra, "--json"))
                self.assertEqual([r["agent_id"] for r in doc["author_reads"]], wanted)


class NotRecordedTest(unittest.TestCase):
    """A real tests handoff in an implementation lane, with no `author-reads`
    row: absence is reported under `record` and says nothing under `skip`."""

    def lane_show(self, mode: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            repo = AdoptRepo(tmp, manifest=manifest(mode))
            repo.must_adopt()
            r = repo.handoff()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(repo.handoff_rows())
            r = repo.gates("tests", "show", CHANGE)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout

    def test_record_reports_a_handoff_without_a_record(self):
        self.assertIn("author reads: not recorded", self.lane_show("record"))

    def test_skip_says_nothing_about_reads(self):
        self.assertNotIn("author reads", self.lane_show("skip"))


if __name__ == "__main__":
    unittest.main()
