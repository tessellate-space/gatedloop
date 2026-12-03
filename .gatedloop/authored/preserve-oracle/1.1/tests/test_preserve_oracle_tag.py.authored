"""The `[oracle: <gate> preserve]` tag: how `gates validate` parses it, what the
approval covers and how drift is caught (openspec change `preserve-oracle`,
design D1 and D6).

`preserve` takes the second-word slot `characterization` uses, carries no
`rewrites:` clause and never follows `none`; a one-word `[oracle: preserve]`
still names a gate. A plan without the modifier hashes as it did on 0.13.0,
and the modifier added on the target or on the change branch is caught.

Every repository is a throwaway one, driven through the shim as a subprocess.
Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _merge_fixture import CHANGE, combined  # noqa: E402
from _preserve_fixture import (  # noqa: E402
    HELD, TASKS_NO_PRESERVE, TASKS_REL, PreserveRepo, manifest, reference_shim,
)
from _usage_fixture import CHANGE as PLAN, change_repo, env, git, run_gates  # noqa: E402

# Design D1: what `gates validate` prints for every malformed or missing tag.
ORACLE_TAG_SYNTAX = (
    "[oracle: <gate>], [oracle: <gate> characterization], [oracle: <gate> preserve] or "
    "[oracle: none], a gate other than a preserve one optionally ending "
    "`rewrites: <path>[, <path>]...`"
)


def _tasks(tag: str, text: str = "Refactor the parser in `src/parser.py`") -> str:
    return ("## 1. Widget\n\n- [ ] 1.1 Add the widget [oracle: unit]\n\n"
            f"## 2. Parser\n\n- [ ] 2.1 {text} [oracle: {tag}]\n")


def _validate(tmp: str, tasks: str):
    root = change_repo(Path(tmp), manifest=manifest(), tasks=tasks)
    return run_gates(root, "validate")


class TestTheTag(unittest.TestCase):
    """Regressions guarded: a refactor tag refused, a combination the design
    forbids accepted (or refused without saying where), and a one-word tag
    reread as the modifier."""

    def test_a_refactor_tag_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = _validate(tmp, _tasks("unit preserve"))
            self.assertEqual(r.returncode, 0, combined(r))

    def test_each_malformed_combination_fails_naming_change_task_and_tag(self):
        cases = {
            "unit characterization preserve": [],
            "unit preserve characterization": [],
            "none preserve": [],
            "unit preserve rewrites: tests/a.test.ts": ["a task that preserves every test rewrites none"],
        }
        for tag, extra in cases.items():
            with self.subTest(tag=tag), tempfile.TemporaryDirectory() as tmp:
                r = _validate(tmp, _tasks(tag))
                out = combined(r)
                self.assertEqual(r.returncode, 1, out)
                for wanted in (PLAN, "2.1", tag, *extra):
                    self.assertIn(wanted, out)

    def test_validate_prints_the_accepted_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = _validate(tmp, _tasks("unit characterization preserve"))
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn(ORACLE_TAG_SYNTAX, combined(r))

    def test_a_preserve_task_naming_a_test_path_warns_and_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = _validate(tmp, _tasks("unit preserve",
                                      "Refactor `src/parser.py` beside `tests/test_parser.py`"))
            out = combined(r)
            self.assertEqual(r.returncode, 0, out)
            for wanted in (PLAN, "2.1", "tests/test_parser.py"):
                self.assertIn(wanted, out)
        with tempfile.TemporaryDirectory() as tmp:
            r = _validate(tmp, _tasks("unit preserve", "Refactor `src/parser.py`"))
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn("src/parser.py", combined(r),
                             "a path the heuristic does not class as a test is not warned about")

    def test_a_one_word_preserve_tag_still_names_a_gate(self):
        tasks = TASKS_NO_PRESERVE.replace("2.1 Refactor the parser in `src/parser.py` [oracle: unit]",
                                          "2.1 Refactor the parser in `src/parser.py` [oracle: preserve]")
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=tasks,
                                manifest_text=manifest(gates_extra='  preserve: "true"\n'))
            r = repo.gates("validate", cwd=repo.lane)
            self.assertEqual(r.returncode, 0, combined(r))
            brief = repo.gates("tests", "brief", CHANGE, cwd=repo.lane)
            self.assertEqual(brief.returncode, 0, combined(brief))
            self.assertIn("2.1: `preserve`, red first", brief.stdout)


class TestTheApproval(unittest.TestCase):
    """Regressions guarded: every approved plan voided by the upgrade, and a
    modifier slipped in after approval (on the target or the branch)."""

    def test_a_plan_with_no_preserve_tag_keeps_its_approval_sha(self):
        tasks = ("## 1. Work\n\n"
                 "- [ ] 1.1 Add it [oracle: unit]\n"
                 "- [ ] 1.2 Guard it [oracle: unit characterization]\n"
                 "- [ ] 1.3 Rework its test [oracle: unit rewrites: tests/test_it.py]\n"
                 "- [ ] 1.4 Document it [oracle: none]\n")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "repo").mkdir()
            root = change_repo(Path(tmp) / "repo", manifest=manifest(), tasks=tasks)
            # The approval hashes the plan artifacts (proposal and design), so
            # the change holds both; the design quotes every tag form the plan
            # uses, none of them preserve.
            plan_dir = root / "openspec" / "changes" / PLAN
            (plan_dir / "proposal.md").write_text("# Proposal: Work\n\n## Why\n\nBecause.\n")
            (plan_dir / "design.md").write_text("# Design\n\n## Tasks\n\n" + tasks)
            git(root, "add", "-A")
            git(root, "commit", "-m", "plan artifacts")
            now = run_gates(root, "approval", "sha", PLAN)
            old = subprocess.run([sys.executable, str(reference_shim(Path(tmp))), "approval", "sha", PLAN],
                                 cwd=root, capture_output=True, text=True, env=env(), timeout=120)
            self.assertEqual(now.returncode, 0, combined(now))
            self.assertEqual(old.returncode, 0, combined(old))
            self.assertTrue(now.stdout.strip())
            self.assertEqual(now.stdout, old.stdout)

    def test_a_modifier_added_on_the_target_voids_check_implement(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=TASKS_NO_PRESERVE)
            before = repo.gates("discipline", "check-implement", CHANGE, cwd=repo.lane)
            self.assertEqual(before.returncode, 0, f"fixture plan not approved: {combined(before)}")
            repo.advance_target(TASKS_REL, TASKS_NO_PRESERVE.replace(
                "2.1 Refactor the parser in `src/parser.py` [oracle: unit]",
                "2.1 Refactor the parser in `src/parser.py` [oracle: unit preserve]"))
            after = repo.gates("discipline", "check-implement", CHANGE, cwd=repo.lane)
            self.assertEqual(after.returncode, 1, combined(after))

    def test_a_modifier_added_on_the_change_branch_is_refused_at_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=TASKS_NO_PRESERVE)
            repo.write(TASKS_REL, TASKS_NO_PRESERVE.replace(
                "2.1 Refactor the parser in `src/parser.py` [oracle: unit]",
                "2.1 Refactor the parser in `src/parser.py` [oracle: unit preserve]"))
            repo.hold(HELD)
            r = repo.handoff()
            out = combined(r)
            self.assertNotEqual(r.returncode, 0, out)
            self.assertIn("2.1", out)
            self.assertIn("unit preserve", out)
            self.assertEqual(repo.handoff_rows(), [], "a refused handoff records nothing")


if __name__ == "__main__":
    unittest.main()
