"""A `#` in a reviewer command hides nothing from the hook."""

import unittest

from _reviewer_hook import REPO, call


class ReviewerCommentChar(unittest.TestCase):
    def test_hash_hides_nothing(self):
        prefix = "cd " + str(REPO) + " && "
        denied = [
            "git status -- x#y; touch pwned",
            "git log -1 x# --output=/tmp/p",
            "git diff x#${y}",
            "git status # ; touch pwned",
            prefix + "git status -- x#y; touch pwned",
        ]
        for command in denied:
            with self.subTest(command=command):
                # fails if the lexer treats # as a comment and the hook stops
                # reading what bash would still run
                self.assertEqual(call(command, REPO).returncode, 2)

    def test_leading_comment_word(self):
        for command in ["# x; touch pwned", "#; touch pwned", "# git diff"]:
            with self.subTest(command=command):
                # fails if a leading comment word is let through as a command
                self.assertEqual(call(command, REPO).returncode, 2)

    def test_allowed(self):
        for command in ["git log --grep=#412 -1", "git diff -- 'docs/a#b.md'"]:
            with self.subTest(command=command):
                # fails if a literal # inside a word is refused
                self.assertEqual(call(command, REPO).returncode, 0)


if __name__ == "__main__":
    unittest.main()
