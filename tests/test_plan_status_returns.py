"""`gates plan status` lists the send-backs (openspec change `plan-send-backs`,
task 2.2). Stdlib only; real repositories, shim as subprocess."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import CHANGE, make_repo, open_round, run  # noqa: E402

URL = "https://example.test/pr/12#review-3"

# What `gates plan status` printed for this ledger before send-backs existed.
BASELINE_TEXT = """\
plan loop: plan-x   state: open
loop 1
  round 1 — plan @PLAN@, tasks @TASKS@ — floor light, classifier builtin (none-declared), raised-flag, tier full
      plan-check: clean
      lens:gatedloop.implementability: clean
      lens:gatedloop.zero-decision: not run
      test-author: not run
      dry-run: not run
      authored-review: not run
preflight snapshot: gatedloop/preflight/plan-x at —
"""

BASELINE_MARKDOWN = """\
### Plan preflight: `plan-x` — **open**

**loop 1**
- round 1 — plan @PLAN@, tasks @TASKS@ — floor light, classifier builtin (none-declared), raised-flag, tier full
  - plan-check: clean
  - lens:gatedloop.implementability: clean
  - lens:gatedloop.zero-decision: not run
  - test-author: not run
  - dry-run: not run
  - authored-review: not run
Preflight snapshot: `gatedloop/preflight/plan-x` at —
"""


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)
        open_round(self.root)
        r = run(self.root, "plan", "record", CHANGE, "--checker",
                "lens:gatedloop.implementability", "--verdict", "clean")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def send_back(self, by="reviewer", cls="collision", words="ADR 7 is taken", ref=URL):
        f = Path(self._tmp.name) / "plan-send-backs-words.txt"
        f.write_bytes(words.encode("utf-8"))
        flags = ["--by", by, "--class", cls, "--words-file", str(f)]
        if ref:
            flags += ["--ref", ref]
        r = run(self.root, "plan", "returned", CHANGE, *flags)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def status(self, *flags):
        r = run(self.root, "plan", "status", CHANGE, *flags)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def doc(self):
        return json.loads(self.status("--json"))


class TestReturnsInAllThreeForms(Base):
    def test_a_collision_send_back_appears_in_json(self):
        self.send_back()
        doc = self.doc()
        self.assertEqual(len(doc["returns"]), 1)
        row = doc["returns"][0]
        self.assertEqual(set(row), {"by", "class", "detail", "words", "ref", "plan_sha",
                                    "tasks_sha", "loop", "ts"})
        self.assertEqual((row["by"], row["class"], row["words"], row["ref"], row["loop"]),
                         ("reviewer", "collision", "ADR 7 is taken", URL, 1))
        self.assertIsNone(row["detail"])
        self.assertEqual(len(row["plan_sha"]), 64)

    def test_text_form_heading_and_row_line_are_exact(self):
        self.send_back()
        short = self.doc()["returns"][0]["plan_sha"][:12]
        lines = self.status().splitlines()
        i = lines.index("sent back:")
        self.assertEqual(lines[i + 1], f"  reviewer · collision · plan {short} · {URL}")
        self.assertEqual(lines[i + 2], "      ADR 7 is taken")

    def test_markdown_form_heading_and_row_line_are_exact(self):
        self.send_back()
        short = self.doc()["returns"][0]["plan_sha"][:12]
        lines = self.status("--markdown").splitlines()
        i = lines.index("**Sent back**")
        self.assertEqual(lines[i + 1], f"- **reviewer** · collision · plan `{short}` · {URL}")
        self.assertEqual(lines[i + 2], "> ADR 7 is taken")

    def test_an_absent_ref_prints_a_dash(self):
        self.send_back(by="human", cls="scope", ref=None)
        short = self.doc()["returns"][0]["plan_sha"][:12]
        self.assertIn(f"  human · scope · plan {short} · -", self.status().splitlines())
        self.assertIn(f"- **human** · scope · plan `{short}` · -",
                      self.status("--markdown").splitlines())

    def test_every_send_back_is_listed_in_file_order(self):
        self.send_back(by="human", cls="scope", words="first")
        self.send_back(by="reviewer", cls="nit", words="second")
        self.assertEqual([x["words"] for x in self.doc()["returns"]], ["first", "second"])
        text = self.status()
        self.assertLess(text.index("human · scope"), text.index("reviewer · nit"))


class TestWordsKeepTheirLineBreaks(Base):
    WORDS = "alpha\n\ngamma\n"

    def test_markdown_is_one_blockquote_of_three_lines(self):
        self.send_back(words=self.WORDS)
        lines = self.status("--markdown").splitlines()
        i = next(n for n, x in enumerate(lines) if x.startswith("- **reviewer**"))
        self.assertEqual(lines[i + 1:i + 4], ["> alpha", ">", "> gamma"])
        self.assertFalse(lines[i + 4:i + 5] and lines[i + 4].startswith(">"),
                         "a trailing newline must not add a fourth line")

    def test_text_is_three_lines_indented_by_six_spaces(self):
        self.send_back(words=self.WORDS)
        lines = self.status().splitlines()
        i = next(n for n, x in enumerate(lines) if x.startswith("  reviewer · collision"))
        self.assertEqual(lines[i + 1:i + 4], ["      alpha", "      ", "      gamma"])
        self.assertTrue(lines[i + 4].startswith("preflight snapshot:"),
                        "no fourth words line before the snapshot line")

    def test_json_keeps_the_words_exactly(self):
        self.send_back(words=self.WORDS)
        self.assertEqual(self.doc()["returns"][0]["words"], self.WORDS)


class TestPlacement(Base):
    def test_the_list_sits_after_the_last_loop_and_before_the_moved_note_and_snapshot(self):
        self.send_back()
        # amend the plan so the digests move off the last green round
        d = Path(self.root) / "openspec" / "changes" / CHANGE / "design.md"
        d.write_text(d.read_text() + "\nAn amendment.\n")
        text = self.status()
        i_sent = text.index("sent back:")
        self.assertGreater(i_sent, text.index("authored-review: not run"))
        self.assertLess(i_sent, text.index("preflight snapshot:"))
        if "digests have moved" in text:
            self.assertLess(i_sent, text.index("digests have moved"))
        md = self.status("--markdown")
        self.assertGreater(md.index("**Sent back**"), md.index("authored-review: not run"))
        self.assertLess(md.index("**Sent back**"), md.index("Preflight snapshot:"))


class TestNoSendBacks(Base):
    def expected(self, template):
        d = self.doc()["loops"][0]["rounds"][0]
        return (template.replace("@PLAN@", d["plan_sha"][:12])
                .replace("@TASKS@", d["tasks_sha"][:12]))

    def test_text_is_what_the_shim_printed_before(self):
        self.assertEqual(self.status(), self.expected(BASELINE_TEXT))

    def test_markdown_is_what_the_shim_printed_before(self):
        self.assertEqual(self.status("--markdown"), self.expected(BASELINE_MARKDOWN))

    def test_json_returns_is_an_empty_list(self):
        self.assertEqual(self.doc()["returns"], [])


if __name__ == "__main__":
    unittest.main()
