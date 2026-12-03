"""`gates stats --digest` is a view of its own (change `ledger-digest`, task
1.2; design D7): combined with another view it is refused before anything is
read, and `--idle-gap` is accepted and ignored.
"""

import tempfile
import unittest

import _digest_fixture as fx

# Each conflicting view, as the arguments that request it beside `--digest`.
CLASHES = (
    ("--all", ("--all",)),
    ("--epic", ("--epic", "some-epic")),
    ("--outcomes", ("--outcomes",)),
    ("--plans", ("--plans",)),
    ("--cost", ("--cost",)),
)


class DigestRefusalsTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = fx.make_repo(self._tmp.name)
        fx.write_ledger(self.root, fx.rich_ledger())

    def test_each_other_view_is_refused_naming_the_clash(self):
        before = fx.ledger_bytes(self.root)
        files = fx.state_files(self.root)
        for flag, args in CLASHES:
            with self.subTest(flag=flag):
                scope = () if flag == "--all" else ("--change", fx.CHANGE)
                r = fx.stats(self.root, "--digest", *args, *scope)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual(r.stdout, "")
                self.assertIn("--digest", r.stderr)
                self.assertIn(flag, r.stderr)
                self.assertEqual(fx.ledger_bytes(self.root), before)
                self.assertEqual(fx.state_files(self.root), files)

    def test_idle_gap_is_accepted_and_ignored(self):
        for extra in ((), ("--json",)):
            with self.subTest(extra=extra):
                plain = fx.digest(self.root, *extra)
                gapped = fx.digest(self.root, "--idle-gap", "5", *extra)
                self.assertEqual(plain.returncode, 0, plain.stdout + plain.stderr)
                self.assertEqual(gapped.returncode, 0, gapped.stdout + gapped.stderr)
                self.assertEqual(gapped.stdout, plain.stdout)


if __name__ == "__main__":
    unittest.main()
