"""The `sh` launcher at the top of `bin/gates` (python-floor D2, D3).

`bin/gates` is run directly, never through `sys.executable`, with fake
interpreters on a `PATH` built from one temporary directory. A fake is a
`#!/bin/sh` script: asked `-c ...` (the one-call `python3` check) it prints
its version and exits with its code; otherwise it records its argv and
`GATEDLOOP_PYTHON_SOURCE` to a file. The regressions:
- the launcher picking the wrong interpreter, or the wrong order;
- a `GATEDLOOP_PYTHON` that is a bare name being looked up on `PATH`, or a
  wrong explicit choice being silently replaced;
- no match running anything, or exiting with a code other than 78;
- the message losing a line the install offer depends on;
- the launcher's text drifting from the Python backstop's;
- the polyglot file breaking direct runs, module loading or compilation.

Stdlib only. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _python_floor_fixture import (  # noqa: E402
    NO_OLD_INTERPRETER, floor_interpreter_dir, old_interpreter)

REPO = TESTS.parent
GATES = REPO / "bin" / "gates"
_loader = importlib.machinery.SourceFileLoader("gates_shim_launcher", str(GATES))
gates = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(gates)

FIRST_LINE = "gatedloop: gates needs Python 3.13 or later and found none."
INSTALL_LINE = "  install one:   uv python install 3.13"
NEW = "3.16.0"
OLD = "3.9.6"


class LauncherCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        self.cwd = Path(tmp.name) / "cwd"
        self.cwd.mkdir()

    def fake(self, name, version="", code=0, directory=None):
        """A fake interpreter; returns its path. `version` and `code` answer
        the `-c` check; any other call is recorded to `<path>.record`."""
        path = (directory or self.bin) / name
        record = f"{path}.record"
        path.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-c" ]; then\n'
            f'  [ -n "{version}" ] && echo "{version}"\n'
            f"  exit {code}\n"
            "fi\n"
            f'{{ echo "argv0=$0"; for a in "$@"; do echo "arg=$a"; done; '
            f'echo "source=$GATEDLOOP_PYTHON_SOURCE"; }} > "{record}"\n'
            "exit 0\n"
        )
        path.chmod(0o755)
        return path

    def fake_uv(self, interpreter):
        path = self.bin / "uv"
        path.write_text(
            "#!/bin/sh\n"
            f'[ "$*" = "python find --system >=3.13" ] && {{ echo "{interpreter}"; exit 0; }}\n'
            "exit 1\n"
        )
        path.chmod(0o755)

    def run_gates(self, *args, env_extra=None, path=None):
        env = {"PATH": str(path or self.bin), "HOME": str(self.cwd)}
        env.update(env_extra or {})
        return subprocess.run([str(GATES), *args], cwd=self.cwd, env=env,
                              capture_output=True, text=True)

    def record(self, interpreter):
        rec = Path(f"{interpreter}.record")
        if not rec.exists():
            return None
        out = {"args": []}
        for line in rec.read_text().splitlines():
            key, _, value = line.partition("=")
            if key == "arg":
                out["args"].append(value)
            else:
                out[key] = value
        return out

    def assertRan(self, interpreter, source, args):
        got = self.record(interpreter)
        self.assertIsNotNone(got, f"{interpreter.name} was not run as the shim")
        self.assertEqual(got["args"], [str(GATES), *args])
        self.assertEqual(got["source"], source)


class PickingTest(LauncherCase):
    def test_the_floors_versioned_name_wins_over_an_old_python3(self):
        py = self.fake("python3.13")
        self.fake("python3", version=OLD, code=1)
        r = self.run_gates("validate", "--x")
        self.assertRan(py, "python3.13", ["validate", "--x"])
        self.assertEqual(r.returncode, 0)

    def test_the_floors_own_name_is_tried_before_a_newer_minor(self):
        floor = self.fake("python3.13")
        newer = self.fake("python3.15")
        r = self.run_gates("validate", "--x")
        self.assertRan(floor, "python3.13", ["validate", "--x"])
        self.assertIsNone(self.record(newer))
        self.assertEqual(r.returncode, 0)

    def test_a_newer_versioned_name_is_found(self):
        py = self.fake("python3.17")
        self.run_gates("validate", "--x")
        self.assertRan(py, "python3.17", ["validate", "--x"])

    def test_a_new_enough_python3_runs_with_source_python3(self):
        py = self.fake("python3", version=NEW, code=0)
        self.run_gates("validate", "--x")
        self.assertRan(py, "python3", ["validate", "--x"])

    def test_uv_is_the_last_resort(self):
        found = self.fake("found-python", directory=self.cwd)
        self.fake("python3", version=OLD, code=1)
        self.fake_uv(found)
        self.run_gates("validate", "--x")
        self.assertRan(found, "uv", ["validate", "--x"])

    def test_gatedloop_python_wins_over_a_versioned_name(self):
        chosen = self.fake("chosen", directory=self.cwd)
        other = self.fake("python3.13")
        self.run_gates("validate", "--x", env_extra={"GATEDLOOP_PYTHON": str(chosen)})
        self.assertRan(chosen, "env", ["validate", "--x"])
        self.assertIsNone(self.record(other))

    def test_an_empty_gatedloop_python_counts_as_unset(self):
        py = self.fake("python3.13")
        self.run_gates("validate", "--x", env_extra={"GATEDLOOP_PYTHON": ""})
        self.assertRan(py, "python3.13", ["validate", "--x"])

    def test_dash_dash_python_prints_the_choice_and_runs_nothing(self):
        py = self.fake("python3.13")
        r = self.run_gates("--python")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), f"{py} python3.13")
        self.assertIsNone(self.record(py))


class NoMatchTest(LauncherCase):
    def test_a_python3_that_reports_nothing_exits_78(self):
        py = self.fake("python3", version="", code=0)
        r = self.run_gates("validate")
        self.assertEqual(r.returncode, 78)
        self.assertIn("python3 (no version reported)", r.stderr)
        self.assertIsNone(self.record(py))

    def test_an_old_python3_exits_78_with_the_whole_message(self):
        py = self.fake("python3", version=OLD, code=1)
        r = self.run_gates("validate")
        self.assertEqual(r.returncode, 78)
        lines = r.stderr.splitlines()
        self.assertEqual(lines[0], FIRST_LINE)
        self.assertIn(OLD, r.stderr)
        self.assertIn("uv (not on PATH)", r.stderr)
        self.assertIn(INSTALL_LINE, lines)
        self.assertIn("GATEDLOOP_PYTHON", r.stderr)
        self.assertIsNone(self.record(py))

    def test_a_non_executable_gatedloop_python_is_reported_not_replaced(self):
        py = self.fake("python3.13")
        r = self.run_gates("validate", env_extra={"GATEDLOOP_PYTHON": "/nonexistent/python"})
        self.assertEqual(r.returncode, 78)
        self.assertIn("  looked for: GATEDLOOP_PYTHON (/nonexistent/python: not executable)",
                      r.stderr.splitlines())
        self.assertIsNone(self.record(py))

    def test_a_bare_name_is_a_path_never_looked_up_on_path(self):
        py = self.fake("python3.13")
        r = self.run_gates("validate", env_extra={"GATEDLOOP_PYTHON": "python3.13"})
        self.assertEqual(r.returncode, 78)
        self.assertIn("  looked for: GATEDLOOP_PYTHON (python3.13: not executable)",
                      r.stderr.splitlines())
        self.assertIsNone(self.record(py))

    def test_the_launchers_code_and_install_line_equal_the_backstops(self):
        r = self.run_gates("validate")
        self.assertEqual(r.returncode, gates.PYTHON_FLOOR_EXIT_CODE)
        backstop = gates._python_floor_message([]).splitlines()
        self.assertIn(INSTALL_LINE, backstop)
        for fixed in (backstop[0], INSTALL_LINE):
            self.assertIn(fixed, r.stderr.splitlines())
        for line in backstop:
            if line.lstrip().startswith(("without uv:", "or point gatedloop at one:")):
                self.assertIn(line, r.stderr.splitlines())


@unittest.skipIf(sys.version_info < tuple(gates.PYTHON_FLOOR), "needs an interpreter at the floor")
class RealInterpreterTest(LauncherCase):
    def test_the_real_shim_runs_through_a_symlinked_floor_python(self):
        floor_dir = floor_interpreter_dir(self.cwd, gates.PYTHON_FLOOR)
        r = self.run_gates("--help", path=floor_dir)
        self.assertEqual(r.returncode, 0, r.stderr)


class DirectUseTest(unittest.TestCase):
    def test_running_through_an_interpreter_still_works(self):
        r = subprocess.run([sys.executable, str(GATES), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_loading_as_a_module_does_not_exit_and_finds_the_floor(self):
        loader = importlib.machinery.SourceFileLoader("gates_shim_fresh_load", str(GATES))
        fresh = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        try:
            loader.exec_module(fresh)
        except SystemExit as exc:
            self.fail(f"loading bin/gates as a module exited: {exc.code!r}")
        self.assertEqual(tuple(fresh.PYTHON_FLOOR), (3, 13))

    def test_the_file_compiles_without_warnings(self):
        source = GATES.read_text()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            compile(source, str(GATES), "exec")

    def test_an_interpreter_below_the_floor_gets_the_backstop_message(self):
        found = old_interpreter(gates.PYTHON_FLOOR)
        if found is None:
            self.skipTest(NO_OLD_INTERPRETER)
        old = found.path
        probe = subprocess.run([old, "-c", "import sys;compile(open(sys.argv[1]).read(), 'g', 'exec')",
                                str(GATES)], capture_output=True, text=True)
        if probe.returncode != 0:
            self.skipTest(f"{old} cannot compile bin/gates (newer syntax)")
        r = subprocess.run([old, str(GATES), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 78)
        self.assertIn(found.executable, r.stderr)
        self.assertEqual(r.stderr.splitlines()[0], FIRST_LINE)


if __name__ == "__main__":
    unittest.main()
