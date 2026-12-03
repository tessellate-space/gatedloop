"""`hooks/gate-reviewer-bash.sh` (change `review-provenance`, task 3.1;
change `reviewer-allowlist-hardening`, task 1.1).

A `PreToolUse` `Bash` hook that narrows the `convention-review` agent to a
read-only command set and leaves every other agent and the main session
untouched. A denial is exit 2 with the reason on stderr, as the other gate
hooks deny. Driven as the host drives it: the tool call as JSON on stdin.

The shim is accepted only as one of three literal spellings: `gates`,
`./bin/gates` and `${CLAUDE_PLUGIN_ROOT}/bin/gates` (unexpanded, as the hook
sees the command text before the shell does). Any other path whose last
component is `gates` is not the shim.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "gate-reviewer-bash.sh"
HOOKS_JSON = REPO / "hooks" / "hooks.json"

REVIEWER = "convention-review"
SCOPED_REVIEWER = "gatedloop:convention-review"
ALLOWED_SET = ("git diff", "git show", "git log", "git status", "gates rules", "gates tests show")
SHIM_SPELLINGS = ("gates", "./bin/gates", "${CLAUDE_PLUGIN_ROOT}/bin/gates")


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["CLAUDE_PLUGIN_ROOT"] = str(REPO)
    return env


def _call(command: str, agent_type=REVIEWER) -> subprocess.CompletedProcess:
    body = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(REPO),
            "tool_input": {"command": command}}
    if agent_type is not None:
        body.update({"agent_type": agent_type, "agent_id": "agent-5"})
    return subprocess.run(["bash", str(HOOK)], input=json.dumps(body), capture_output=True,
                          text=True, env=_env())


class ReviewerBashTest(unittest.TestCase):
    def assertAllowed(self, command, agent_type=REVIEWER):
        r = _call(command, agent_type)
        self.assertEqual(r.returncode, 0, f"{command!r} was denied: {r.stderr}")

    def assertDenied(self, command, agent_type=REVIEWER):
        r = _call(command, agent_type)
        self.assertEqual(r.returncode, 2, f"{command!r} was not denied: {r.stdout}{r.stderr}")
        for allowed in ALLOWED_SET:
            self.assertIn(allowed, r.stderr, f"the reason must name the allowed set ({allowed})")
        return r


class TestAllowedReads(ReviewerBashTest):
    def test_a_read_command_is_allowed(self):
        # Fails if the allowlist blocks the reviewer's own work, `git diff`.
        self.assertAllowed("git diff --staged")

    def test_every_member_of_the_set_is_allowed(self):
        # Fails if one of the six commands the reviewer needs is missing.
        for cmd in ("git diff", "git show HEAD", "git log --oneline -5", "git status --short",
                    "gates rules", "gates tests show add-thing"):
            with self.subTest(cmd=cmd):
                self.assertAllowed(cmd)

    def test_the_shim_is_accepted_in_each_of_its_three_spellings(self):
        # Fails if one of the spellings the prompts use (bare on PATH, this
        # repo's `./bin/gates`, the unexpanded plugin-root path) is refused,
        # for either of the two shim reads.
        for shim in SHIM_SPELLINGS:
            for args in ("rules", "tests show add-thing"):
                cmd = f"{shim} {args}"
                with self.subTest(cmd=cmd):
                    self.assertAllowed(cmd)

    def test_an_all_read_compound_command_is_allowed(self):
        # Fails if a compound of allowed parts is refused.
        self.assertAllowed("git diff --staged && git status")
        self.assertAllowed("git log -1; ./bin/gates rules")

    def test_the_plugin_scoped_agent_name_is_held_to_the_same_set(self):
        # Fails if the prefixed `agent_type` is not recognised as the reviewer.
        self.assertAllowed("git diff", SCOPED_REVIEWER)


class TestDenials(ReviewerBashTest):
    def test_a_commit_is_denied(self):
        # Fails if the reviewer can commit.
        self.assertDenied("git commit -m x")

    def test_recording_its_own_review_is_denied(self):
        # Fails if the reviewer can write the ledger row that its own review stands on.
        self.assertDenied("gates review record clean")
        self.assertDenied("./bin/gates review record clean --task 1.1")

    def test_a_program_merely_named_gates_is_denied(self):
        # Fails if the shim is still matched by its last path component, so any
        # file called `gates` (one the reviewer finds or another tool left) runs.
        for cmd in ("/tmp/x/gates rules", "../gates rules",
                    "/opt/plugin/bin/gates tests show add-thing"):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_a_near_spelling_or_a_non_read_subcommand_of_the_shim_is_denied(self):
        # Fails if the literal match is loosened to a prefix (`gates2`), or if an
        # accepted spelling carries a subcommand outside the two reads.
        self.assertDenied("./bin/gates2 rules")
        self.assertDenied("./bin/gates run ci")

    def test_a_file_writing_flag_is_denied(self):
        # Fails if `--output` (which makes git diff write a file) passes as a read.
        self.assertDenied("git diff --output=x")
        self.assertDenied("git diff --output x")
        self.assertDenied("git log --output=x")

    def test_a_global_option_before_the_subcommand_is_denied(self):
        # Fails if `git -C <dir> diff` / `git -c k=v log` match, retargeting a
        # parse that does not follow the change of directory or config.
        self.assertDenied("git -C . diff")
        self.assertDenied("git -c core.pager=x log")

    def test_other_commands_are_denied(self):
        # Fails if the hook is a denylist: everything outside the set is denied.
        for cmd in ("ls", "cat README.md", "git push", "git checkout main", "python3 -c 1",
                    "gates run ci", "gates merge add-thing"):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_a_commit_from_the_plugin_scoped_agent_is_denied(self):
        # Fails if only the bare agent name is held to the set.
        self.assertDenied("git commit -m x", SCOPED_REVIEWER)

    def test_a_mixed_compound_command_is_denied(self):
        # Fails if one allowed part carries a denied part through.
        self.assertDenied("git diff && git commit -m x")
        self.assertDenied("git status; gates review record clean")
        self.assertDenied("git diff | tee out.txt")


class TestOthersUntouched(ReviewerBashTest):
    def test_the_implementer_is_not_denied_by_this_hook(self):
        # Fails if the narrowing leaks to the agent that must commit and record.
        self.assertAllowed("git commit -m x", "tdd-implementer")
        self.assertAllowed("gates review record clean --task 1.2", "tdd-implementer")
        self.assertAllowed("git diff --output=x", "tdd-implementer")

    def test_the_main_session_is_not_denied_by_this_hook(self):
        # Fails if a call with no agent at all is held to the reviewer's set.
        self.assertAllowed("git commit -m x", None)
        self.assertAllowed("gates review record clean", None)

    def test_an_agent_whose_name_merely_contains_the_reviewer_is_untouched(self):
        # Fails if the agent match is a substring, narrowing a lookalike.
        self.assertAllowed("git commit -m x", "my-convention-review-helper")


class TestRegistration(unittest.TestCase):
    def test_the_script_is_a_bash_pretooluse_hook(self):
        # Fails if the script is not registered next to the other Bash gates.
        hooks = json.loads(HOOKS_JSON.read_text())["hooks"]["PreToolUse"]
        commands = [h["command"] for e in hooks if e.get("matcher") == "Bash" for h in e["hooks"]]
        self.assertIn('bash "${CLAUDE_PLUGIN_ROOT}/hooks/gate-reviewer-bash.sh"', commands)


if __name__ == "__main__":
    unittest.main()
