"""The verdict on a `review-provenance` row (change `review-verdict-binding`,
task 1.1).

`gates review provenance` reads the verdict from the SubagentStop payload's
`last_assistant_message` (design D2: the last non-empty line, emphasis and one
trailing `.` stripped, then `verdict: clean|findings`, case-insensitive) and
writes it to the row's `verdict` field: `clean`, `findings` or `None`. The row
is written either way. Black-box, with real repositories.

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

from _provenance_fixture import ProvRepo  # noqa: E402


def _verdict_of(message):
    """Run the hook's command with `message`; return (verdict, rows written)."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = ProvRepo(tmp)
        repo.stage()
        r = repo.provenance(message=message)
        assert r.returncode == 0, r.stdout + r.stderr
        rows = [x for x in repo.rows() if x["gate"] == "review-provenance"]
        return (rows[-1]["verdict"] if rows else "NO ROW"), len(rows)


class TestVerdictLine(unittest.TestCase):
    CASES = [
        # (name, message, expected verdict)
        ("findings last line", "Two issues.\nverdict: findings", "findings"),
        ("clean last line", "All good.\nverdict: clean", "clean"),
        ("mixed case", "Notes.\nVERDICT: Findings", "findings"),
        ("bold with trailing dot inside", "Notes.\n**Verdict: clean.**", "clean"),
        ("bold then trailing dot", "Notes.\n**verdict: clean**.", "clean"),
        ("underscore emphasis", "Notes.\n__verdict: clean__", "clean"),
        ("mixed emphasis run stripped as one set", "Notes.\n_**verdict: clean**_", "clean"),
        ("no space after colon", "Notes.\nverdict:clean", "clean"),
        ("space before colon is no match", "Notes.\nverdict : clean", None),
        ("backticked", "Notes.\n`verdict: findings`", "findings"),
        ("last line has no verdict", "Notes.\nAll looks fine to me.", None),
        ("verdict only on an earlier line", "verdict: clean\nbut one more thing", None),
        ("trailing blank lines", "Notes.\nverdict: clean\n\n\n", "clean"),
        ("trailing whitespace-only line", "verdict: clean\n  \n", "clean"),
    ]

    def test_each_last_line_reads_as_the_design_says(self):
        # Fails if the verdict is read from anywhere but the last non-empty
        # line, or the normalisation (emphasis, one dot, case, spacing) drifts
        # from D2: a stale or misread verdict then binds the wrong review.
        for name, message, expected in self.CASES:
            with self.subTest(name):
                verdict, rows = _verdict_of(message)
                self.assertEqual(rows, 1, "the row must be written")
                self.assertEqual(verdict, expected)


class TestNoUsableMessage(unittest.TestCase):
    def test_a_missing_message_gives_none_and_still_writes_the_row(self):
        # Fails if a payload without `last_assistant_message` errors or skips
        # the row, which would hide that a subagent stopped on this tree.
        self.assertEqual(_verdict_of(None), (None, 1))

    def test_a_non_string_message_gives_none_and_still_writes_the_row(self):
        # Fails if a non-string message crashes the shim or is coerced into a verdict.
        for bad in (42, ["verdict: clean"], {"text": "verdict: clean"}):
            with self.subTest(bad=bad):
                self.assertEqual(_verdict_of(bad), (None, 1))


if __name__ == "__main__":
    unittest.main()
