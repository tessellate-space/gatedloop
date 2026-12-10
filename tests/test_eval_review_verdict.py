"""The verdict-line graders of the review evals (change `review-verdict-binding`,
task 2.3; design D7).

Reads each case's grader through `test_eval_cases.grader_of`, compiles its
pattern with no flags and checks it against sample replies.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from test_eval_cases import grader_of  # noqa: E402

CASES = {
    "review-clean-diff": ("ends-with-verdict-clean", "clean", "findings"),
    "review-cites-stack-agnostic-prompts": ("ends-with-verdict-findings", "findings", "clean"),
}


class TestVerdictGraders(unittest.TestCase):
    def each(self):
        for case, (name, own, other) in CASES.items():
            with self.subTest(case=case):
                g = grader_of(case, name)
                yield g, re.compile(g["pattern"]), own, other

    def test_the_grader_is_a_contains_regex_with_no_flags(self):
        # Fails if the grader is missing, not `contains`, or carries flags the two regex engines read differently.
        for g, _, _, _ in self.each():
            self.assertEqual(g["type"], "regex")
            self.assertEqual(g["match"], "contains")
            self.assertNotIn("flags", g["line"])

    def test_it_matches_a_reply_ending_in_its_line(self):
        # Fails if the grader does not accept the line it exists to require.
        for _, rx, own, _ in self.each():
            self.assertTrue(rx.search(f"Reviewed the diff.\n\nverdict: {own}"))

    def test_it_matches_in_mixed_case(self):
        # Fails if the grader is case-sensitive.
        for _, rx, own, _ in self.each():
            self.assertTrue(rx.search(f"Reviewed.\nVerdict: {own.capitalize()}"))

    def test_it_rejects_the_other_verdict(self):
        # Fails if either case accepts the wrong verdict.
        for _, rx, _, other in self.each():
            self.assertFalse(rx.search(f"Reviewed.\n\nverdict: {other}"))

    def test_it_rejects_the_line_only_earlier(self):
        # Fails if the verdict need not be the last line.
        for _, rx, own, _ in self.each():
            self.assertFalse(rx.search(f"verdict: {own}\nOne more remark."))

    def test_it_rejects_a_reply_with_no_line(self):
        # Fails if a reply with no verdict line passes.
        for _, rx, _, _ in self.each():
            self.assertFalse(rx.search("Reviewed the diff and found it fine."))


if __name__ == "__main__":
    unittest.main()
