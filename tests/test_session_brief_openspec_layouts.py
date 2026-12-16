"""The session brief offers the upstream authoring steps the project can
actually load (openspec-2-compat D3), on every layout OpenSpec 1.14.3 through
2.4.1 writes. The real `hooks/session-brief.sh` runs with a fake `openspec`
first on `PATH` and a temporary `HOME`, so the layouts are built by hand and
the result is the same whatever OpenSpec is installed.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SESSION_BRIEF = REPO / "hooks" / "session-brief.sh"

MANIFEST = 'gatesVersion: 1\ngates:\n  ci: "true"\nsurfaces:\n  - name: all\n    match: "**"\n'

SKILLS = ["openspec-explore", "openspec-propose", "openspec-apply-change",
          "openspec-sync-specs", "openspec-archive-change"]
COMMANDS = ["apply", "archive", "explore", "propose", "sync", "update"]
TWO_PROJECTS = "Two projects own two halves"


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class BriefLayouts(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.root = tmp / "repo"
        self.home = tmp / "home"
        self.bin = tmp / "bin"
        for d in (self.root, self.home, self.bin):
            d.mkdir()
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "test@example.com")
        _git(self.root, "config", "user.name", "Test")
        (self.root / ".gates.yaml").write_text(MANIFEST)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "initial")
        listing = json.dumps({"changes": [], "root": {"path": str(self.root), "source": "nearest"}})
        fake = self.bin / "openspec"
        fake.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "--version" ]; then echo 2.4.1; exit 0; fi\n'
            f'if [ "$1" = "list" ]; then echo \'{listing}\'; exit 0; fi\n'
            "exit 0\n")
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

    # -- layouts ---------------------------------------------------------
    def skill(self, base: Path, name: str) -> None:
        (base / name).mkdir(parents=True, exist_ok=True)
        (base / name / "SKILL.md").write_text(f"---\nname: {name}\n---\n")

    def project_scope_2x(self, skip=()):
        agents = self.root / ".agents" / "skills"
        links = self.root / ".claude" / "skills"
        links.mkdir(parents=True, exist_ok=True)
        for name in SKILLS:
            if name in skip:
                continue
            self.skill(agents, name)
            (links / name).symlink_to(agents / name, target_is_directory=True)

    def global_2x(self):
        agents = self.home / ".agents" / "skills"
        links = self.home / ".claude" / "skills"
        links.mkdir(parents=True, exist_ok=True)
        for name in SKILLS:
            self.skill(agents, name)
            (links / name).symlink_to(agents / name, target_is_directory=True)

    def commands_1x(self, skip=()):
        d = self.root / ".claude" / "commands" / "opsx"
        d.mkdir(parents=True, exist_ok=True)
        for c in COMMANDS:
            if c not in skip:
                (d / f"{c}.md").write_text(f"# {c}\n")

    def brief(self) -> str:
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        env.update(CLAUDE_PLUGIN_ROOT=str(REPO), CLAUDE_PROJECT_DIR=str(self.root),
                   HOME=str(self.home), PATH=f"{self.bin}{os.pathsep}{env.get('PATH', '')}")
        proc = subprocess.run(["bash", str(SESSION_BRIEF)], cwd=self.root, env=env,
                              capture_output=True, text=True, timeout=60)
        return json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]

    def without_two_projects_sentence(self, ctx: str) -> str:
        return "\n".join(l for l in ctx.splitlines() if not l.startswith(TWO_PROJECTS))

    # -- cases -----------------------------------------------------------
    def assert_skill_menu(self, ctx: str):
        for want in ("/openspec-explore", "/openspec-propose", "/openspec-sync-specs",
                     "/gatedloop:archive"):
            self.assertIn(want, ctx)
        self.assertIn("think through an idea, or author a change: /openspec-explore, then /openspec-propose", ctx)
        self.assertIn("sync edited specs back: /openspec-sync-specs", ctx)
        self.assertIn("archive a completed change: /gatedloop:archive", ctx)
        self.assertNotIn("/opsx:", self.without_two_projects_sentence(ctx))

    def test_a_2x_project_scope_layout_offers_the_skills(self):
        self.project_scope_2x()
        self.assert_skill_menu(self.brief())

    def test_a_2x_global_layout_offers_the_skills(self):
        self.global_2x()
        self.assert_skill_menu(self.brief())

    def test_a_1x_commands_only_layout_offers_the_commands(self):
        self.commands_1x()
        ctx = self.brief()
        for want in ("/opsx:explore", "/opsx:propose", "/opsx:sync", "/gatedloop:archive"):
            self.assertIn(want, ctx)
        self.assertNotIn("/openspec-explore", ctx)

    def test_a_1x_layout_with_skills_and_commands_offers_the_skills(self):
        self.commands_1x()
        for name in SKILLS:
            self.skill(self.root / ".claude" / "skills", name)
        ctx = self.brief()
        self.assertIn("/openspec-propose", ctx)
        self.assertNotIn("/opsx:propose", self.without_two_projects_sentence(ctx))

    def test_a_layout_without_the_archive_step_omits_the_archive_entry(self):
        self.project_scope_2x(skip=("openspec-archive-change",))
        ctx = self.brief()
        self.assertIn("/openspec-propose", ctx)
        self.assertNotIn("/gatedloop:archive", ctx)

    def test_a_commands_layout_without_the_archive_command_omits_the_archive_entry(self):
        self.commands_1x(skip=("archive",))
        ctx = self.brief()
        self.assertIn("/opsx:propose", ctx)
        self.assertNotIn("/gatedloop:archive", ctx)

    def test_only_the_propose_skill_offers_author_a_change_alone(self):
        self.skill(self.root / ".claude" / "skills", "openspec-propose")
        ctx = self.brief()
        self.assertIn("author a change: /openspec-propose", ctx)
        self.assertNotIn("think through an idea", ctx)
        self.assertNotIn("/openspec-explore", ctx)

    def test_only_the_explore_skill_offers_thinking_alone(self):
        self.skill(self.root / ".claude" / "skills", "openspec-explore")
        ctx = self.brief()
        self.assertIn("think through an idea: /openspec-explore", ctx)
        self.assertNotIn("author a change", ctx)

    def test_nothing_resolving_offers_no_authoring_entry_and_still_the_local_gates(self):
        ctx = self.brief()
        self.assertNotIn("think through an idea", ctx)
        self.assertNotIn("author a change", ctx)
        self.assertNotIn("/openspec-propose", ctx)
        self.assertNotIn("sync edited specs back", ctx)
        self.assertIn("gates run ci", ctx)

    def test_the_two_projects_sentence_names_the_skills_and_the_1x_commands(self):
        self.project_scope_2x()
        ctx = self.brief()
        self.assertIn("OpenSpec (its openspec-* skills; /opsx:* on a 1.x project) authors the artifacts, "
                      "gatedloop (/gatedloop:) runs the loop over them.", ctx)


if __name__ == "__main__":
    unittest.main()
