"""`scripts/release` reports a raised Python floor as breaking (python-floor D9).

`status` compares the `- **Python:** X.Y or later` line of
`docs/stability.md` at the latest tag with `HEAD`'s; `cut` drafts a
`### Breaking` entry with a `TODO` migration. The regressions:
- a raised floor shipping without a breaking entry;
- a lowered or unchanged floor reported as breaking;
- `3.9` against `3.10` compared as strings, hiding a raise;
- a tag or `HEAD` that states no floor crashing `status`, or comparing
  silently instead of saying so;
- a not-due `status` printing the entry or the note in text.

Throwaway repositories through `test_release`'s fixtures. Stdlib only. Run with:
    python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import unittest

import test_release as release_tests

PAGE = "docs/stability.md"
TAG_NOTE = "Python floor comparison skipped: the tag's docs/stability.md states no floor"
HEAD_NOTE = "Python floor comparison skipped: HEAD's docs/stability.md states no floor"


def page(floor):
    line = f"- **Python:** {floor} or later\n" if floor else ""
    return f"# Stability\n\n## Supported environment\n\n{line}- **Git:** any\n"


class FloorCase(release_tests.RepoTestCase):
    def scenario(self, tag_floor, head_floor, tag_page=True, due=True, head_page=True):
        """Tag side's page, tag, HEAD's page, and (when due) a shipped change."""
        self.repo.write("CHANGELOG.md", release_tests.CHANGELOG_SEED)
        if tag_page:
            self.repo.write(PAGE, page(tag_floor))
        self.repo.commit_all("tag side")
        self.repo.tag("v0.4.0")
        if head_page:
            self.repo.write(PAGE, page(head_floor))
        if due:
            self.repo.write("hooks/brief.sh", "#!/bin/sh\necho changed\n")
        self.repo.commit_all("head side")

    def status_json(self):
        r = self.repo.run("status", "--json")
        return json.loads(r.stdout)

    def status_text(self):
        return self.repo.run("status")


class RaisedFloorTest(FloorCase):
    def test_a_raise_is_breaking_in_json_and_text(self):
        self.scenario("3.9", "3.15")
        doc = self.status_json()
        self.assertIn("Python floor raised from 3.9 to 3.15", doc["breaking"])
        text = self.status_text().stdout
        self.assertIn("Breaking since v0.4.0 (1):", text)
        self.assertIn("Python floor raised from 3.9 to 3.15", text)

    def test_cut_drafts_it_under_breaking_with_a_todo(self):
        self.scenario("3.9", "3.15")
        r = self.repo.run("cut", "minor", env=release_tests.clean_env(
            GATEDLOOP_RELEASE_DATE=release_tests.RELEASE_DATE))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        changelog = self.repo.read("CHANGELOG.md")
        self.assertIn("### Breaking", changelog)
        self.assertIn("Python floor raised from 3.9 to 3.15", changelog)
        self.assertIn("TODO", changelog)

    def test_the_comparison_is_numeric_not_textual(self):
        self.scenario("3.9", "3.10")
        self.assertIn("Python floor raised from 3.9 to 3.10", self.status_json()["breaking"])

    def test_an_unchanged_floor_adds_no_entry(self):
        self.scenario("3.15", "3.15")
        self.assertEqual(self.status_json()["breaking"], [])

    def test_a_lowered_floor_adds_no_entry(self):
        self.scenario("3.15", "3.9")
        self.assertEqual(self.status_json()["breaking"], [])


class SkippedComparisonTest(FloorCase):
    def test_a_tag_without_a_page_says_so(self):
        self.scenario(None, "3.15", tag_page=False)
        doc = self.status_json()
        self.assertEqual(doc["breaking"], [])
        self.assertEqual(doc["python_floor_note"], TAG_NOTE)
        self.assertIn(f"({TAG_NOTE})", self.status_text().stdout)

    def test_a_tag_whose_page_has_no_python_line_says_so(self):
        self.scenario(None, "3.15")
        doc = self.status_json()
        self.assertEqual(doc["breaking"], [])
        self.assertEqual(doc["python_floor_note"], TAG_NOTE)
        self.assertIn(f"({TAG_NOTE})", self.status_text().stdout)

    def test_a_head_page_without_a_python_line_says_so(self):
        self.scenario("3.9", None)
        doc = self.status_json()
        self.assertEqual(doc["breaking"], [])
        self.assertEqual(doc["python_floor_note"], HEAD_NOTE)

    def test_neither_side_stating_a_floor_gives_the_tags_note(self):
        self.scenario(None, None)
        self.assertEqual(self.status_json()["python_floor_note"], TAG_NOTE)


class NotDueTest(FloorCase):
    def test_a_page_only_change_lists_the_raise_in_json_but_not_in_text(self):
        self.scenario("3.9", "3.15", due=False)
        doc = self.status_json()
        self.assertIn("Python floor raised from 3.9 to 3.15", doc["breaking"])
        r = self.status_text()
        self.assertIn("Release is current", r.stdout)
        self.assertNotIn("Python floor", r.stdout)


if __name__ == "__main__":
    unittest.main()
