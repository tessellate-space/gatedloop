"""The `unstable` class and the deprecation mark in the contract snapshot
(change `surface-trim`, D1 to D3).

Each classification is checked twice: from the generator in
`tests/test_contract.py` (`subcommand_entries` over the shim's real parser),
and from the checked-in `tests/contract.json`, which is what
`scripts/release` diffs between releases. Then `scripts/release`'s
`contract_entries` is run on that snapshot, because an `unstable` entry must
never reach a breaking note as if it were still covered.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import functools
import importlib.machinery
import importlib.util
import json
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

import test_contract  # noqa: E402

RELEASE_SCRIPT = REPO / "scripts" / "release"

UNSTABLE = ("marker check-remote", "usage show", "approval policy", "gate-marker clear")
PUBLIC = ("marker publish", "usage record", "approval sha", "approval check",
          "epics", "stats", "migrate-name")
INTERNAL = ("gate-marker check", "audit")
DEPRECATED = {"migrate-name": "1.0.0", "approval migrate": "1.0.0"}


@functools.lru_cache(maxsize=None)
def _release():
    loader = importlib.machinery.SourceFileLoader("release_script_unstable", str(RELEASE_SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def _parser():
    return test_contract._shim()._build_parser()


def _from_generator() -> dict:
    return test_contract.subcommand_entries(_parser())


def _from_snapshot() -> dict:
    return json.loads(test_contract.CONTRACT_PATH.read_text())["subcommands"]


SOURCES = (("generator", _from_generator), ("snapshot", _from_snapshot))


class UnstableClassTest(unittest.TestCase):
    def test_the_classes_of_the_trimmed_surface(self):
        for source, load in SOURCES:
            subs = load()
            for path in UNSTABLE:
                with self.subTest(source=source, path=path):
                    self.assertIn(path, subs)
                    self.assertEqual(subs[path]["visibility"], "unstable")
                    self.assertEqual(subs[path].get("reason"), test_contract.CONTRACT_UNSTABLE[path])
            for path in PUBLIC:
                with self.subTest(source=source, path=path):
                    self.assertEqual(subs[path]["visibility"], "public")
                    self.assertNotIn("reason", subs[path])
            for path in INTERNAL:
                with self.subTest(source=source, path=path):
                    self.assertEqual(subs[path]["visibility"], "internal")
            with self.subTest(source=source, path="audit reason"):
                reason = subs["audit"].get("reason", "")
                for hook in ("hooks/continue-loop.sh", "hooks/gate-merge.sh"):
                    self.assertIn(hook, reason)

    def test_only_the_deprecated_subcommands_carry_their_release(self):
        for source, load in SOURCES:
            subs = load()
            with self.subTest(source=source):
                marked = {p: e["deprecated"] for p, e in subs.items() if "deprecated" in e}
                self.assertEqual(marked, DEPRECATED)
                for path in DEPRECATED:
                    self.assertEqual(subs[path]["visibility"], "public", path)

    def test_a_path_listed_in_both_maps_fails_the_generation(self):
        both = {**test_contract.CONTRACT_INTERNAL, "usage show": "called by a hook"}
        with self.assertRaises(ValueError) as caught:
            test_contract.subcommand_entries(_parser(), internal=both)
        self.assertIn("usage show", str(caught.exception))


class ReleaseNotesTest(unittest.TestCase):
    def test_no_unstable_subcommand_is_a_contract_entry(self):
        snapshot = json.loads(test_contract.CONTRACT_PATH.read_text())
        self.assertIn("marker check-remote", snapshot["subcommands"])
        entries = repr(_release().contract_entries(snapshot))
        self.assertIn("marker publish", entries, "contract_entries returned no public subcommand")
        for path in UNSTABLE:
            with self.subTest(path=path):
                self.assertNotIn(path, entries)


if __name__ == "__main__":
    unittest.main()
