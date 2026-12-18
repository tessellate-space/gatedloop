"""The archive-move matcher's wider spellings (openspec-2-compat D4's
amendment): a command-substitution destination, a bare `archive` or
`archive/` destination after a `cd`, `-t` / `--target-directory`, and the
`cd` prefix that resolves a relative source.

Pure-function tests against `match(kind, command)`, `_cd_prefix` and the
shim's `_find_kind_command_index`.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOKS = REPO / "hooks"


def _load_match():
    spec = importlib.util.spec_from_file_location("gate_match_archive_spellings", HOOKS / "_gate_match.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_spellings", str(REPO / "bin" / "gates"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


gm = _load_match()
shim = _load_shim()


def archive(command: str) -> dict:
    return gm.match("openspec-archive", command)


class Spellings(unittest.TestCase):
    def assert_matches(self, command: str, change: str = "foo"):
        got = archive(command)
        self.assertEqual(got.get("matched"), 1, command)
        self.assertEqual(got.get("change"), change, command)

    def assert_not_matched(self, command: str):
        self.assertEqual(archive(command).get("matched"), 0, command)

    def test_dollar_paren_destination(self):
        self.assert_matches("mv openspec/changes/foo openspec/changes/archive/$(date +%Y-%m-%d)-foo")

    def test_backtick_destination(self):
        self.assert_matches("mv openspec/changes/foo openspec/changes/archive/`date +%F`-foo")

    def test_git_mv_with_a_dollar_paren_destination(self):
        self.assert_matches("git mv openspec/changes/foo openspec/changes/archive/$(date +%Y-%m-%d)-foo")

    def test_destination_is_the_archive_directory_with_a_slash(self):
        self.assert_matches("mv openspec/changes/foo openspec/changes/archive/")

    def test_destination_is_the_archive_directory_bare(self):
        self.assert_matches("mv openspec/changes/foo openspec/changes/archive")

    def test_relative_source_after_cd_into_changes(self):
        self.assert_matches("cd openspec/changes && mv foo archive/2026-12-16-foo")

    def test_two_cds_compose(self):
        self.assert_matches("cd openspec && cd changes && mv foo archive/")

    def test_absolute_cd_into_changes(self):
        self.assert_matches("cd /r/openspec/changes && mv foo archive/2026-12-16-foo")

    def test_short_target_directory_flag(self):
        self.assert_matches("mv -t openspec/changes/archive openspec/changes/foo")

    def test_long_target_directory_flag_with_equals(self):
        self.assert_matches("mv --target-directory=openspec/changes/archive/ openspec/changes/foo")

    def test_an_unarchive_does_not_match(self):
        self.assert_not_matched("mv openspec/changes/archive/2026-12-16-foo openspec/changes/foo")

    def test_an_in_archive_rename_does_not_match(self):
        self.assert_not_matched(
            "mv openspec/changes/archive/2026-12-16-foo openspec/changes/archive/2026-12-17-foo")

    def test_an_in_archive_rename_after_cd_does_not_match(self):
        self.assert_not_matched("cd openspec/changes/archive && mv 2026-12-16-foo 2026-12-17-foo")

    def test_a_rename_within_changes_after_cd_does_not_match(self):
        self.assert_not_matched("cd openspec/changes && mv foo bar")

    def test_a_destination_outside_changes_archive_does_not_match(self):
        self.assert_not_matched("mv openspec/changes/foo openspec/archive/2026-12-16-foo")

    def test_a_cd_to_home_is_not_resolved(self):
        self.assert_not_matched("cd ~ && mv foo archive/x")


class CdPrefix(unittest.TestCase):
    def test_relative_cds_join(self):
        self.assertEqual(gm._cd_prefix([["cd", "a"], ["cd", "b"], ["mv"]]), "a/b")

    def test_an_absolute_cd_replaces_the_prefix(self):
        self.assertEqual(gm._cd_prefix([["cd", "a"], ["cd", "/x"]]), "/x")

    def test_a_bare_cd_resets_the_prefix(self):
        self.assertEqual(gm._cd_prefix([["cd", "a"], ["cd"]]), "")

    def test_no_cd_is_the_empty_prefix(self):
        self.assertEqual(gm._cd_prefix([["echo", "hi"], ["mv", "a", "b"]]), "")

    def test_home_and_variable_targets_reset_the_prefix(self):
        self.assertEqual(gm._cd_prefix([["cd", "a"], ["cd", "~"]]), "")
        self.assertEqual(gm._cd_prefix([["cd", "a"], ["cd", "$HOME"]]), "")


class AnchorIndex(unittest.TestCase):
    def test_the_move_after_a_cd_is_the_anchor(self):
        commands = gm._split_simple_commands("cd openspec/changes && mv foo archive/2026-12-16-foo")
        self.assertEqual(shim._find_kind_command_index(gm, commands, "openspec-archive"), 1)


if __name__ == "__main__":
    unittest.main()
