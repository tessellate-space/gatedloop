"""`gates plan returned` (openspec change `plan-send-backs`, task 1.1).

Stdlib only. Every test drives the shim as a subprocess against a throwaway git
repository holding one plan and reads the durable ledger it leaves behind.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import (  # noqa: E402
    CHANGE, CLASSES, SENDERS, approval_sha, git, ledger_bytes, make_repo,
    open_round, rows, run,
)

URL = "https://example.test/pr/12#review-3"


def returned(root, *flags, change=CHANGE):
    return run(root, "plan", "returned", change, *flags)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)


class TestRecordedRow(Base):
    def test_a_send_back_appends_one_row_with_every_field(self):
        # Fails if the row is not written, or drops the digests / loop join.
        open_round(self.root)
        before = rows(self.root)
        r = returned(self.root, "--by", "human", "--class", "scope",
                     "--words", "Drop the CSV export; that is another change.",
                     "--ref", URL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        after = rows(self.root)
        self.assertEqual(len(after), len(before) + 1)
        row = after[-1]
        round_row = next(x for x in before if x["gate"] == "plan-round")
        self.assertEqual(row["gate"], "plan-returned")
        self.assertEqual(row["change"], CHANGE)
        self.assertEqual(row["by"], "human")
        self.assertEqual(row["cause"], "scope")
        self.assertEqual(row["words"], "Drop the CSV export; that is another change.")
        self.assertEqual(row["ref"], URL)
        self.assertIsNone(row["detail"])
        self.assertEqual(row["plan_sha"], approval_sha(self.root))
        self.assertEqual(row["tasks_sha"], round_row["tasks_sha"])
        self.assertEqual(row["loop"], 1)
        for k in ("exit", "task", "tree", "attempt", "verdict", "outcome"):
            self.assertIsNone(row[k], k)
        # the same fixed shape as every other row, plus the three new fields
        self.assertEqual(set(row), set(round_row))
        self.assertTrue({"by", "words", "ref"} <= set(round_row))

    def test_other_row_kinds_carry_the_new_fields_as_null(self):
        # Fails if `by`/`words`/`ref` are absent from the union.
        open_round(self.root)
        round_row = next(x for x in rows(self.root) if x["gate"] == "plan-round")
        for k in ("by", "words", "ref"):
            self.assertIn(k, round_row)
            self.assertIsNone(round_row[k])
        self.assertEqual(round_row["v"], 1)

    def test_other_with_detail_is_recorded(self):
        r = returned(self.root, "--by", "reviewer", "--class", "other",
                     "--detail", "a licensing question", "--words", "check the licence")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        row = rows(self.root)[-1]
        self.assertEqual((row["cause"], row["detail"]), ("other", "a licensing question"))

    def test_every_class_and_sender_is_accepted(self):
        for cls in CLASSES:
            for by in SENDERS:
                with self.subTest(cls=cls, by=by):
                    extra = ["--detail", "d"] if cls == "other" else []
                    r = returned(self.root, "--by", by, "--class", cls,
                                 "--words", "w", *extra)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(rows(self.root)), len(CLASSES) * len(SENDERS))

    def test_quotes_and_a_newline_in_words_are_kept_byte_for_byte(self):
        words = 'He said "no" and\nwrote $HOME and `x`'
        r = returned(self.root, "--by", "human", "--class", "nit", "--words", words)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rows(self.root)[-1]["words"], words)
        # still one JSON line per row
        self.assertEqual(len(ledger_bytes(self.root).splitlines()), 1)

    def test_words_from_a_file_are_kept_byte_for_byte(self):
        text = 'Use "this", not $THAT or `those`.\nSecond line.\n\n'
        f = Path(self._tmp.name) / "plan-send-backs-words.txt"
        f.write_bytes(text.encode("utf-8"))
        r = returned(self.root, "--by", "reviewer", "--class", "approach",
                     "--words-file", str(f))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rows(self.root)[-1]["words"], text)

    def test_non_ascii_words_survive(self):
        f = Path(self._tmp.name) / "plan-send-backs-words.txt"
        f.write_bytes("zażółć gęślą jaźń — ok\n".encode("utf-8"))
        r = returned(self.root, "--by", "human", "--class", "nit", "--words-file", str(f))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rows(self.root)[-1]["words"], "zażółć gęślą jaźń — ok\n")


class TestRefusals(Base):
    """Each refusal exits 1 and leaves the ledger byte-identical (or absent)."""

    def refused(self, *flags, expect=(), change=CHANGE):
        before = ledger_bytes(self.root)
        r = returned(self.root, *flags, change=change)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for word in expect:
            self.assertIn(word, r.stderr)
        self.assertEqual(ledger_bytes(self.root), before)
        return r

    def check_all(self):
        bad = Path(self._tmp.name) / "plan-send-backs-bad.txt"
        bad.write_bytes(b"\xff\xfe not utf-8 \x80")
        good = Path(self._tmp.name) / "plan-send-backs-good.txt"
        good.write_text("fine\n")
        ok = ("--by", "human", "--class", "scope")
        self.refused("--by", "human", "--class", "typo", "--words", "fix the title",
                     expect=["typo"] + list(CLASSES))
        self.refused("--by", "checker", "--class", "scope", "--words", "x",
                     expect=["checker", "human", "reviewer", "sender"])
        self.refused("--by", "human", "--class", "other", "--words", "x",
                     expect=["other", "detail"])
        self.refused(*ok, "--words", "", expect=["words"])
        self.refused(*ok, "--words", "  \t\n ", expect=["words"])
        self.refused(*ok, "--words", "x", "--words-file", str(good))
        self.refused(*ok)
        self.refused(*ok, "--words-file", str(Path(self._tmp.name) / "plan-send-backs-nope.txt"))
        self.refused(*ok, "--words-file", str(bad))
        blank = Path(self._tmp.name) / "plan-send-backs-blank.txt"
        blank.write_text(" \n\n")
        self.refused(*ok, "--words-file", str(blank), expect=["words"])

    def test_refusals_leave_an_absent_ledger_absent(self):
        self.check_all()
        self.assertIsNone(ledger_bytes(self.root))

    def test_refusals_leave_an_existing_ledger_byte_identical(self):
        open_round(self.root)
        self.assertIsNotNone(ledger_bytes(self.root))
        self.check_all()

    def test_an_unknown_change_exits_1(self):
        self.refused("--by", "human", "--class", "scope", "--words", "x",
                     expect=["missing"], change="missing")
        self.assertFalse((Path(self.root) / ".gatedloop" / "runs" / "missing.jsonl").exists())


class TestWhereverThePlanIs(Base):
    def test_loop_unset_writes_no_plan_round_or_plan_review_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=())
            r = returned(root, "--by", "reviewer", "--class", "collision",
                         "--words", "ADR 0007 is taken")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual([x["gate"] for x in rows(root)], ["plan-returned"])

    def test_it_writes_on_a_plan_branch_with_no_round_open(self):
        git(self.root, "checkout", "-q", "-b", f"plan/{CHANGE}")
        r = returned(self.root, "--by", "human", "--class", "decision", "--words", "30 days")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([x["gate"] for x in rows(self.root)], ["plan-returned"])


if __name__ == "__main__":
    unittest.main()
