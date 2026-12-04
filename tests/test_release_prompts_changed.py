"""scripts/release status: `prompts_changed` and the advisory prompt reminder.

Each case clones this checkout, tags the clone's HEAD as the latest release, then commits
the edits under test, so `status` sees exactly those commits "since the tag".
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "scripts" / "release"
COMMAND = "python3 scripts/eval-prompts"


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                          capture_output=True, text=True)


class PromptsChangedTest(unittest.TestCase):
    def clone(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        repo = tmp / "repo"
        subprocess.run(["git", "clone", "-q", "--local", str(ROOT), str(repo)],
                       check=True, capture_output=True)
        git(repo, "checkout", "-q", "-B", "main")
        version = json.loads((repo / ".claude-plugin" / "plugin.json").read_text())["version"]
        git(repo, "tag", "-f", f"v{version}")
        return repo

    def edit(self, repo, rel, subject):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a") as fh:
            fh.write("\nan edit made after the tag\n")
        git(repo, "add", rel)
        git(repo, "commit", "-q", "-m", subject)

    def status(self, repo, *args):
        env = dict(os.environ)
        env.pop("CLAUDECODE", None)
        return subprocess.run([sys.executable, str(RELEASE), "status", *args], cwd=repo,
                              env=env, capture_output=True, text=True, timeout=120)

    def test_a_prompt_edit_since_the_tag_is_listed_with_the_command(self):
        # fails if status stays silent about an edited prompt, or omits the eval command
        repo = self.clone()
        self.edit(repo, "agents/tdd-implementer.md", "tighten the implementer")
        text = self.status(repo)
        self.assertIn("agents/tdd-implementer.md", text.stdout)
        self.assertIn(COMMAND, text.stdout)
        data = json.loads(self.status(repo, "--json").stdout)
        self.assertEqual(data["prompts_changed"], ["agents/tdd-implementer.md"])

    def test_prompts_changed_lists_each_shipped_prompt_directory_once(self):
        # fails if skills/ or commands/ is not watched, or a non-prompt shipped path leaks in
        repo = self.clone()
        self.edit(repo, "skills/verify/SKILL.md", "edit a skill")
        self.edit(repo, "commands/start.md", "edit a command")
        self.edit(repo, "hooks/session-brief.sh", "edit a hook")
        data = json.loads(self.status(repo, "--json").stdout)
        self.assertEqual(sorted(data["prompts_changed"]),
                         ["commands/start.md", "skills/verify/SKILL.md"])

    def test_no_prompt_edit_prints_no_reminder(self):
        # fails if the reminder shows, or prompts_changed is non-empty, with no prompt edit
        repo = self.clone()
        self.edit(repo, "hooks/session-brief.sh", "edit a hook")
        text = self.status(repo)
        self.assertNotIn("eval-prompts", text.stdout + text.stderr)
        data = json.loads(self.status(repo, "--json").stdout)
        self.assertEqual(data["prompts_changed"], [])

    def test_the_reminder_leaves_exit_code_and_suggested_level_alone(self):
        # fails if a prompt edit turns the reminder into a refusal or moves the level, or
        # if the level key is renamed so the loop below compares nothing
        plain = self.clone()
        self.edit(plain, "hooks/session-brief.sh", "edit a hook")
        with_prompt = self.clone()
        self.edit(with_prompt, "hooks/session-brief.sh", "edit a hook")
        self.edit(with_prompt, "agents/tdd-implementer.md", "edit a hook")
        a, b = self.status(plain, "--json"), self.status(with_prompt, "--json")
        self.assertEqual(a.returncode, b.returncode)
        da, db = json.loads(a.stdout), json.loads(b.stdout)
        compared = 0
        for key in da:
            if "level" in key or "suggest" in key:
                self.assertEqual(da[key], db[key], key)
                compared += 1
        self.assertGreaterEqual(compared, 1, f"no level/suggest key in {sorted(da)}")


if __name__ == "__main__":
    unittest.main()
