"""The reviewer hook refuses shell expansion it cannot see through."""

import unittest

from _reviewer_hook import REPO, call

DENIED = [
    "git diff --ou${x}tput=/tmp/p",
    "git diff --ou$x",
    'git diff "--ext${x}-diff"',
    "git diff $'--output=/tmp/p'",
    "git log -1 $HOME",
    "${CLAUDE_PLUGIN_ROOT}/bin/gates rules ${x}",
    "git diff --{output=/tmp/p,stat}",
    "git diff {--output=/tmp/p,HEAD}",
    "git diff --ext-{diff,x}",
    "git log {1..3}",
]

ALLOWED = [
    "${CLAUDE_PLUGIN_ROOT}/bin/gates rules",
    "${CLAUDE_PLUGIN_ROOT}/bin/gates tests show add-thing",
    "git log @{u}..HEAD",
    "git show HEAD@{1}",
    "git diff -- 'docs/*.md'",
]


class ReviewerShellExpansion(unittest.TestCase):
    def test_denied(self):
        for command in DENIED:
            with self.subTest(command=command):
                # fails if bash could expand the word into a flag the hook never saw
                self.assertEqual(call(command, REPO).returncode, 2)

    def test_allowed(self):
        for command in ALLOWED:
            with self.subTest(command=command):
                # fails if the shim spelling, @{u} / HEAD@{1} or a quoted glob is refused
                self.assertEqual(call(command, REPO).returncode, 0)

    def test_other_agents_unaffected(self):
        # fails if the expansion check leaks to agents other than the reviewer
        r = call("git diff --ou${x}tput=/tmp/p", REPO, agent_type="tdd-implementer")
        self.assertNotEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
