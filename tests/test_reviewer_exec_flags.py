"""`hooks/gate-reviewer-bash.sh`: flags that make an allowed git read run a
program (change `reviewer-allowlist-hardening`, tasks 2.1 and 2.2).

`--ext-diff` and `--textconv` make `git diff`, `git show` and `git log -p` run
a configured program, so they are denied on every allowed git command, as
`--output` is, including the abbreviations git accepts: a prefix of
`--ext-diff` of five characters or more (`--ext`), and of `--textconv` of
seven or more (`--textc`), with or without `=value`. `--text` (a harmless,
different option), `--no-ext-diff` and `--no-textconv` stay allowed.

A denial's reason names the denied flags and the three accepted shim
spellings beside the six allowed commands.

Reuses `ReviewerBashTest` from `test_gate_reviewer_bash`, the tests directory
being on the path as `discover -s tests` puts it.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import unittest

from test_gate_reviewer_bash import ReviewerBashTest


class TestExecutingFlagsDenied(ReviewerBashTest):
    def test_ext_diff_and_its_accepted_abbreviations_are_denied(self):
        # Fails if `--ext-diff` (run the configured external diff program), or a
        # prefix git accepts for it, passes as a read.
        for cmd in ("git diff --ext-diff", "git diff --ext", "git show --ext=x",
                    "git diff --staged --ext-diff"):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_textconv_and_its_accepted_abbreviations_are_denied(self):
        # Fails if `--textconv` (run the configured textconv driver), or a prefix
        # git accepts for it, passes as a read.
        for cmd in ("git show --textconv", "git log -p --textconv", "git log -p --textc",
                    "git log -p --textconv=x"):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_the_flags_are_checked_on_every_allowed_git_command(self):
        # Fails if the deny is applied to `git diff` alone, though `show` and
        # `log -p` take the same flags, or if `--output` stops being denied on
        # `show` once the helper replaces the old check.
        for cmd in ("git show --ext-diff HEAD", "git log -p --ext-diff", "git show --textc HEAD",
                    "git show --output=x HEAD"):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_a_mixed_compound_command_carrying_ext_diff_is_denied(self):
        # Fails if one allowed part carries an executing flag through in another.
        self.assertDenied("git status && git diff --ext-diff")


class TestNearbyFlagsAllowed(ReviewerBashTest):
    def test_the_flags_that_switch_execution_off_are_allowed(self):
        # Fails if the prefix match over-reaches into the `--no-` forms that are
        # the safe spelling.
        self.assertAllowed("git diff --no-ext-diff --no-textconv")

    def test_text_and_shorter_prefixes_shared_with_it_are_allowed(self):
        # Fails if the `--textconv` minimum length is set below seven, denying
        # the harmless `--text` or the ambiguous `--te` that git itself rejects.
        self.assertAllowed("git diff --text")
        self.assertAllowed("git diff --te")

    def test_a_different_option_beginning_ext_is_allowed(self):
        # Fails if the helper matches any option starting `--ext` instead of
        # prefixes of `--ext-diff`, denying `--extended-regexp`.
        self.assertAllowed("git log --grep=x --extended-regexp")


class TestDenialReason(ReviewerBashTest):
    def test_the_reason_names_the_denied_flags_and_the_shim_spellings(self):
        # Fails if the message still says only "any flags except --output", or
        # names the plugin-root spelling unescaped so the shell expands it to a
        # path (the hook runs with CLAUDE_PLUGIN_ROOT set). `assertDenied` itself
        # checks the six allowed commands are named.
        r = self.assertDenied("git commit -m x")
        for needle in ("--output", "--ext-diff", "--textconv", "./bin/gates",
                       "${CLAUDE_PLUGIN_ROOT}/bin/gates"):
            with self.subTest(needle=needle):
                self.assertIn(needle, r.stderr)


if __name__ == "__main__":
    unittest.main()
