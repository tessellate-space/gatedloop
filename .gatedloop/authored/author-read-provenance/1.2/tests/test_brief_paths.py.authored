"""`_brief_paths(m, root, change)` (change `author-read-provenance`, task 1.2,
design D5): the paths the test author's brief lists, extracted so the brief
and the read classifier share them.

The brief's three path sections are unchanged by the extraction and do not
depend on `--preflight`; `_brief_paths` returns the task-named paths, the
declared rewrites and the shared helpers, and nothing the brief does not
list. Its return shape is the implementer's: the paths are collected from
whatever containers it returns.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import dataclasses
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import (  # noqa: E402
    CHANGE, HELPER, NAMED, OTHER_TEST, REWRITE, UNNAMED, ReadsRepo, shim,
)

SECTIONS = ("Surface rules per task", "Declared rewrites", "Shared fixtures and helpers")


def section(text: str, title: str) -> str:
    """The body of `## <title>` up to the next `## ` heading."""
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip() == title
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def strings(value) -> list[str]:
    """Every string or path held anywhere in `value` (dict keys included)."""
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in strings(k) + strings(v)]
    if isinstance(value, (list, tuple, set, frozenset)):
        return [s for v in value for s in strings(v)]
    if dataclasses.is_dataclass(value):
        return strings(dataclasses.asdict(value))
    if hasattr(value, "_asdict"):
        return strings(value._asdict())
    if hasattr(value, "__dict__"):
        return strings(vars(value))
    return []


class BriefPathsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.repo = ReadsRepo(cls._tmp.name, mode=None)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def brief(self, *extra) -> str:
        r = self.repo.gates("tests", "brief", CHANGE, *extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def relative(self, raw: list[str]) -> set[str]:
        root = self.repo.root.resolve()
        out = set()
        for s in raw:
            p = Path(s)
            if p.is_absolute():
                try:
                    s = p.resolve().relative_to(root).as_posix()
                except ValueError:
                    pass
            out.add(s)
        return out

    def test_the_path_sections_list_the_named_paths_with_and_without_preflight(self):
        plain, pre = self.brief(), self.brief("--preflight")
        for title in SECTIONS:
            with self.subTest(section=title):
                self.assertEqual(section(plain, title), section(pre, title))
        self.assertIn(NAMED, section(plain, "Surface rules per task"))
        self.assertIn(REWRITE, section(plain, "Declared rewrites"))
        self.assertIn(HELPER, section(plain, "Shared fixtures and helpers"))

    def test_brief_paths_returns_the_named_path_the_rewrite_and_the_helper(self):
        m = shim()._parse_yaml_text((self.repo.root / ".gates.yaml").read_text())
        paths = self.relative(strings(shim()._brief_paths(m, self.repo.root, CHANGE)))
        for rel in (NAMED, REWRITE, HELPER):
            with self.subTest(path=rel):
                self.assertIn(rel, paths)
        for rel in (UNNAMED, OTHER_TEST):
            with self.subTest(absent=rel):
                self.assertNotIn(rel, paths)


if __name__ == "__main__":
    unittest.main()
