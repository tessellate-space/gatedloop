"""Both positions reach the human with their evidence (change
`checkable-disputes`, design D4, D6; the test-discipline delta's "Both
positions reach the human with their evidence").

A human reading a halt saw the defects' details and nothing else: not what each
cited, not what the author answered. `gates tests show` now lists each defect
with its citations and the defence that answered it, in ledger order, and the
refusal past the `assertion` cap prints the whole exchange. The regressions: a
defence or a citation missing from the text or JSON form; the exchange out of
ledger order (a defect, its defence and the next defect must read as they
happened); an existing JSON key, or the shape of a `defect_log` entry,
changed under a consumer; a legacy kindless defect not reading as `assertion`
or a citation-free row growing a `cites` line; a task with no defect or
defence listed; and the cap refusal losing the defences, the citations or a
detail, or numbering defences as defects.

Real git in a throwaway repository driving the shim as the loop does
(`_dispute_fixture.DisputeRepo`); the output is read back as a human or the
session brief would read it.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import json
import unittest

from _dispute_fixture import (
    CHANGE, LEDGER, ORDERS_REL, SCENARIO_ORDERS, DisputeRepo, out,
)

PLACED = f"{ORDERS_REL}:12"
WHY = "the spec requires 409"
D1 = "asserts 200 where the spec says 409"
D2 = "still asserts the wrong status"
D3 = "a third round"
MANIFEST_CITE = ".gates.yaml:1"  # task 1.2 is never placed here; the manifest is always committed

TASK_KEYS = {"tests", "no_behaviour", "characterization", "placed", "defects",
             "defects_by_kind", "defect_log", "oracle", "rewrites"}


class ExchangeCase(unittest.TestCase):
    def setUp(self):
        self.repo = DisputeRepo()
        self.addCleanup(self.repo.cleanup)

    def exchange(self):
        """Task 1.1: a defect, the author's defence, a second defect."""
        repo = self.repo
        repo.place("1.1")
        repo.run_unit("1.1", passing=False)
        self.assertEqual(repo.defect("1.1", "assertion", D1, PLACED, SCENARIO_ORDERS).returncode, 0)
        repo.restore_held("1.1", ORDERS_REL)
        self.assertEqual(repo.defend("1.1", WHY, SCENARIO_ORDERS).returncode, 0)
        self.assertEqual(repo.defect("1.1", "assertion", D2, PLACED).returncode, 0)

    def legacy_defect(self, task, detail):
        with (self.repo.root / LEDGER).open("a") as f:
            f.write(json.dumps({
                "ts": "2026-09-01T00:00:00+00:00", "gate": "test-defect", "exit": None,
                "duration_ms": 0, "change": CHANGE, "task": task, "detail": detail,
            }) + "\n")

    def show_json(self):
        r = self.repo.gates("tests", "show", CHANGE, "--json")
        self.assertEqual(r.returncode, 0, out(r))
        return json.loads(r.stdout)

    def show_lines(self):
        r = self.repo.gates("tests", "show", CHANGE)
        self.assertEqual(r.returncode, 0, out(r))
        return r.stdout.splitlines()


class ShowJsonTest(ExchangeCase):
    def test_exchanges_lists_defect_defence_defect_in_ledger_order(self):
        self.exchange()

        doc = self.show_json()

        self.assertEqual(doc["exchanges"]["1.1"], [
            {"event": "test-defect", "kind": "assertion", "detail": D1, "cites": [PLACED, SCENARIO_ORDERS]},
            {"event": "test-defence", "kind": None, "detail": WHY, "cites": [SCENARIO_ORDERS]},
            {"event": "test-defect", "kind": "assertion", "detail": D2, "cites": [PLACED]},
        ])

    def test_only_tasks_with_a_defect_or_defence_are_listed(self):
        self.exchange()
        self.legacy_defect("1.2", "legacy")

        doc = self.show_json()

        self.assertEqual(set(doc["exchanges"]), {"1.1", "1.2"})

    def test_no_exchanges_when_there_is_no_defect(self):
        self.assertEqual(self.show_json()["exchanges"], {})

    def test_a_legacy_kindless_defect_reads_as_assertion_with_no_citations(self):
        self.legacy_defect("1.2", "legacy")

        doc = self.show_json()

        self.assertEqual(doc["exchanges"]["1.2"], [
            {"event": "test-defect", "kind": "assertion", "detail": "legacy", "cites": []},
        ])

    def test_a_defect_recorded_under_an_earlier_handoff_has_no_citations_listed(self):
        self.repo.age_handoffs()
        self.assertEqual(self.repo.defect("1.2", "setup", "fixture path").returncode, 0)

        doc = self.show_json()

        self.assertEqual(doc["exchanges"]["1.2"], [
            {"event": "test-defect", "kind": "setup", "detail": "fixture path", "cites": []},
        ])

    def test_every_existing_key_and_defect_log_entry_is_left_as_it_was(self):
        self.exchange()

        task = self.show_json()["tasks"]["1.1"]

        self.assertEqual(set(task), TASK_KEYS)
        self.assertEqual(task["defects"], 2)
        self.assertEqual(task["defects_by_kind"], {"assertion": 2, "setup": 0, "green": 0})
        self.assertEqual(task["defect_log"], [
            {"kind": "assertion", "detail": D1},
            {"kind": "assertion", "detail": D2},
        ])


