"""End-to-end: `gates schema dispatch` (schema-declared-flow task 3.3,
issue #32; openspec change `bundle-pyyaml`).

Each case runs the real shim in a subprocess, against a temporary project
holding project-local schemas. It guards the regressions #32 reported on the
dispatch path: a fork of the bugfix pack under another name falling through to
the per-task loop, and an unreadable schema being routed anyway instead of
refused in one line.

Stdlib only. Run with:  python3 -m unittest discover -s tests
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

FORK = """\
name: acme-bugfix
version: 1
description: Our fork of the bugfix pack, with our own report template.
artifacts:
  - id: report
    generates: report.md
    template: report.md
    instruction: >
      Capture the bug as something that runs.
    requires: []
  - id: tasks
    generates: tasks.md
    requires:
      - report
apply:
  requires:
    - tasks
  tracks: tasks.md
  instruction: |
    Run the reproduction red first.
gatedloop:
  flow: regression-first
"""

EPIC = """\
name: epic
version: 1
description: An epic groups changes and is never implemented itself.
artifacts:
  - id: epic
    generates: epic.md
    requires: []
apply:
  requires: [epic]
  instruction: |
    An epic is never implemented.
"""


class TestDispatchEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.project = Path(cls._tmp.name)
        for name, text in (("acme-bugfix", FORK), ("epic", EPIC)):
            d = cls.project / "openspec" / "schemas" / name
            d.mkdir(parents=True)
            (d / "schema.yaml").write_text(text)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _dispatch(self, *argv):
        return subprocess.run(
            [sys.executable, str(GATES_SHIM), "schema", "dispatch", *argv, "--json"],
            cwd=self.project, capture_output=True, text=True, timeout=60,
        )

    def test_fork_under_another_name_routes_regression_first(self):
        r = self._dispatch("--path", "openspec/schemas/acme-bugfix")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["route"], "regression-first")

    def test_apply_without_tracks_refuses_with_exit_zero(self):
        r = self._dispatch("--path", "openspec/schemas/epic")
        self.assertEqual(r.returncode, 0, r.stderr)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["route"], "refuse")
        self.assertTrue(obj["has_apply"])
        self.assertFalse(obj["implementable"])

    def test_invalid_yaml_fails_loud_in_one_line(self):
        d = self.project / "openspec" / "schemas" / "odd"
        d.mkdir(parents=True, exist_ok=True)
        (d / "schema.yaml").write_text("name: odd\napply: [unclosed\n")
        r = self._dispatch("--path", "openspec/schemas/odd")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")
        self.assertNotIn("Traceback", r.stderr)
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertTrue(lines[0].startswith("gatedloop: cannot decide a route"), lines[0])

    def test_fork_resolved_by_name_through_openspec(self):
        if shutil.which("openspec") is None:
            self.skipTest("OpenSpec CLI not on PATH; name resolution needs `openspec schema which`")
        r = self._dispatch("acme-bugfix")
        self.assertEqual(r.returncode, 0, r.stderr)
        obj = json.loads(r.stdout)
        self.assertEqual((obj["schema"], obj["route"]), ("acme-bugfix", "regression-first"))


if __name__ == "__main__":
    unittest.main()
