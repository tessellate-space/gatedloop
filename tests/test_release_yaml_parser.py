"""`scripts/release` reports a change of the YAML parser as breaking
(openspec change `bundle-pyyaml`, design D13).

`status` compares the `yaml_parser` key of `tests/contract.json` at the latest
tag with `HEAD`'s; `cut` drafts a `### Breaking` entry with a `TODO` migration.
The regressions:
- a parser change shipping without a breaking entry (nothing in the removed
  entries or the ledger row would otherwise notice it);
- an unchanged parser, or a `HEAD` snapshot that records none, reported as
  breaking;
- a tag from before the key existed crashing the comparison, or being named
  anything but the old behaviour (PyYAML when importable, otherwise the
  fallback).

Throwaway repositories through `test_release`'s fixtures. Stdlib only.
Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import test_release as release_tests

REPO = Path(__file__).resolve().parent.parent
CONTRACT = "tests/contract.json"
OLD_DEFAULT = "PyYAML when importable, otherwise _mini_yaml"


def snapshot(yaml_parser=None) -> str:
    """The repository's own snapshot, with `yaml_parser` set to the given
    value, or absent for None."""
    doc = json.loads((REPO / CONTRACT).read_text())
    doc.pop("yaml_parser", None)
    if yaml_parser is not None:
        doc["yaml_parser"] = yaml_parser
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


class ParserCase(release_tests.RepoTestCase):
    def scenario(self, tag_parser, head_parser):
        """The tag's snapshot, the tag, then HEAD's snapshot and a shipped
        change, so a release is due."""
        self.repo.write("CHANGELOG.md", release_tests.CHANGELOG_SEED)
        self.repo.write(CONTRACT, snapshot(tag_parser))
        self.repo.commit_all("tag side")
        self.repo.tag("v0.4.0")
        self.repo.write(CONTRACT, snapshot(head_parser))
        self.repo.write("hooks/brief.sh", "#!/bin/sh\necho changed\n")
        self.repo.commit_all("head side")

    def breaking(self):
        return json.loads(self.repo.run("status", "--json").stdout)["breaking"]


class ParserChangedTest(ParserCase):
    def test_a_tag_with_no_parser_recorded_reads_as_the_old_behaviour(self):
        self.scenario(None, "PyYAML 6.0.4 (bundled)")
        self.assertIn(f"YAML parser changed from {OLD_DEFAULT} to PyYAML 6.0.4 (bundled)",
                      self.breaking())

    def test_a_version_bump_is_reported(self):
        self.scenario("PyYAML 6.0.4 (bundled)", "PyYAML 6.0.5 (bundled)")
        self.assertIn("YAML parser changed from PyYAML 6.0.4 (bundled) "
                      "to PyYAML 6.0.5 (bundled)", self.breaking())

    def test_the_text_status_lists_it_under_breaking(self):
        self.scenario(None, "PyYAML 6.0.4 (bundled)")
        out = self.repo.run("status").stdout
        self.assertIn("Breaking since v0.4.0", out)
        self.assertIn("YAML parser changed from", out)

    def test_cut_drafts_it_under_breaking_with_a_todo(self):
        self.scenario(None, "PyYAML 6.0.4 (bundled)")
        r = self.repo.run("cut", "minor", env=release_tests.clean_env(
            GATEDLOOP_RELEASE_DATE=release_tests.RELEASE_DATE))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        changelog = self.repo.read("CHANGELOG.md")
        self.assertIn("### Breaking", changelog)
        self.assertIn("YAML parser changed from", changelog)
        self.assertIn("TODO", changelog)


class ParserNotChangedTest(ParserCase):
    def test_the_same_parser_on_both_sides_lists_nothing(self):
        self.scenario("PyYAML 6.0.4 (bundled)", "PyYAML 6.0.4 (bundled)")
        self.assertEqual(self.breaking(), [])

    def test_a_head_snapshot_with_no_parser_lists_nothing(self):
        self.scenario("PyYAML 6.0.4 (bundled)", None)
        self.assertEqual(self.breaking(), [])

    def test_neither_side_recording_a_parser_lists_nothing(self):
        self.scenario(None, None)
        self.assertEqual(self.breaking(), [])


if __name__ == "__main__":
    unittest.main()
