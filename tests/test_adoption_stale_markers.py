"""The shipped `stale-markers` adoption item (change `stale-marker-guard`, D3).

Tested by behaviour: one golden of the item's wording, and whether the
shipped shim lists the item for a project. Stdlib only, per `zero-dep-shim`.
Run with:  python3 -m unittest discover -s tests
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _usage_fixture import REPO  # noqa: E402
from test_adoption_test_rewrites import installed, _listed  # noqa: E402

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n  unit: "true"\n'
DECLARED = BASE + "loop:\n  stale-markers: refuse\n"
ID = "stale-markers"

QUESTION = ("Refuse a commit after the final gates that changes more than ledger rows? "
            "Under `refuse` it is denied until `gates ledger ack-stale` records why; "
            "under `allow` it is reported and allowed.")
LABELS = [
    "Leave `loop.stale-markers` unset: `allow` applies, such a commit is reported and allowed (Recommended)",
    "Set `stale-markers: allow` explicitly: report such a commit and allow it, never refuse",
    "Set `stale-markers: refuse`: deny such a commit until `gates ledger ack-stale` records why it must land",
]


class TestTheWording(unittest.TestCase):
    def test_question_and_option_labels_are_the_approved_text(self):
        # fails if the shipped item is missing or its question or option labels
        # (or their order) drift from the approved wording
        items = json.loads((REPO / "adoption" / "catalog.json").read_text())["items"]
        found = [i for i in items if i["id"] == ID]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["question"], QUESTION)
        self.assertEqual([o["label"] for o in found[0]["options"]], LABELS)


class TestListing(unittest.TestCase):
    def test_listed_for_a_project_without_the_key_at_0_15_0(self):
        # fails if a project that never decided is not asked at the release that ships it
        with installed("0.15.0", BASE) as (plugin, project):
            self.assertIn(ID, _listed(plugin, project))

    def test_not_listed_for_a_project_declaring_the_key(self):
        # fails if a project that already declared the key is asked again
        with installed("0.15.0", DECLARED) as (plugin, project):
            self.assertNotIn(ID, _listed(plugin, project))

    def test_not_listed_before_0_15_0(self):
        # fails if an older plugin version offers an item it does not ship
        with installed("0.14.0", BASE) as (plugin, project):
            self.assertNotIn(ID, _listed(plugin, project))


if __name__ == "__main__":
    unittest.main()
