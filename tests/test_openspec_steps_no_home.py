"""The openspec-steps resolver with `HOME` unset (openspec-2-compat D2's
amendment): `gates doctor` and `gates openspec steps` must not crash where the
environment has no `HOME`, as in a bare container or `env -u HOME`.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

SKILLS = [
    "openspec-explore",
    "openspec-propose",
    "openspec-apply-change",
    "openspec-sync-specs",
    "openspec-archive-change",
]


def load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_no_home", str(GATES_SHIM))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def write_skills(base: Path) -> None:
    for skill in SKILLS:
        d = base / skill
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(f"---\nname: {skill}\n---\nbody\n")


def fake_openspec(bindir: Path, version: str) -> None:
    bindir.mkdir(parents=True, exist_ok=True)
    p = bindir / "openspec"
    p.write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo {version}; exit 0; fi\nexit 0\n')
    p.chmod(p.stat().st_mode | stat.S_IXUSR)


class ResolverWithoutHome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gates = load_shim()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_personal_skills_dir_is_none_without_home_or_config_dir(self):
        self.assertIsNone(self.gates._personal_skills_dir({}))

    def test_personal_skills_dir_is_none_for_an_empty_home(self):
        self.assertIsNone(self.gates._personal_skills_dir({"HOME": ""}))

    def test_personal_skills_dir_follows_claude_config_dir_alone(self):
        self.assertEqual(self.gates._personal_skills_dir({"CLAUDE_CONFIG_DIR": "/c"}), Path("/c/skills"))

    def test_project_skills_resolve_with_an_empty_env(self):
        root = self.tmp / "repo"
        write_skills(root / ".claude" / "skills")
        doc = self.gates._openspec_steps(root, "2.4.1", env={})
        self.assertEqual([s["state"] for s in doc["steps"].values()], ["ok"] * 5)
        self.assertEqual({s["via"] for s in doc["steps"].values()}, {"project-skill"})

    def test_an_empty_repository_is_all_missing_without_raising(self):
        root = self.tmp / "repo"
        root.mkdir()
        doc = self.gates._openspec_steps(root, "2.4.1", env={})
        self.assertEqual([s["state"] for s in doc["steps"].values()], ["missing"] * 5)

    def test_an_empty_home_string_is_all_missing_without_raising(self):
        root = self.tmp / "repo"
        root.mkdir()
        doc = self.gates._openspec_steps(root, "2.4.1", env={"HOME": ""})
        self.assertEqual([s["state"] for s in doc["steps"].values()], ["missing"] * 5)

    def test_claude_config_dir_alone_resolves_personal_skills(self):
        root = self.tmp / "repo"
        root.mkdir()
        cfg = self.tmp / "cfg"
        write_skills(cfg / "skills")
        doc = self.gates._openspec_steps(root, "2.4.1", env={"CLAUDE_CONFIG_DIR": str(cfg)})
        self.assertEqual([s["state"] for s in doc["steps"].values()], ["ok"] * 5)
        self.assertEqual({s["via"] for s in doc["steps"].values()}, {"personal-skill"})


class ShimWithoutHome(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "repo"
        self.root.mkdir()
        self.bin = self.tmp / "bin"
        fake_openspec(self.bin, "2.4.1")
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.com"],
                     ["config", "user.name", "T"]):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def run_shim(self, *args, **extra):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("GIT_") and k not in ("HOME", "CLAUDE_CONFIG_DIR")}
        env.update(PATH=f"{self.bin}{os.pathsep}{env.get('PATH', '')}", CLAUDECODE="1")
        env.update(extra)
        return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=self.root,
                              capture_output=True, text=True, env=env, timeout=60)

    def assert_no_crash(self, proc):
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("KeyError", proc.stderr)

    def test_steps_exits_0_with_project_skills_and_no_home(self):
        write_skills(self.root / ".claude" / "skills")
        proc = self.run_shim("openspec", "steps")
        self.assert_no_crash(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_steps_json_parses_with_no_home(self):
        write_skills(self.root / ".claude" / "skills")
        proc = self.run_shim("openspec", "steps", "--json")
        self.assert_no_crash(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual([s["state"] for s in doc["steps"].values()], ["ok"] * 5)

    def test_steps_reports_missing_not_a_crash_with_no_home_and_no_skills(self):
        proc = self.run_shim("openspec", "steps")
        self.assert_no_crash(proc)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

    def test_doctor_exits_0_with_an_openspec_skills_line_and_no_home(self):
        write_skills(self.root / ".claude" / "skills")
        proc = self.run_shim("doctor")
        self.assert_no_crash(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("openspec-skills", proc.stdout + proc.stderr)

    def test_steps_exits_0_with_only_claude_config_dir_skills(self):
        cfg = self.tmp / "cfg"
        write_skills(cfg / "skills")
        proc = self.run_shim("openspec", "steps", CLAUDE_CONFIG_DIR=str(cfg))
        self.assert_no_crash(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
