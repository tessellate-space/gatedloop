"""`gates stats --digest`: one change's ledger as one document (change
`ledger-digest`, task 1.1; design D2 to D6).

Each test drives the real shim on a real repository with a hand-written ledger
(`_digest_fixture`). The rich ledger's document is read once per class and each
test asserts one scenario of the `gate-economics` requirements against it.
"""

import json
import tempfile
import unittest

import _digest_fixture as fx

TASK_KEYS = ["defects", "defences", "halts", "red_green", "restarts"]
TOP_KEYS = ["change", "data_quality", "plan", "reviews", "schema", "tasks"]


def _key_orders(text):
    """Every JSON object's keys in the order the text prints them."""
    orders = []

    def hook(pairs):
        orders.append([k for k, _ in pairs])
        return dict(pairs)

    json.loads(text, object_pairs_hook=hook)
    return orders


class DigestOfRichLedgerTest(unittest.TestCase):
    """The rich ledger: every row kind the digest reads."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = fx.make_repo(cls._tmp.name)
        fx.write_ledger(cls.root, fx.rich_ledger())
        cls.ledger_before = fx.ledger_bytes(cls.root)
        cls.files_before = fx.state_files(cls.root)
        cls.json_run = fx.digest(cls.root, "--json")
        cls.human_run = fx.digest(cls.root)
        cls.ledger_after = fx.ledger_bytes(cls.root)
        cls.files_after = fx.state_files(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def doc(self):
        r = self.json_run
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def task(self, task_id):
        tasks = self.doc()["tasks"]
        self.assertIn(task_id, tasks)
        return tasks[task_id]

    # -- red-to-green pairs (D3) ------------------------------------------------

    def test_red_red_green_is_one_entry_and_a_first_run_green_gate_has_none(self):
        self.assertEqual(self.task("1.1")["red_green"],
                         [{"gate": "unit", "attempts": 3, "resolved": True}])

    def test_a_streak_with_no_later_green_is_unresolved_by_file_order(self):
        # The rows' timestamps run backwards: ordering by `ts` would read them
        # as red, red, green and call the streak resolved.
        self.assertEqual(self.task("1.2")["red_green"],
                         [{"gate": "ci", "attempts": 2, "resolved": False}])

    def test_two_streaks_of_one_gate_are_two_entries_in_order(self):
        self.assertEqual(self.task("1.3")["red_green"],
                         [{"gate": "ci", "attempts": 2, "resolved": True},
                          {"gate": "ci", "attempts": 2, "resolved": True}])

    def test_a_precondition_refusal_joins_no_streak_and_is_counted(self):
        self.assertEqual(self.task("1.4")["red_green"], [])
        self.assertEqual(self.doc()["data_quality"]["precondition_refusals"], 1)

    # -- halts, defects, defences, restarts (D4) --------------------------------

    def test_a_halt_followed_by_a_task_start_is_resolved(self):
        self.assertEqual(self.task("2.1")["halts"],
                         [{"cause": "stalled", "detail": "waited on the oracle",
                           "resolved": True}])

    def test_a_halt_with_no_later_task_start_is_outstanding_and_its_detail_bounded(self):
        halts = self.task("3.1")["halts"]
        self.assertEqual(len(halts), 1)
        self.assertEqual(halts[0]["cause"], "weak-spec")
        self.assertIs(halts[0]["resolved"], False)
        self.assertEqual(halts[0]["detail"], fx.LONG_DETAIL[:200] + "…")

    def test_a_halt_without_a_task_reports_under_none(self):
        halts = self.task("(none)")["halts"]
        self.assertEqual([h["cause"] for h in halts], ["environment"])

    def test_defects_defences_and_restarts(self):
        t = self.task("4.1")
        self.assertEqual(t["defects"], [{"kind": "setup", "cites": ["tests/a.py"],
                                         "detail": "import path is wrong"}])
        self.assertEqual(t["defences"], [{"cites": ["specs/x"],
                                          "detail": "the scenario requires it"}])
        self.assertEqual(t["restarts"], 2)

    def test_a_defect_with_null_cites_reports_an_empty_list(self):
        self.assertEqual(self.task("4.2")["defects"],
                         [{"kind": "green", "cites": [],
                           "detail": "passed before any implementation"}])

    # -- reviews and the plan loop (D5) -----------------------------------------

    def test_review_and_plan_rows_are_not_gate_rows(self):
        doc = self.doc()
        self.assertNotIn("5.1", doc["tasks"])
        self.assertEqual(doc["data_quality"]["gate_rows_without_task"], 0)

    def test_reviews_carry_verdict_and_via_in_file_order(self):
        self.assertEqual(self.doc()["reviews"], [
            {"task": "5.1", "verdict": "findings", "via": "inline", "scope": "task",
             "attempt": 1},
            {"task": "5.1", "verdict": "clean", "via": "subagent", "scope": "task",
             "attempt": 2},
            {"task": "5.1", "verdict": "clean", "via": None, "scope": "task",
             "attempt": 3},
        ])

    def test_the_plan_loop_counts_returns_and_checker_returns(self):
        self.assertEqual(self.doc()["plan"], {
            "loops": 2, "rounds": 3, "stalls": 1, "resumes": 1,
            "returns": [{"by": "human", "class": "scope"}],
            "checker_returns": {"lens:gatedloop.implementability": 1, "test-author": 1},
        })

    def test_send_back_words_and_ref_appear_nowhere(self):
        for run in (self.json_run, self.human_run):
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertNotIn(fx.WORDS, run.stdout)
            self.assertNotIn("SENDBACK-REF-MUST-NOT-APPEAR", run.stdout)

    # -- the document (D6) ------------------------------------------------------

    def test_the_document_has_exactly_its_keys_sorted_at_every_level(self):
        doc = self.doc()  # the whole of stdout parses as one document
        self.assertEqual(sorted(doc), TOP_KEYS)
        self.assertEqual(doc["change"], fx.CHANGE)
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(sorted(doc["data_quality"]),
                         ["gate_rows_without_task", "precondition_refusals",
                          "skipped_lines"])
        for task_id, entry in doc["tasks"].items():
            self.assertEqual(sorted(entry), TASK_KEYS, task_id)
        for keys in _key_orders(self.json_run.stdout):
            self.assertEqual(keys, sorted(keys))

    # -- read-only --------------------------------------------------------------

    def test_the_digest_writes_nothing(self):
        self.assertEqual(self.human_run.returncode, 0,
                         self.human_run.stdout + self.human_run.stderr)
        self.assertEqual(self.ledger_after, self.ledger_before)
        self.assertEqual(self.files_after, self.files_before)


class DigestOfOtherLedgersTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = fx.make_repo(self._tmp.name)

    def test_an_all_green_ledger_has_empty_entries(self):
        fx.write_ledger(self.root, fx.green_ledger())
        doc = fx.digest_json(self, self.root)
        self.assertEqual(sorted(doc["tasks"]), ["1.1", "1.2"])
        for entry in doc["tasks"].values():
            self.assertEqual(entry, {"defects": [], "defences": [], "halts": [],
                                     "red_green": [], "restarts": 0})
        self.assertEqual(doc["plan"]["loops"], 0)
        self.assertEqual(doc["reviews"], [])

    def test_a_malformed_or_old_row_is_tolerated(self):
        fx.write_ledger(self.root, fx.malformed_ledger())
        doc = fx.digest_json(self, self.root)
        self.assertEqual(doc["data_quality"]["skipped_lines"], 1)
        self.assertEqual(doc["data_quality"]["gate_rows_without_task"], 1)
        self.assertEqual([r["via"] for r in doc["reviews"]], [None])
        self.assertNotIn("(none)", doc["tasks"])

    def test_the_human_report(self):
        fx.write_ledger(self.root, fx.human_report_ledger())
        r = fx.digest(self.root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        stripped = [ln.strip() for ln in lines]
        self.assertIn(f"=== {fx.CHANGE} (digest) ===", stripped)
        for task_line, detail_line in (
                ("task 1.1", "red-green: unit x2 resolved"),
                ("task 2.1", "halt: stalled resolved - waited on the oracle")):
            self.assertIn(task_line, stripped, r.stdout)
            following = lines[stripped.index(task_line) + 1]
            self.assertEqual(following.strip(), detail_line, r.stdout)
            self.assertNotEqual(following, following.lstrip(), "not indented")
        for expected in ("reviews: 1 (clean 1, findings 0; subagent 1, inline 0)",
                         "plan: loops 1, rounds 1, stalls 0, resumes 0, send-backs 0",
                         "skipped lines 1, gate rows without a task 0, "
                         "precondition refusals 0"):
            self.assertTrue(any(expected in ln for ln in stripped),
                            f"{expected!r} not in:\n{r.stdout}")

    def test_a_missing_ledger_is_refused_as_gates_stats_refuses_it(self):
        plain = fx.stats(self.root, "--change", fx.CHANGE)
        r = fx.digest(self.root)
        self.assertEqual(plain.returncode, 1, plain.stdout + plain.stderr)
        self.assertEqual((r.returncode, r.stderr), (1, plain.stderr))

    def test_an_unknown_change_is_refused_as_gates_stats_refuses_it(self):
        fx.write_ledger(self.root, fx.green_ledger())
        plain = fx.stats(self.root, "--change", "no-such-change")
        r = fx.digest(self.root, change="no-such-change")
        self.assertEqual(plain.returncode, 1, plain.stdout + plain.stderr)
        self.assertEqual((r.returncode, r.stderr), (1, plain.stderr))


if __name__ == "__main__":
    unittest.main()
