"""`loop.review` in the manifest (change `review-provenance`, task 4.1).

`recorded` (default) or `isolated`. `gates validate` accepts both and
rejects anything else, naming both allowed values; the JSON schema carries
the same enum. Black-box: `gates validate` runs as a subprocess.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
SCHEMA = REPO / "schema" / "gates.schema.json"

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


def _validate(loop_block: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["CLAUDECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / ".gates.yaml").write_text(BASE + loop_block)
        return subprocess.run([sys.executable, str(GATES_SHIM), "validate"], cwd=tmp,
                              capture_output=True, text=True, env=env)


class LoopReviewManifestTest(unittest.TestCase):
    def test_both_values_validate(self):
        # Fails if either documented value is rejected.
        for value in ("recorded", "isolated"):
            with self.subTest(value=value):
                r = _validate(f"loop:\n  review: {value}\n")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_unknown_value_is_rejected_naming_both(self):
        # Fails if `strict` passes, or the refusal does not say what is allowed.
        r = _validate("loop:\n  review: strict\n")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        out = r.stdout + r.stderr
        self.assertIn("loop.review", out)
        self.assertIn("recorded", out)
        self.assertIn("isolated", out)

    def test_the_key_may_be_absent(self):
        # Fails if the new key became required: adopters declare nothing.
        r = _validate("loop:\n  attempts: 2\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_schema_declares_the_enum_and_default(self):
        # Fails if the schema (the manifest's authoritative shape) lags the shim.
        review = json.loads(SCHEMA.read_text())["properties"]["loop"]["properties"]["review"]
        self.assertEqual(review["enum"], ["recorded", "isolated"])
        self.assertEqual(review["default"], "recorded")


if __name__ == "__main__":
    unittest.main()
