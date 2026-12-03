"""`/gatedloop:upgrade` offers `loop.author-reads` (change
`author-read-provenance`, task 4.1, design D9): the shipped catalogue holds
an `author-reads` item since 0.14.0, detected and applied as the manifest
key, and `gates adoption status` lists it as undecided for a project that
has not set the key.

The plugin's own `plugin.json` says 0.13.0 until the release bump, so the
status case loads the shim and patches `_installed_plugin_version`.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import env, manifest, shim  # noqa: E402

KEY = {"kind": "manifest-key", "key": "loop.author-reads"}


def _item(items: list[dict]) -> dict:
    found = [i for i in items if i.get("id") == "author-reads"]
    if len(found) != 1:
        raise AssertionError(f"expected one `author-reads` item, found {len(found)}")
    return found[0]


class CatalogTest(unittest.TestCase):
    def test_the_item_is_offered_since_0_14_0_as_the_manifest_key(self):
        item = _item(shim()._shipped_adoption_catalog())
        self.assertEqual(item["since"], "0.14.0")
        self.assertEqual([(o["answer"], o.get("value")) for o in item["options"]],
                         [("declined", None), ("adopted", "record"), ("adopted", "skip")])
        self.assertEqual(item["detector"], KEY)
        self.assertEqual(item["action"], KEY)
        self.assertIsNone(item["applies_when"])


class StatusTest(unittest.TestCase):
    def test_an_unset_key_is_undecided_at_0_14_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True,
                           capture_output=True, env=env())
            (root / ".gates.yaml").write_text(manifest(None))
            gates = shim()
            out = io.StringIO()
            with mock.patch.object(gates, "_installed_plugin_version", return_value="0.14.0"), \
                    contextlib.redirect_stdout(out):
                code = gates.cmd_adoption_status(root, argparse.Namespace(json=True))
        self.assertEqual(code, 0)
        undecided = json.loads(out.getvalue())["undecided"]
        self.assertIn("author-reads", [i["id"] for i in undecided])


if __name__ == "__main__":
    unittest.main()
