"""The `openspec-archive` kind also matches an archive done by moving the
change directory (openspec-2-compat D4): upstream's archive skill runs
`mv "<changeRoot>" "<changesDir>/archive/<target-name>"` and never calls
`openspec archive`.

Pure-function tests against `match(kind, command)`.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / "hooks"


def _load():
    spec = importlib.util.spec_from_file_location("gate_match_archive_move", HOOKS / "_gate_match.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gate_match = _load()

SRC = "openspec/changes/add-x"
DST = "openspec/changes/archive/2026-12-16-add-x"


def archive(command: str) -> dict:
    return gate_match.match("openspec-archive", command)


class ArchiveMoveMatches(unittest.TestCase):
    def assert_matches(self, command: str, change: str = "add-x"):
        got = archive(command)
        self.assertEqual(got.get("matched"), 1, command)
        self.assertEqual(got.get("change"), change, command)

    def assert_not_matched(self, command: str):
        self.assertEqual(archive(command).get("matched"), 0, command)

    def test_a_plain_mv_matches_with_the_change_name(self):
        self.assert_matches(f"mv {SRC} {DST}")

    def test_trailing_slashes_on_either_side(self):
        self.assert_matches(f"mv {SRC}/ {DST}/")
        self.assert_matches(f"mv {SRC}/ {DST}")
        self.assert_matches(f"mv {SRC} {DST}/")

    def test_mv_flags_are_dropped(self):
        self.assert_matches(f"mv -f {SRC} {DST}")
        self.assert_matches(f"mv -v {SRC} {DST}")
        self.assert_matches(f"mv -n -v {SRC} {DST}")

    def test_absolute_source_and_destination(self):
        self.assert_matches("mv /repo/openspec/changes/add-x /repo/openspec/changes/archive/2026-12-16-add-x")

    def test_quoted_paths_match(self):
        self.assert_matches(f'mv "{SRC}" "{DST}"')

    def test_git_mv_and_git_with_global_flags(self):
        self.assert_matches(f"git mv {SRC} {DST}")
        self.assert_matches(f"git -C /r mv {SRC} {DST}")

    def test_after_a_cd(self):
        self.assert_matches(f"cd /r && mv {SRC} {DST}")

    def test_with_a_leading_env_assignment(self):
        self.assert_matches(f"FOO=1 mv {SRC} {DST}")

    def test_the_first_matching_simple_command_wins(self):
        self.assert_matches(f"echo hi && mv {SRC} {DST} && mv openspec/changes/other {DST}-2")

    def test_three_positionals_into_the_archive_match(self):
        self.assert_matches(f"mv {SRC} openspec/changes/other {DST}")

    def test_the_existing_openspec_archive_still_matches(self):
        self.assert_matches("openspec archive add-x")
        self.assertEqual(archive("openspec archive add-x --yes").get("change"), "add-x")


class NotAnArchiveMove(unittest.TestCase):
    def assert_not_matched(self, command: str):
        self.assertEqual(archive(command).get("matched"), 0, command)

    def test_a_file_inside_a_change(self):
        self.assert_not_matched("mv openspec/changes/add-x/a.md openspec/changes/add-x/b.md")

    def test_a_file_moved_into_the_archive_from_inside_a_change(self):
        self.assert_not_matched(f"mv openspec/changes/add-x/a.md {DST}")

    def test_a_change_moved_elsewhere(self):
        self.assert_not_matched("mv openspec/changes/add-x /tmp/add-x")

    def test_a_change_renamed_within_changes(self):
        self.assert_not_matched("mv openspec/changes/add-x openspec/changes/add-y")

    def test_the_archive_directory_itself(self):
        self.assert_not_matched("mv openspec/changes/archive openspec/changes/archive-old")
        self.assert_not_matched("mv openspec/changes/archive/ /tmp/archive")

    def test_one_positional(self):
        self.assert_not_matched(f"mv {SRC}")

    def test_cp_of_the_same_paths(self):
        self.assert_not_matched(f"cp -r {SRC} {DST}")

    def test_quoted_prose(self):
        self.assert_not_matched('echo "mv openspec/changes/a openspec/changes/archive/b"')

    def test_a_destination_not_under_changes_archive(self):
        self.assert_not_matched(f"mv {SRC} other/archive/2026-12-16-add-x")
        self.assert_not_matched(f"mv {SRC} openspec/archive/2026-12-16-add-x")

    def test_an_unrelated_git_subcommand(self):
        self.assert_not_matched(f"git rm -r {SRC}")


class MatchArchiveMoveHelper(unittest.TestCase):
    def test_returns_the_change_and_the_source_for_a_move(self):
        self.assertEqual(gate_match._match_archive_move(["mv", "-f", f"{SRC}/", DST]), ("add-x", SRC))

    def test_returns_none_for_a_non_move(self):
        self.assertIsNone(gate_match._match_archive_move(["mv", "a", "b"]))
        self.assertIsNone(gate_match._match_archive_move(["ls", SRC, DST]))

    def test_the_module_docstring_names_the_archive_move(self):
        self.assertIn("archive move", gate_match.__doc__)


if __name__ == "__main__":
    unittest.main()
