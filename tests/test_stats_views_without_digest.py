"""The digest changes no other view of `gates stats` (change `ledger-digest`,
task 1.3; the requirement "The digest is a view of its own and changes no other
output", design D1 and D8).

A characterization guard: on a ledger holding gate, halt, defect, defence,
restart, review and plan rows, each existing JSON view prints exactly the
top-level keys it printed before `--digest` existed, and the human report
prints no digest section. This test, not the regenerated `tests/contract.json`,
is D8's "a test pins that".
"""

import json
import tempfile
import unittest

import _digest_fixture as fx

# Each existing JSON view and its top-level keys before the digest existed.
JSON_VIEWS = (
    ((), ["changes", "idle_gap_ms", "totals"]),
    (("--cost",), ["changes", "idle_gap_ms", "totals"]),
    (("--outcomes",), ["aggregate", "changes", "data_quality"]),
    (("--plans",), ["aggregate", "changes", "data_quality"]),
)


class ViewsWithoutDigestTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = fx.make_repo(cls._tmp.name)
        fx.write_ledger(cls.root, fx.rich_ledger())

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_each_json_view_keeps_its_top_level_keys(self):
        for view, keys in JSON_VIEWS:
            with self.subTest(view=view):
                r = fx.stats(self.root, *view, "--json", "--change", fx.CHANGE)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                doc = json.loads(r.stdout)  # one document, nothing else
                self.assertEqual(sorted(doc), keys)

    def test_the_human_report_prints_no_digest_section(self):
        r = fx.stats(self.root, "--change", fx.CHANGE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("(digest)", r.stdout)
        self.assertFalse(any(ln.strip().startswith("red-green:")
                             for ln in r.stdout.splitlines()), r.stdout)


if __name__ == "__main__":
    unittest.main()
