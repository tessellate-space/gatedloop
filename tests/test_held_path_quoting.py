"""`gates tests check` reads staged held paths unquoted (git `-z`)."""

import tempfile
import unittest
from pathlib import Path

from _preflight_fixture import (CHANGE, PreflightRepo, git, git_hook, tool_denied,
                                tool_hook, write)


class HeldPathQuoting(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = PreflightRepo(Path(self._tmp.name) / "repo")
        self.root = self.repo.root
        git(self.root, "config", "core.quotePath", "true")

    def _stage_held(self, name):
        rel = f".gatedloop/authored/{CHANGE}/1.1/tests/{name}.authored"
        write(self.root, rel, "def test_x():\n    assert True\n")
        git(self.root, "add", "-f", rel)
        return rel

    def _assert_reported(self, rel):
        r = self.repo.gates("tests", "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(rel, r.stdout + r.stderr)

    def test_non_ascii_held_path_alone(self):
        rel = self._stage_held("tést_widget.py")
        self._assert_reported(rel)
        # fails if the commit hooks let a quoted held path through
        self.assertTrue(tool_denied(tool_hook(self.root)))
        self.assertNotEqual(git_hook(self.root).returncode, 0)

    def test_non_ascii_held_path_with_plan_edit(self):
        rel = self._stage_held("tést_widget.py")
        self.repo.edit(f"{self.repo.rel_dir}/tasks.md", "Add the widget", "Add the widgets")
        git(self.root, "add", f"{self.repo.rel_dir}/tasks.md")
        self._assert_reported(rel)
        self.assertTrue(tool_denied(tool_hook(self.root)))
        self.assertNotEqual(git_hook(self.root).returncode, 0)

    def test_double_quote_in_held_path(self):
        rel = self._stage_held('test_"q".py')
        self._assert_reported(rel)


if __name__ == "__main__":
    unittest.main()
