"""`gates stats --plans` (openspec change `plan-send-backs`, task 3.2).

Stdlib only. Ledgers are hand-written, row by row, into a throwaway git
repository, so each test pins one input and one printed answer.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import CLASSES, SENDERS, append_row, make_repo, run  # noqa: E402

NOTE = ("Send-backs are counted only where someone recorded them, and only on the ledgers "
        "this checkout holds: a plan PR closed without merging keeps its rows on its plan "
        "branch.")
ZERO_CLASSES = {c: 0 for c in CLASSES}
ZERO_SENDERS = {s: 0 for s in SENDERS}


def classes(**counts):
    return {**ZERO_CLASSES, **counts}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)

    def back(self, change, by, cls, ts, **extra):
        return append_row(self.root, change, gate="plan-returned", by=by, cause=cls,
                          words="w", ts=ts, **extra)

    def review(self, change, checker, verdict, ts="2026-10-02T09:00:00+00:00"):
        return append_row(self.root, change, gate="plan-review", checker=checker,
                          verdict=verdict, loop=1, round=1, ts=ts)

    def stats(self, *flags, code=0):
        r = run(self.root, "stats", "--plans", *flags)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r

    def doc(self, *flags):
        return json.loads(self.stats(*flags, "--json").stdout)


def keys_are_sorted(value):
    if isinstance(value, dict):
        return list(value) == sorted(value) and all(keys_are_sorted(v) for v in value.values())
    if isinstance(value, list):
        return all(keys_are_sorted(v) for v in value)
    return True


class TestOneChange(Base):
    def setUp(self):
        super().setUp()
        self.back("plan-a", "human", "scope", "2026-10-05T10:00:00+00:00")
        self.back("plan-a", "reviewer", "collision", "2026-10-07T10:00:00+00:00")
        self.review("plan-a", "lens:gatedloop.implementability", "findings")
        self.review("plan-a", "lens:gatedloop.zero-decision", "clean")
        self.review("plan-a", "plan-check", "clean")
        self.review("plan-a", "authored-review", "clean")
        self.review("plan-a", "dry-run", "question")
        append_row(self.root, "plan-a", gate="plan-round", outcome="resume", loop=2, round=0)
        append_row(self.root, "plan-a", gate="plan-round", outcome="open", loop=2, round=1)

    def test_counts_by_sender_class_and_checker(self):
        # Fails if a count, a zero, or the checker breakdown is wrong.
        doc = self.doc("--change", "plan-a")
        self.assertEqual(len(doc["changes"]), 1)
        c = doc["changes"][0]
        self.assertEqual(c, {
            "change": "plan-a", "returns": 2,
            "by": {"human": 1, "reviewer": 1},
            "class": classes(scope=1, collision=1),
            "checker_returns": {"dry-run": 1, "lens:gatedloop.implementability": 1},
            "resumes": 1, "first_ts": "2026-10-05T10:00:00+00:00",
        })

    def test_a_checker_that_was_only_clean_is_omitted(self):
        c = self.doc("--change", "plan-a")["changes"][0]
        for clean_only in ("lens:gatedloop.zero-decision", "plan-check", "authored-review"):
            self.assertNotIn(clean_only, c["checker_returns"])

    def test_per_change_objects_carry_no_months_key(self):
        doc = self.doc("--change", "plan-a")
        self.assertNotIn("months", doc["changes"][0])
        self.assertNotIn("months", doc["aggregate"])

    def test_json_shape_and_order_under_change_and_all(self):
        for flags in (("--change", "plan-a"), ("--all",)):
            with self.subTest(flags=flags):
                r = self.stats(*flags, "--json")
                doc = json.loads(r.stdout)  # exactly one document, nothing interleaved
                self.assertEqual(set(doc), {"changes", "aggregate", "data_quality"})
                self.assertEqual(set(doc["aggregate"]),
                                 {"returns", "by", "class", "checker_returns", "resumes",
                                  "trend"})
                self.assertEqual(set(doc["data_quality"]),
                                 {"unparseable_lines", "rows_without_ts", "malformed_returns"})
                self.assertTrue(keys_are_sorted(doc))

    def test_the_output_is_deterministic(self):
        self.assertEqual(self.stats("--change", "plan-a", "--json").stdout,
                         self.stats("--change", "plan-a", "--json").stdout)

    def test_the_idle_gap_is_accepted_and_ignored(self):
        plain = self.stats("--change", "plan-a")
        gap = self.stats("--change", "plan-a", "--idle-gap", "5")
        self.assertEqual(gap.stdout, plain.stdout)

    def test_human_per_change_block_line_for_line(self):
        out = self.stats("--change", "plan-a").stdout.splitlines()
        i = out.index("=== plan-a ===")
        self.assertEqual(out[i:i + 8], [
            "=== plan-a ===",
            "returns:         2",
            "by sender:       human 1, reviewer 1",
            "by class:        scope 1, approach 0, spec-gap 0, decision 0, collision 1, "
            "drift 0, safety 0, nit 0, other 0",
            "checker returns: dry-run 1, lens:gatedloop.implementability 1",
            "resumes:         1",
            "first send-back: 2026-10-05T10:00:00+00:00",
            "",
        ])

    def test_human_report_discloses_and_ends_with_the_closing_note(self):
        lines = self.stats("--change", "plan-a").stdout.rstrip("\n").splitlines()
        self.assertEqual(lines[-1], NOTE)
        self.assertIn("data quality: 0 unparseable line(s) skipped, 0 send-back row(s) had "
                      "no usable timestamp, 0 malformed send-back row(s)", lines)
        self.assertLess(lines.index("data quality: 0 unparseable line(s) skipped, 0 "
                                    "send-back row(s) had no usable timestamp, 0 malformed "
                                    "send-back row(s)"), len(lines) - 1)

    def test_a_change_with_no_checker_returns_says_none(self):
        self.back("plan-b", "human", "nit", "2026-10-09T10:00:00+00:00")
        out = self.stats("--change", "plan-b").stdout
        self.assertIn("checker returns: none", out.splitlines())


class TestChangeWithOnlyGateRows(Base):
    def test_zero_send_backs_and_every_class_at_zero(self):
        append_row(self.root, "plan-g", gate="ci", exit=0, duration_ms=5, task="1.1")
        r = self.stats("--change", "plan-g", "--json")
        c = json.loads(r.stdout)["changes"][0]
        self.assertEqual(c["returns"], 0)
        self.assertEqual(c["by"], ZERO_SENDERS)
        self.assertEqual(c["class"], ZERO_CLASSES)
        self.assertEqual(c["checker_returns"], {})
        self.assertEqual((c["resumes"], c["first_ts"]), (0, None))
        out = self.stats("--change", "plan-g").stdout.splitlines()
        self.assertIn("first send-back: unknown", out)


class TestAggregateAndTrend(Base):
    def setUp(self):
        super().setUp()
        self.back("plan-a", "human", "scope", "2026-09-30T23:59:59+00:00")
        self.back("plan-a", "reviewer", "scope", "2026-10-01T00:00:00+00:00")
        self.back("plan-b", "human", "nit", "2026-10-15T12:00:00+00:00")
        append_row(self.root, "plan-b", gate="ci", exit=0, duration_ms=1, task="1.1",
                   ts="2026-08-01T00:00:00+00:00")
        self.review("plan-b", "lens:gatedloop.implementability", "findings")
        self.review("plan-a", "lens:gatedloop.implementability", "question")

    def test_the_trend_counts_each_send_back_under_its_own_month(self):
        agg = self.doc("--all")["aggregate"]
        self.assertEqual(agg["trend"], {
            "2026-09": classes(scope=1),
            "2026-10": classes(scope=1, nit=1),
        })  # no 2026-08: its only row is a gate row

    def test_totals_are_the_per_change_totals_summed(self):
        doc = self.doc("--all")
        agg = doc["aggregate"]
        self.assertEqual([c["change"] for c in doc["changes"]], ["plan-a", "plan-b"])
        self.assertEqual(agg["returns"], 3)
        self.assertEqual(agg["by"], {"human": 2, "reviewer": 1})
        self.assertEqual(agg["class"], classes(scope=2, nit=1))
        self.assertEqual(agg["checker_returns"], {"lens:gatedloop.implementability": 2})
        self.assertEqual(agg["resumes"], 0)

    def test_human_aggregate_block_and_trend_lines(self):
        out = self.stats("--all").stdout.splitlines()
        i = out.index("=== all changes ===")
        self.assertEqual(out[i:i + 6], [
            "=== all changes ===",
            "returns:         3",
            "by sender:       human 2, reviewer 1",
            "by class:        scope 2, approach 0, spec-gap 0, decision 0, collision 0, "
            "drift 0, safety 0, nit 1, other 0",
            "checker returns: lens:gatedloop.implementability 2",
            "resumes:         0",
        ])
        self.assertNotIn("first send-back:", "\n".join(out[i:]))
        self.assertEqual(out[i + 6:i + 8], [
            "trend 2026-09: scope 1, approach 0, spec-gap 0, decision 0, collision 0, "
            "drift 0, safety 0, nit 0, other 0",
            "trend 2026-10: scope 1, approach 0, spec-gap 0, decision 0, collision 0, "
            "drift 0, safety 0, nit 1, other 0",
        ])
        self.assertEqual(out[-1], NOTE)


class TestRefusedCombinations(Base):
    def test_each_combination_exits_1_before_reading_anything(self):
        for other in (["--outcomes"], ["--cost"], ["--epic", "e"]):
            with self.subTest(other=other):
                # `nope` has no ledger: only the combination refusal can be the answer
                r = self.stats("--change", "nope", *other, code=1)
                self.assertIn("combin", r.stderr.lower())


class TestMissingLedger(Base):
    def test_a_missing_ledger_exits_1(self):
        r = self.stats("--change", "nope", code=1)
        self.assertIn("nope", r.stderr)


class TestDataQuality(Base):
    def test_a_send_back_with_an_unknown_class_is_counted_and_excluded(self):
        self.back("plan-a", "human", "bogus", "2026-01-01T00:00:00+00:00")  # the earliest
        self.back("plan-a", "human", "scope", "2026-10-05T10:00:00+00:00")
        doc = self.doc("--all")
        c = doc["changes"][0]
        self.assertEqual((c["returns"], c["by"], c["class"]),
                         (1, {"human": 1, "reviewer": 0}, classes(scope=1)))
        self.assertEqual(c["first_ts"], "2026-10-05T10:00:00+00:00")
        self.assertEqual(doc["aggregate"]["trend"], {"2026-10": classes(scope=1)})
        self.assertEqual(doc["data_quality"]["malformed_returns"], 1)
        out = self.stats("--all").stdout
        self.assertIn("1 malformed send-back row(s)", out)

    def test_an_unknown_sender_and_a_missing_class_are_malformed(self):
        self.back("plan-a", "checker", "scope", "2026-10-05T10:00:00+00:00")
        self.back("plan-a", "human", None, "2026-10-06T10:00:00+00:00")
        doc = self.doc("--all")
        self.assertEqual(doc["changes"][0]["returns"], 0)
        self.assertEqual(doc["data_quality"]["malformed_returns"], 2)

    def test_a_well_formed_send_back_without_a_usable_ts_is_counted_in_totals_only(self):
        self.back("plan-a", "reviewer", "drift", "not-a-date")
        self.back("plan-a", "human", "scope", "2026-10-05T10:00:00+00:00")
        doc = self.doc("--all")
        c = doc["changes"][0]
        self.assertEqual(c["returns"], 2)
        self.assertEqual(c["by"], {"human": 1, "reviewer": 1})
        self.assertEqual(c["class"], classes(scope=1, drift=1))
        self.assertEqual(c["first_ts"], "2026-10-05T10:00:00+00:00")
        self.assertEqual(doc["aggregate"]["trend"], {"2026-10": classes(scope=1)})
        self.assertEqual(doc["data_quality"]["rows_without_ts"], 1)
        self.assertEqual(doc["data_quality"]["malformed_returns"], 0)

    def test_an_unparseable_line_is_counted_and_skipped(self):
        self.back("plan-a", "human", "scope", "2026-10-05T10:00:00+00:00")
        p = Path(self.root) / ".gatedloop" / "runs" / "plan-a.jsonl"
        with p.open("a", encoding="utf-8") as fh:
            fh.write("{this is not json\n")
        doc = self.doc("--all")
        self.assertEqual(doc["data_quality"]["unparseable_lines"], 1)
        self.assertEqual(doc["changes"][0]["returns"], 1)
        self.assertIn("1 unparseable line(s) skipped", self.stats("--all").stdout)


if __name__ == "__main__":
    unittest.main()
