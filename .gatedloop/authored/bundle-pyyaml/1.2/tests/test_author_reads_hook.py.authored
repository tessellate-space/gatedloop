"""`hooks/record-author-reads.sh` (change `author-read-provenance`, task 2.1,
design D2): the hook exits 0 without starting Python unless the payload is
the test author's and the repository's manifest mentions `author-reads` (or
the shell cannot tell), pipes every other payload to `gates tests reads`, and
never blocks.

The fast-path cases run `bash` by absolute path with `PATH` holding only
`cat`, `git`, `grep` and a `python3` stub that writes a sentinel file, and
with `CLAUDE_PLUGIN_ROOT` at a copy of the plugin whose `bin/gates` starts
through that `PATH`. Whether Python started is a property of the process
tree, which no cheaper layer than a real shell can observe; the sentinel is
the only way to see it.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import (  # noqa: E402
    AUTHOR, CHANGE, DESIGN, HOOKS_JSON, REPO, ReadsRepo, env, pre_tool, stop,
)

BASH = shutil.which("bash") or "/bin/bash"
BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


class FastPathTest(unittest.TestCase):
    """The shell's two exits, and everything it must let through."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.sentinel = self.tmp / "python-started"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for tool in ("cat", "git", "grep"):
            os.symlink(shutil.which(tool), self.bin / tool)
        stub = self.bin / "python3"
        stub.write_text(f"#!/bin/sh\n: > '{self.sentinel}'\nexit 0\n")
        stub.chmod(0o755)
        self.plugin = self.tmp / "plugin"
        for part in ("bin", "hooks", "vendor"):
            shutil.copytree(REPO / part, self.plugin / part)

    def project(self, files: dict) -> Path:
        root = self.tmp / "project"
        root.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True,
                       capture_output=True, env=env())
        for name, text in files.items():
            (root / name).write_text(text)
        return root

    def run_hook(self, payload: dict) -> subprocess.CompletedProcess:
        return subprocess.run(
            [BASH, str(self.plugin / "hooks" / "record-author-reads.sh")],
            input=json.dumps(payload), capture_output=True, text=True, cwd=self.tmp,
            env={"PATH": str(self.bin), "HOME": str(self.tmp),
                 "CLAUDE_PLUGIN_ROOT": str(self.plugin)},
        )

    def read_payload(self, cwd, agent_type=AUTHOR) -> dict:
        return pre_tool(cwd, "Read", {"file_path": str(Path(cwd) / "x.py")}, "agent-1", agent_type)

    def assert_no_python(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        self.assertFalse(self.sentinel.exists())

    def assert_python(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.sentinel.exists())

    def test_another_agent_starts_no_python(self):
        root = self.project({".gates.yaml": BASE + "loop:\n  author-reads: record\n"})
        self.assert_no_python(self.run_hook(self.read_payload(root, "tdd-implementer")))

    def test_a_manifest_that_never_mentions_the_key_starts_no_python(self):
        root = self.project({".gates.yaml": BASE})
        self.assert_no_python(self.run_hook(self.read_payload(root)))

    def test_record_reaches_the_shim(self):
        root = self.project({".gates.yaml": BASE + "loop:\n  author-reads: record\n"})
        self.assert_python(self.run_hook(self.read_payload(root)))

    def test_skip_reaches_the_shim_which_decides(self):
        root = self.project({".gates.yaml": BASE + "loop:\n  author-reads: skip\n"})
        self.assert_python(self.run_hook(self.read_payload(root)))

    def test_a_json_manifest_naming_the_key_reaches_the_shim(self):
        root = self.project({".gates.json": json.dumps(
            {"gatesVersion": 1, "gates": {"ci": "true"}, "loop": {"author-reads": "record"}})})
        self.assert_python(self.run_hook(self.read_payload(root)))

    def test_a_cwd_outside_any_repository_falls_through(self):
        outside = self.tmp / "not-a-repo"
        outside.mkdir()
        self.assert_python(self.run_hook(self.read_payload(outside)))


class RealShimTest(unittest.TestCase):
    """The hook with the real `python3` and this checkout's plugin root."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = ReadsRepo(tmp.name)

    def run_hook(self, payload: dict) -> subprocess.CompletedProcess:
        return subprocess.run([BASH, str(REPO / "hooks" / "record-author-reads.sh")],
                              input=json.dumps(payload), capture_output=True, text=True,
                              cwd=self.repo.root, env=env(CLAUDE_PLUGIN_ROOT=str(REPO)))

    def test_a_recorded_read_is_logged_and_a_stop_appends_a_row(self):
        root, agent = self.repo.root, "agent-hook"
        brief = pre_tool(root, "Bash", {"command": f"gates tests brief {CHANGE}"}, agent)
        read = pre_tool(root, "Read", {"file_path": str(root / DESIGN)}, agent)
        for payload in (brief, read):
            r = self.run_hook(payload)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.repo.log(agent).exists())
        self.assertNotEqual(self.repo.log(agent).read_text().strip(), "")
        r = self.run_hook(stop(root, agent, self.repo.transcript()))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.repo.author_rows(agent)), 1)

    def test_a_failing_record_exits_0_with_the_failure_on_stderr(self):
        root = self.repo.root
        blocked = root / ".gatedloop" / "out" / "author-reads"
        blocked.parent.mkdir(parents=True, exist_ok=True)
        blocked.write_text("a file where the log directory should be\n")
        r = self.run_hook(pre_tool(root, "Read", {"file_path": str(root / DESIGN)}, "agent-x"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(r.stderr.strip(), "")


class RegistrationTest(unittest.TestCase):
    def test_both_entries_run_the_script_through_the_plugin_root(self):
        hooks = json.loads(HOOKS_JSON.read_text())["hooks"]
        for event, matcher in (("PreToolUse", "Read|Grep|Glob|Bash"),
                               ("SubagentStop", "^(gatedloop:)?test-author$")):
            with self.subTest(event=event):
                commands = [h.get("command", "") for e in hooks.get(event, [])
                            if e.get("matcher") == matcher for h in e.get("hooks", [])]
                self.assertTrue(any("${CLAUDE_PLUGIN_ROOT}/hooks/record-author-reads.sh" in c
                                    for c in commands), commands)


if __name__ == "__main__":
    unittest.main()
