"""`loop.stale-markers` in the manifest (change `stale-marker-guard`, design D3).

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _usage_fixture import GATES_SHIM, env  # noqa: E402

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


def validate(manifest):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / ".gates.yaml").write_text(manifest)
        return subprocess.run([sys.executable, str(GATES_SHIM), "validate"], cwd=tmp,
                              capture_output=True, text=True, env=env(), timeout=60)


class TestStaleMarkersManifest(unittest.TestCase):
    def test_allow_is_accepted(self):
        # fails if the loop key set rejects `stale-markers` as unknown
        r = validate(BASE + "loop:\n  stale-markers: allow\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_refuse_is_accepted(self):
        # fails if `refuse` is not a legal value
        r = validate(BASE + "loop:\n  stale-markers: refuse\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_absent_key_is_accepted(self):
        # fails if the key became required
        r = validate(BASE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_unknown_value_is_refused_naming_both_values(self):
        # fails if a value other than allow/refuse passes, or the error omits them
        r = validate(BASE + "loop:\n  stale-markers: warn\n")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        out = r.stdout + r.stderr
        self.assertIn("loop.stale-markers", out)
        self.assertIn("allow", out)
        self.assertIn("refuse", out)


if __name__ == "__main__":
    unittest.main()
