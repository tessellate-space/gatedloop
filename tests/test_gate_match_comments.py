"""A shell comment word hides nothing from, and smuggles nothing into, match()."""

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


class CommentWordsDropped(unittest.TestCase):
    def test_trailing_comment_does_not_hide_or_alter_a_match(self):
        # fails if a help flag inside a trailing comment unmatches the command
        self.assertEqual(match("git-commit", "git commit -m x # --help")["matched"], 1)

        # fails if `-h` in a comment unmatches the merge or the comment is read as a ref
        r = match("git-merge", "git merge x # -h")
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["ref"], "x")
        self.assertEqual(r["ref_parse"], "ok")

        # fails if a commented --help unmatches the archive
        r = match("openspec-archive", "openspec archive foo # --help")
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["change"], "foo")

        # fails if a commented -h unmatches the branch creation
        r = match("implement-branch", "git checkout -b foo # -h")
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["branch"], "foo")

        # fails if a commented --help unmatches the scaffold
        self.assertEqual(
            match("openspec-scaffold", "openspec new change foo # --help")["matched"], 1
        )

        # fails if a commented --abort blanks the ref of the merge
        r = match("git-merge", "git merge x # --abort")
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["ref"], "x")
        self.assertEqual(r["ref_parse"], "ok")

        # fails if the comment word is taken as the merge ref
        r = match("git-merge", "git merge # --abort")
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["ref"], "")
        self.assertEqual(r["ref_parse"], "failed")

    def test_hash_inside_a_word_and_commented_command_are_kept(self):
        # fails if a mid-word # is treated as a comment start
        self.assertEqual(match("implement-branch", "git checkout -b foo#bar")["branch"], "foo#bar")
        # fails if a command after a comment-only segment stops matching
        self.assertEqual(match("git-commit", "git status # ; git commit -m y")["matched"], 1)


if __name__ == "__main__":
    unittest.main()