class ShowTextTest(ExchangeCase):
    def test_each_defect_and_defence_is_listed_in_order_with_its_citations(self):
        self.exchange()

        lines = self.show_lines()

        at = {}
        for name, needle in (("d1", D1), ("defence", f"        defence: {WHY}"), ("d2", D2)):
            hits = [i for i, line in enumerate(lines) if needle in line]
            self.assertEqual(len(hits), 1, f"{name}: {needle!r} in {lines}")
            at[name] = hits[0]
        self.assertLess(at["d1"], at["defence"])
        self.assertLess(at["defence"], at["d2"])
        self.assertEqual(lines[at["d1"] + 1], f"          cites: {PLACED}, {SCENARIO_ORDERS}")
        self.assertEqual(lines[at["defence"]], f"        defence: {WHY}")
        self.assertEqual(lines[at["defence"] + 1], f"          cites: {SCENARIO_ORDERS}")
        self.assertEqual(lines[at["d2"] + 1], f"          cites: {PLACED}")

    def test_a_row_with_no_citations_is_followed_by_no_cites_line(self):
        self.legacy_defect("1.2", "legacy defect")

        lines = self.show_lines()

        (i,) = [n for n, line in enumerate(lines) if "legacy defect" in line]
        self.assertFalse(any("cites:" in line for line in lines[i:i + 2]), lines[i:i + 2])


class CapRefusalTest(ExchangeCase):
    def test_the_refusal_prints_every_defect_and_defence_with_citations(self):
        self.exchange()
        before = len(self.repo.rows())

        r = self.repo.defect("1.1", "assertion", D3, PLACED)

        self.assertEqual(r.returncode, 1, out(r))
        self.assertEqual(len(self.repo.rows()), before)
        self.assertIn("gates halt record oracle-conflict", r.stderr)
        lines = r.stderr.splitlines()
        expected = [
            f"  defect 1 (assertion): {D1}",
            f"    cites: {PLACED}, {SCENARIO_ORDERS}",
            f"  defence: {WHY}",
            f"    cites: {SCENARIO_ORDERS}",
            f"  defect 2 (assertion): {D2}",
            f"    cites: {PLACED}",
        ]
        start = lines.index(expected[0])
        self.assertEqual(lines[start:start + len(expected)], expected)

    def test_a_row_without_citations_has_no_cites_line_and_a_legacy_row_reads_as_assertion(self):
        self.legacy_defect("1.2", "legacy one")
        self.assertEqual(self.repo.defect("1.2", "assertion", "second one", MANIFEST_CITE).returncode, 0)

        r = self.repo.defect("1.2", "assertion", "third one", MANIFEST_CITE)

        self.assertEqual(r.returncode, 1, out(r))
        lines = r.stderr.splitlines()
        i = lines.index("  defect 1 (assertion): legacy one")
        self.assertEqual(lines[i + 1], "  defect 2 (assertion): second one")
        self.assertEqual(lines[i + 2], f"    cites: {MANIFEST_CITE}")

    def test_the_details_are_no_longer_joined_on_one_line(self):
        self.exchange()

        r = self.repo.defect("1.1", "assertion", D3, PLACED)

        self.assertNotIn(f"{D1}; {D2}", r.stderr)


if __name__ == "__main__":
    unittest.main()
