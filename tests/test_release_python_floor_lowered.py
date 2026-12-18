"""`python_floor_breaking` reports a lowered Python floor as a note, never as
breaking (python-floor-313 D5).

The regressions:
- a lowered floor silently dropped, so a release that widened support says
  nothing about it;
- a lowered floor listed under breaking, so a harmless widening reads as a
  migration;
- versions compared as text, so 3.10 -> 3.9 reads as raised;
- an unchanged floor producing a note.

Each test builds a real git repository with the page at a tag and at HEAD.

Stdlib only. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_loader = importlib.machinery.SourceFileLoader("release_floor_lowered", str(REPO / "scripts" / "release"))
release = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(release)


def _git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args],
                   cwd=root, check=True, capture_output=True, text=True)


def _page(version):
    return f"# Stability\n\n- **Python:** {version} or later\n"


def _floor_result(at_tag, at_head):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _git(root, "init", "-q", "-b", "main")
        (root / "docs").mkdir()
        page = root / "docs" / "stability.md"
        page.write_text(_page(at_tag))
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "tag state")
        _git(root, "tag", "v0.1.0")
        page.write_text(_page(at_head))
        _git(root, "commit", "-q", "--allow-empty", "-am", "head state")
        return release.python_floor_breaking(root, "v0.1.0")


class LoweredFloorTest(unittest.TestCase):
    def test_a_lowered_floor_is_a_note_and_not_breaking(self):
        breaking, note = _floor_result("3.15", "3.13")
        self.assertEqual(breaking, [])
        self.assertEqual(note, "Python floor lowered from 3.15 to 3.13 (not breaking: support widens)")

    def test_the_comparison_is_numeric(self):
        breaking, note = _floor_result("3.10", "3.9")
        self.assertEqual(breaking, [])
        self.assertEqual(note, "Python floor lowered from 3.10 to 3.9 (not breaking: support widens)")

    def test_an_unchanged_floor_gives_no_note(self):
        breaking, note = _floor_result("3.13", "3.13")
        self.assertEqual(breaking, [])
        self.assertIsNone(note)


if __name__ == "__main__":
    unittest.main()
