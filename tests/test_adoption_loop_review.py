"""The `review` entry of `adoption/catalog.json` (change `review-provenance`,
task 4.3), so `/gatedloop:upgrade` offers `loop.review` once.

Pins the entry's id, since, question, option answers and values, and its
detector and action, in the shape of the `ci-at` entry. Reads the shipped
catalogue; nothing runs.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / "adoption" / "catalog.json"


def _item(item_id: str):
    items = json.loads(CATALOG.read_text())["items"]
    found = [i for i in items if i.get("id") == item_id]
    return found[0] if found else None


class LoopReviewCatalogueTest(unittest.TestCase):
    def test_the_entry_exists_once(self):
        # Fails if existing adopters are never asked, and learn of the key from the changelog.
        items = json.loads(CATALOG.read_text())["items"]
        self.assertEqual(len([i for i in items if i.get("id") == "review"]), 1)

    def test_it_is_offered_from_0_14_0(self):
        # Fails if `since` is wrong: an adopter on an older version would be
        # offered a key their plugin does not know.
        self.assertEqual(_item("review")["since"], "0.14.0")

    def test_the_question_and_what_name_the_field_and_values(self):
        # Fails if the adopter is not told what the choice is about.
        item = _item("review")
        self.assertEqual(item["question"], "Refuse to merge a change whose convention reviews ran inline?")
        for word in ("via", "subagent", "inline", "recorded", "isolated"):
            self.assertIn(word, item["what"])

    def test_the_options_are_declined_recorded_and_isolated(self):
        # Fails if a choice is missing, mistyped, or the opt-in is not the recommended default.
        options = _item("review")["options"]
        self.assertEqual([(o["answer"], o.get("value")) for o in options],
                         [("declined", None), ("adopted", "recorded"), ("adopted", "isolated")])
        self.assertIn("(Recommended)", options[0]["label"])
        self.assertIn("Leave `loop.review` unset", options[0]["label"])
        self.assertIn("nested subagents", options[2]["label"])

    def test_detector_and_action_are_the_manifest_key(self):
        # Fails if the upgrade walk cannot tell whether the key is set, or
        # writes it somewhere else.
        item = _item("review")
        self.assertEqual(item["detector"], {"kind": "manifest-key", "key": "loop.review"})
        self.assertEqual(item["action"], {"kind": "manifest-key", "key": "loop.review"})
        self.assertIn("applies_when", item)
        self.assertIsNone(item["applies_when"])

    def test_the_entry_has_the_same_keys_as_the_ci_at_entry(self):
        # Fails if the entry drifts from the shape the upgrade walk reads.
        self.assertEqual(set(_item("review")), set(_item("ci-at")))

    def test_ids_stay_unique(self):
        # Fails if the new entry collides with an existing id.
        ids = [i["id"] for i in json.loads(CATALOG.read_text())["items"]]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
