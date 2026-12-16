"""`gates openspec steps` and its resolver (openspec-2-compat D2): each of the
five authoring steps resolved by what Claude Code can load, on every layout
OpenSpec 1.14.3 through 2.4.1 writes. Every layout is built by hand in a
temporary repository and a temporary home, so the tests are the same whatever
OpenSpec is installed, or none.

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

STEPS = [
    ("explore", "openspec-explore", "explore"),
    ("propose", "openspec-propose", "propose"),
    ("apply", "openspec-apply-change", "apply"),
    ("sync", "openspec-sync-specs", "sync"),
    ("archive", "openspec-archive-change", "archive"),
]
COMMAND_FILES = ["apply", "archive", "explore", "propose", "sync", "update"]
INIT_PROJECT = "openspec init --tools claude --scope project"
INIT_PLAIN = "openspec init --tools claude"


def load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_steps", str(GATES_SHIM))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def write_skill(base: Path, skill: str) -> Path:
    d = base / skill
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(f"---\nname: {skill}\n---\nbody\n")
    return d


def link_skills(src_base: Path, dst_base: Path, skills=None) -> None:
    dst_base.mkdir(parents=True, exist_ok=True)
    for _step, skill, _cmd in STEPS:
        if skills is not None and skill not in skills:
            continue
        (dst_base / skill).symlink_to(src_base / skill, target_is_directory=True)


def write_commands(root: Path, which=COMMAND_FILES) -> None:
    d = root / ".claude" / "commands" / "opsx"
    d.mkdir(parents=True, exist_ok=True)
    for name in which:
        (d / f"{name}.md").write_text(f"# {name}\n")


class Layout:
    """A temporary repository root and a temporary home."""

    def __init__(self, tmp: str):
        self.root = Path(tmp) / "repo"
        self.home = Path(tmp) / "home"
        self.root.mkdir()
        self.home.mkdir()

    @property
    def env(self) -> dict:
        return {"HOME": str(self.home)}

    def project_skills_1x(self):
        base = self.root / ".claude" / "skills"
        for _s, skill, _c in STEPS:
            write_skill(base, skill)

    def project_scope_2x(self):
        agents = self.root / ".agents" / "skills"
        for _s, skill, _c in STEPS:
            write_skill(agents, skill)
        link_skills(agents, self.root / ".claude" / "skills")

    def global_2x(self):
        agents = self.home / ".agents" / "skills"
        for _s, skill, _c in STEPS:
            write_skill(agents, skill)
        link_skills(agents, self.home / ".claude" / "skills")


class ResolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shim = load_shim()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.lay = Layout(self._tmp.name)

    def resolve(self, installed="2.4.1", env=None):
        return self.shim._openspec_steps(self.lay.root, installed,
                                         self.lay.env if env is None else env)

    def assert_all(self, doc, via, invoke_for):
        self.assertEqual(list(doc["steps"]), [s for s, _k, _c in STEPS])
        for step, skill, cmd in STEPS:
            got = doc["steps"][step]
            self.assertEqual(got["state"], "ok", step)
            self.assertEqual(got["via"], via, step)
            self.assertEqual(got["skill"], skill, step)
            self.assertEqual(got["invoke"], invoke_for(skill, cmd), step)

    def test_the_step_table_is_the_five_triples_in_order(self):
        self.assertEqual(list(self.shim._OPENSPEC_STEPS), STEPS)

    def test_personal_skills_dir_follows_claude_config_dir_then_home(self):
        self.assertEqual(self.shim._personal_skills_dir({"HOME": "/h"}), Path("/h/.claude/skills"))
        self.assertEqual(self.shim._personal_skills_dir({"HOME": "/h", "CLAUDE_CONFIG_DIR": "/c"}),
                         Path("/c/skills"))
        self.assertEqual(self.shim._personal_skills_dir({"HOME": "/h", "CLAUDE_CONFIG_DIR": ""}),
                         Path("/h/.claude/skills"))

    def test_a_1x_project_resolves_by_project_skill_and_reports_legacy_commands(self):
        self.lay.project_skills_1x()
        write_commands(self.lay.root)
        doc = self.resolve("1.16.0")
        self.assert_all(doc, "project-skill", lambda skill, cmd: f"/{skill}")
        self.assertTrue(doc["legacy_commands"])
        self.assertEqual(doc["cli"], "1.16.0")
        path = doc["steps"]["propose"]["path"]
        self.assertTrue(path.endswith(".claude/skills/openspec-propose/SKILL.md"), path)

    def test_a_1x_project_with_commands_only_resolves_by_command(self):
        write_commands(self.lay.root)
        doc = self.resolve("1.16.0")
        self.assert_all(doc, "command", lambda skill, cmd: f"/opsx:{cmd}")
        self.assertTrue(doc["legacy_commands"])
        self.assertTrue(doc["steps"]["archive"]["path"].endswith(".claude/commands/opsx/archive.md"))

    def test_a_2x_project_scope_install_resolves_by_project_skill(self):
        self.lay.project_scope_2x()
        doc = self.resolve("2.4.1")
        self.assert_all(doc, "project-skill", lambda skill, cmd: f"/{skill}")
        self.assertFalse(doc["legacy_commands"])

    def test_a_2x_global_install_resolves_by_personal_skill(self):
        self.lay.global_2x()
        doc = self.resolve("2.4.1")
        self.assert_all(doc, "personal-skill", lambda skill, cmd: f"/{skill}")
        self.assertTrue(doc["steps"]["explore"]["path"].endswith(".claude/skills/openspec-explore/SKILL.md"))
        self.assertIn(str(self.lay.home), doc["steps"]["explore"]["path"])

    def test_claude_config_dir_is_read_and_home_claude_skills_ignored(self):
        cfg = Path(self._tmp.name) / "profile"
        for _s, skill, _c in STEPS:
            write_skill(cfg / "skills", skill)
        env = {"HOME": str(self.lay.home), "CLAUDE_CONFIG_DIR": str(cfg)}
        doc = self.resolve("2.4.1", env)
        self.assert_all(doc, "personal-skill", lambda skill, cmd: f"/{skill}")
        self.assertIn(str(cfg), doc["steps"]["propose"]["path"])

        # skills only in <home>/.claude/skills are not seen when CLAUDE_CONFIG_DIR is set
        other = Layout(tempfile.mkdtemp(dir=self._tmp.name))
        other.global_2x()
        empty_cfg = Path(self._tmp.name) / "empty-profile"
        empty_cfg.mkdir()
        doc = self.shim._openspec_steps(other.root, "2.4.1",
                                        {"HOME": str(other.home), "CLAUDE_CONFIG_DIR": str(empty_cfg)})
        for step, _s, _c in STEPS:
            self.assertNotEqual(doc["steps"][step]["state"], "ok", step)

    def test_agents_skills_alone_in_the_project_is_unlinked_with_its_path(self):
        agents = self.lay.root / ".agents" / "skills"
        for _s, skill, _c in STEPS:
            write_skill(agents, skill)
        doc = self.resolve("2.4.1")
        for step, skill, _c in STEPS:
            got = doc["steps"][step]
            self.assertEqual(got["state"], "unlinked", step)
            self.assertIsNone(got["via"])
            self.assertIsNone(got["invoke"])
            self.assertTrue(got["path"].endswith(f".agents/skills/{skill}/SKILL.md"), got["path"])
            self.assertIn(str(self.lay.root), got["path"])

    def test_agents_skills_alone_in_home_is_unlinked_with_its_path(self):
        agents = self.lay.home / ".agents" / "skills"
        for _s, skill, _c in STEPS:
            write_skill(agents, skill)
        doc = self.resolve("2.4.1")
        got = doc["steps"]["sync"]
        self.assertEqual(got["state"], "unlinked")
        self.assertEqual(Path(got["path"]).parts[-4:], (".agents", "skills", "openspec-sync-specs", "SKILL.md"))
        self.assertIn(str(self.lay.home), got["path"])

    def test_the_project_agents_skills_path_is_named_before_the_home_one(self):
        for base in (self.lay.root / ".agents" / "skills", self.lay.home / ".agents" / "skills"):
            write_skill(base, "openspec-explore")
        got = self.resolve("2.4.1")["steps"]["explore"]
        self.assertIn(str(self.lay.root), got["path"])

    def test_nothing_resolves_as_missing_with_no_path(self):
        doc = self.resolve("2.4.1")
        for step, _s, _c in STEPS:
            got = doc["steps"][step]
            self.assertEqual(got["state"], "missing", step)
            self.assertIsNone(got["via"])
            self.assertIsNone(got["invoke"])
            self.assertIsNone(got["path"])
        self.assertFalse(doc["legacy_commands"])

    def test_a_skill_and_a_command_for_one_step_resolves_to_the_skill(self):
        write_skill(self.lay.root / ".claude" / "skills", "openspec-propose")
        write_commands(self.lay.root)
        got = self.resolve("1.16.0")["steps"]["propose"]
        self.assertEqual((got["via"], got["invoke"]), ("project-skill", "/openspec-propose"))
        # the step with only a command still falls back to it
        self.assertEqual(self.resolve("1.16.0")["steps"]["explore"]["via"], "command")

    def test_a_project_skill_wins_over_a_personal_skill(self):
        write_skill(self.lay.root / ".claude" / "skills", "openspec-propose")
        write_skill(self.lay.home / ".claude" / "skills", "openspec-propose")
        self.assertEqual(self.resolve()["steps"]["propose"]["via"], "project-skill")

    def test_a_personal_skill_wins_over_a_command(self):
        write_skill(self.lay.home / ".claude" / "skills", "openspec-propose")
        write_commands(self.lay.root)
        self.assertEqual(self.resolve("1.16.0")["steps"]["propose"]["via"], "personal-skill")

    def test_a_linked_skill_wins_over_an_unlinked_one_and_a_command_over_unlinked(self):
        write_commands(self.lay.root)
        write_skill(self.lay.root / ".agents" / "skills", "openspec-propose")
        self.assertEqual(self.resolve("2.0.0")["steps"]["propose"]["via"], "command")

    def test_a_dangling_link_is_not_a_skill(self):
        base = self.lay.root / ".claude" / "skills"
        base.mkdir(parents=True)
        (base / "openspec-propose").symlink_to(self.lay.root / "nowhere", target_is_directory=True)
        self.assertEqual(self.resolve()["steps"]["propose"]["state"], "missing")

    def test_the_init_line_by_installed_version(self):
        for installed, want in ((None, INIT_PLAIN), ("garbage", INIT_PLAIN), ("1.16.0", INIT_PLAIN),
                                ("2.0.0", INIT_PLAIN), ("2.1.0", INIT_PROJECT), ("2.4.1", INIT_PROJECT)):
            with self.subTest(installed=installed):
                doc = self.resolve(installed)
                self.assertEqual(doc["init"], want)
                self.assertEqual(doc["cli"], installed)

    def test_the_document_has_exactly_the_documented_keys(self):
        doc = self.resolve()
        self.assertEqual(sorted(doc), ["cli", "init", "legacy_commands", "steps"])
        for got in doc["steps"].values():
            self.assertEqual(sorted(got), ["invoke", "path", "skill", "state", "via"])
        json.dumps(doc)


class ContractSnapshotTests(unittest.TestCase):
    def test_the_snapshot_lists_openspec_subcommands_as_internal(self):
        snap = json.loads((REPO / "tests" / "contract.json").read_text())
        for path in ("openspec", "openspec steps"):
            self.assertIn(path, snap["subcommands"])
            self.assertEqual(snap["subcommands"][path]["visibility"], "internal", path)
        self.assertEqual(snap["subcommands"]["openspec steps"]["options"], ["--json"])


def fake_openspec(bindir: Path, version: str) -> None:
    bindir.mkdir(parents=True, exist_ok=True)
    p = bindir / "openspec"
    p.write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo {version}; exit 0; fi\nexit 0\n')
    p.chmod(p.stat().st_mode | stat.S_IXUSR)


class ShimSubprocessTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.lay = Layout(self._tmp.name)
        self.bin = Path(self._tmp.name) / "bin"
        fake_openspec(self.bin, "2.4.1")
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.com"],
                     ["config", "user.name", "T"]):
            subprocess.run(["git", *args], cwd=self.lay.root, check=True, capture_output=True)

    def commit_all(self):
        subprocess.run(["git", "add", "-A"], cwd=self.lay.root, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "layout"],
                       cwd=self.lay.root, check=True, capture_output=True)

    def porcelain(self) -> str:
        return subprocess.run(["git", "status", "--porcelain"], cwd=self.lay.root,
                              capture_output=True, text=True, check=True).stdout

    def gates(self, *args):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("GIT_") and k != "CLAUDE_CONFIG_DIR"}
        env.update(HOME=str(self.lay.home), PATH=f"{self.bin}{os.pathsep}{env.get('PATH', '')}",
                   CLAUDECODE="1")
        return subprocess.run([sys.executable, str(GATES_SHIM), "openspec", "steps", *args],
                              cwd=self.lay.root, capture_output=True, text=True, env=env, timeout=60)

    def test_exit_0_with_all_five_present_and_plain_lines(self):
        self.lay.project_scope_2x()
        self.commit_all()
        r = self.gates()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 6, r.stdout)
        for line, (step, skill, _c) in zip(lines, STEPS):
            self.assertTrue(line.startswith(f"{step}: ok — /{skill} ("), line)
            self.assertTrue(line.endswith("SKILL.md)"), line)
        self.assertEqual(lines[5], f"init: {INIT_PROJECT}")

    def test_exit_1_with_one_missing_names_the_step_and_the_init_line(self):
        self.lay.project_scope_2x()
        import shutil
        (self.lay.root / ".claude" / "skills" / "openspec-sync-specs").unlink()
        shutil.rmtree(self.lay.root / ".agents" / "skills" / "openspec-sync-specs")
        self.commit_all()
        r = self.gates()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"sync: missing — run `{INIT_PROJECT}`", r.stdout.splitlines())
        self.assertIn("propose: ok", r.stdout)

    def test_an_unlinked_step_prints_its_path_and_the_init_line(self):
        self.lay.project_scope_2x()
        (self.lay.root / ".claude" / "skills" / "openspec-apply-change").unlink()
        self.commit_all()
        r = self.gates()
        self.assertEqual(r.returncode, 1)
        line = next(l for l in r.stdout.splitlines() if l.startswith("apply:"))
        self.assertIn("unlinked — installed at ", line)
        self.assertIn(".agents/skills/openspec-apply-change/SKILL.md", line)
        self.assertIn(f"but not linked for Claude Code; run `{INIT_PROJECT}`", line)

    def test_json_parses_and_carries_the_resolver_object(self):
        self.lay.project_scope_2x()
        self.commit_all()
        r = self.gates("--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["cli"], "2.4.1")
        self.assertEqual(doc["init"], INIT_PROJECT)
        self.assertEqual(doc["steps"]["propose"]["invoke"], "/openspec-propose")

    def test_the_init_line_follows_the_cli_on_path(self):
        fake_openspec(self.bin, "1.16.0")
        self.commit_all()
        r = self.gates("--json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["init"], INIT_PLAIN)

    def test_it_needs_no_manifest_and_leaves_the_working_tree_unchanged(self):
        self.lay.project_scope_2x()
        self.commit_all()
        self.assertFalse((self.lay.root / ".gates.yaml").exists())
        before = self.porcelain()
        self.assertEqual(before, "")
        r = self.gates()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.porcelain(), "")


if __name__ == "__main__":
    unittest.main()
