"""The `review-at-commit` adoption item (change `preserve-oracle-gaps`, D6).

From 0.15.0 `loop.review: isolated` also refuses a ticking commit without the
task's isolated clean review, and a merge of a ticked task with no clean
review. A project that set the key under 0.14.0 chose a narrower `isolated`,
so it is asked once; a project that never set the key is not asked, and a
session still on 0.14.0 is not asked either.

The listing runs the real shim from a temporary plugin root carrying the
version under test (`installed`), since `since` is compared with the version
the plugin itself reports, which no cheaper layer holds.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from test_adoption_test_rewrites import _listed, installed  # noqa: E402

REPO = TESTS.parent
CATALOG = REPO / "adoption" / "catalog.json"
ITEM = "review-at-commit"

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'
ISOLATED = BASE + "loop:\n  review: isolated\n"


def _items() -> list[dict]:
    return [i for i in json.loads(CATALOG.read_text())["items"] if i.get("id") == ITEM]


class TestTheCatalogItem(unittest.TestCase):
    def test_the_item_is_declared_once_as_a_decision_for_projects_that_set_the_key(self):
        # Fails if the item is missing, duplicated, asked of a project that
        # never chose `loop.review`, or dated so a 0.14.0 project is never told.
        items = _items()
        self.assertEqual(len(items), 1, items)
        item = items[0]
        self.assertEqual(item["since"], "0.15.0")
        self.assertEqual(item["detector"], {"kind": "decision-only"})
        self.assertEqual(item["action"]["kind"], "confirm")
        self.assertEqual(item["applies_when"], {"kind": "manifest-key", "key": "loop.review"})

    def test_the_detail_says_what_isolated_now_refuses_and_what_recorded_does_not(self):
        # Fails if the adopter is not told that `isolated` now refuses a
        # ticking commit without an isolated review, that `recorded` refuses
        # neither, or that a 0.14.0 session does not check it.
        detail = _items()[0]["action"]["detail"]
        for needle in ("isolated", "ticks a task", "via: subagent", "recorded", "0.14.0"):
            self.assertIn(needle, detail)


class TestWhoIsAsked(unittest.TestCase):
    def test_a_project_declaring_isolated_at_0_15_0_is_asked(self):
        # Fails if the project whose `isolated` just widened is never told.
        with installed("0.15.0", ISOLATED) as (plugin, project):
            self.assertIn(ITEM, _listed(plugin, project))

    def test_the_same_project_at_0_14_0_is_not_asked(self):
        # Fails if a session still on 0.14.0 is asked about a check it does not run.
        with installed("0.14.0", ISOLATED) as (plugin, project):
            self.assertNotIn(ITEM, _listed(plugin, project))

    def test_a_project_without_the_key_is_not_asked(self):
        # Fails if every project is asked, though nothing changes for the default.
        with installed("0.15.0", BASE) as (plugin, project):
            self.assertNotIn(ITEM, _listed(plugin, project))


if __name__ == "__main__":
    unittest.main()
