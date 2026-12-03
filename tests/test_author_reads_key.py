"""`loop.author-reads` in the manifest (change `author-read-provenance`,
task 1.1): `gates validate` accepts `record` and `skip` and rejects anything
else naming both, and `_author_reads_mode` is `record` only when declared.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


def _env() -> dict:
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e["CLAUDECODE"] = "1"
    return e


def _validate(manifest: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", "-b", "main", tmp], check=True,
                       capture_output=True, env=_env())
        (Path(tmp) / ".gates.yaml").write_text(manifest)
        return subprocess.run([sys.executable, str(GATES_SHIM), "validate"], cwd=tmp,
                              capture_output=True, text=True, env=_env())


def _shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_author_reads_key", str(GATES_SHIM))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class ValidateTest(unittest.TestCase):
    def test_record_and_skip_validate(self):
        for value in ("record", "skip"):
            with self.subTest(value=value):
                r = _validate(BASE + f"loop:\n  author-reads: {value}\n")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_any_other_value_is_refused_naming_both_values_and_the_key(self):
        r = _validate(BASE + "loop:\n  author-reads: strict\n")
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        for word in ("loop.author-reads", "record", "skip"):
            self.assertIn(word, out)


class ModeTest(unittest.TestCase):
    def test_record_only_when_declared(self):
        mode = _shim()._author_reads_mode
        self.assertEqual(mode({"loop": {"author-reads": "record"}}), "record")
        self.assertEqual(mode({"loop": {"author-reads": "skip"}}), "skip")
        self.assertEqual(mode({"loop": {"review": "isolated"}}), "skip")
        self.assertEqual(mode({}), "skip")


if __name__ == "__main__":
    unittest.main()
