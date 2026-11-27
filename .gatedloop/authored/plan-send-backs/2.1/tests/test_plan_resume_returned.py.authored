"""`gates plan resume` records the send-back it answers (openspec change
`plan-send-backs`, task 2.1). Stdlib only; real repositories, shim as subprocess."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import (  # noqa: E402
    CHANGE, approval_sha, ledger_bytes, make_repo, open_round, rows, run,
)


def resume(root, *flags):
    return run(root, "plan", "resume", CHANGE, "--reason", "retention: 30 days", *flags)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)
        open_round(self.root)
        # the loop stops on a question only a human can answer
        report = Path(self._tmp.name) / "plan-send-backs-question.md"
        report.write_text("Which retention: (a) 30 days, (b) 90 days?\n")
        q = run(self.root, "plan", "record", CHANGE, "--checker",
                "lens:gatedloop.implementability", "--verdict", "question",
                "--report", str(report))
        self.assertEqual(q.returncode, 0, q.stdout + q.stderr)


class TestResumeWithASendBack(Base):
    def test_both_rows_are_written_in_order_and_the_next_round_opens_a_new_loop(self):
        # Fails if the send-back is dropped, written after the resume, or the
        # resume stops starting a new loop.
        before = len(rows(self.root))
        r = resume(self.root, "--by", "human", "--class", "decision",
                   "--words", "Take option (a), 30 days.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        new = rows(self.root)[before:]
        self.assertEqual([x["gate"] for x in new], ["plan-returned", "plan-round"])
        sent, res = new
        self.assertEqual((sent["by"], sent["cause"], sent["words"]),
                         ("human", "decision", "Take option (a), 30 days."))
        self.assertEqual(res["outcome"], "resume")
        self.assertEqual(res["detail"], "retention: 30 days")
        self.assertEqual(sent["plan_sha"], res["plan_sha"])
        self.assertEqual(sent["plan_sha"], approval_sha(self.root))
        nxt = run(self.root, "plan", "round", CHANGE, "--tier", "full")
        self.assertEqual(nxt.returncode, 0, nxt.stdout + nxt.stderr)
        self.assertIn("round 1 of 3 opened (loop 2)", nxt.stdout)

    def test_the_words_may_come_from_a_file_and_ref_and_detail_are_kept(self):
        f = Path(self._tmp.name) / "plan-send-backs-words.txt"
        text = 'He said "30"\nand $HOME\n'
        f.write_bytes(text.encode("utf-8"))
        r = resume(self.root, "--by", "reviewer", "--class", "other", "--detail", "retention",
                   "--words-file", str(f), "--ref", "https://example.test/pr/9")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sent = rows(self.root)[-2]
        self.assertEqual((sent["gate"], sent["words"], sent["ref"], sent["detail"]),
                         ("plan-returned", text, "https://example.test/pr/9", "retention"))


class TestResumeRefusals(Base):
    def refused(self, *flags, expect=()):
        before = ledger_bytes(self.root)
        r = resume(self.root, *flags)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for word in expect:
            self.assertIn(word, r.stderr)
        self.assertEqual(ledger_bytes(self.root), before, "no row may be written")

    def test_class_alone_names_by_and_words(self):
        self.refused("--class", "scope", expect=["--by", "--words"])

    def test_ref_alone_names_the_three(self):
        self.refused("--ref", "https://example.test/pr/12",
                     expect=["--by", "--class", "--words"])

    def test_detail_alone_names_the_three(self):
        self.refused("--detail", "x", expect=["--by", "--class", "--words"])

    def test_words_alone_names_by_and_class(self):
        self.refused("--words", "x", expect=["--by", "--class"])

    def test_an_invalid_class_writes_neither_row(self):
        self.refused("--by", "human", "--class", "typo", "--words", "x", expect=["typo"])

    def test_an_invalid_sender_writes_neither_row(self):
        self.refused("--by", "checker", "--class", "scope", "--words", "x", expect=["checker"])

    def test_other_without_detail_writes_neither_row(self):
        self.refused("--by", "human", "--class", "other", "--words", "x", expect=["detail"])

    def test_blank_words_and_both_sources_write_neither_row(self):
        self.refused("--by", "human", "--class", "scope", "--words", "   ")
        f = Path(self._tmp.name) / "plan-send-backs-w.txt"
        f.write_text("x\n")
        self.refused("--by", "human", "--class", "scope", "--words", "x",
                     "--words-file", str(f))

    def test_a_refused_resume_does_not_start_a_new_loop(self):
        self.refused("--class", "scope")
        nxt = run(self.root, "plan", "round", CHANGE, "--tier", "full")
        self.assertNotEqual(nxt.returncode, 0)  # the question still blocks a round


class TestPlainResumeUnchanged(Base):
    def test_a_plain_resume_appends_exactly_one_row(self):
        before = len(rows(self.root))
        r = resume(self.root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        new = rows(self.root)[before:]
        self.assertEqual([(x["gate"], x["outcome"]) for x in new], [("plan-round", "resume")])
        self.assertEqual(new[0]["detail"], "retention: 30 days")
        self.assertIsNone(new[0]["by"])


if __name__ == "__main__":
    unittest.main()
