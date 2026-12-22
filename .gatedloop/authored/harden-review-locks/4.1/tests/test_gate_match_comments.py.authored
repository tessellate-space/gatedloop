"""match() returns what origin/main's match() returns for `#` in a command."""

import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "_gate_match_comments_under_test", REPO / "hooks" / "_gate_match.py"
)
gm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gm)
match = gm.match


def M(ref, ref_parse):
    return {
        "matched": 1,
        "ref": ref,
        "ref_parse": ref_parse,
        "switch_before": "0",
        "switch_branch": "",
        "merge_commits": "unless-ff",
    }


CASES = [
    ("git-commit", "git -C /r commit -m x # it's done", {"matched": 1}),
    ("git-commit", "git -C '#dir' commit -m x", {"matched": 1}),
    ("implement-branch", "git checkout '#x' -b foo", {"matched": 1, "branch": "foo"}),
    ("git-merge", "git merge x '#x'", M("", "failed")),
    ("git-commit", "git commit -m x # --help", {"matched": 1}),
    ("git-merge", "git merge x # -h", M("x", "ok")),
    ("openspec-archive", "openspec archive foo # --help", {"matched": 1, "change": "foo"}),
    ("implement-branch", "git checkout -b foo # -h", {"matched": 1, "branch": "foo"}),
    ("openspec-scaffold", "openspec new change foo # --help", {"matched": 1}),
    ("git-merge", "git merge x # --abort", M("x", "ok")),
    ("git-merge", "git merge # --abort", M("", "failed")),
    ("implement-branch", "git checkout -b foo#bar", {"matched": 1, "branch": "foo"}),
    ("git-commit", "git status # ; git commit -m y", {"matched": 0}),
]


class MatchMain(unittest.TestCase):
    def test_matches_main(self):
        for kind, command, expected in CASES:
            with self.subTest(kind=kind, command=command):
                # fails if match() differs from origin/main's on a command with a #
                self.assertEqual(match(kind, command), expected)


if __name__ == "__main__":
    unittest.main()
