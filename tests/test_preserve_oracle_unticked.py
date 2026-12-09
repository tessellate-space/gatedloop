"""`--ref` and a checked preserve task that no walked commit ticks (change
`preserve-oracle-gaps`, D2).

After a walk that ran, a preserve task checked at the ref and not at the
walk's seed must be judged at a walked commit that ticks it; when none does,
`_preserve_ref_problems` refuses rather than skipping it. Git cannot produce
that state after a real walk, so the refusal is driven directly through the
shim's own function with a constructed `_Completion`. The seed's checked set
it depends on (`checked_at_seed`) is checked on a real repository.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _merge_fixture import CHANGE, GATES_SHIM  # noqa: E402
from _preserve_fixture import TASKS as PRESERVE_TASKS, PreserveRepo  # noqa: E402


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_unticked", str(GATES_SHIM))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


gates = _load_shim()

TASK = "2.1"
REF = "HEAD"
WALKED = ["1" * 40, "2" * 40]
REFUSAL = "refusing rather than skipping"


def _problems(root, checked_at_ref, checked_at_seed, tick_at=None):
    completion = gates._Completion(dict(tick_at or {}), [], set(checked_at_ref),
                                   commits=list(WALKED), walked=True,
                                   checked_at_seed=set(checked_at_seed))
    preserve = {TASK: gates._parse_oracle_body("unit preserve")}
    return gates._preserve_ref_problems(Path(root), REF, [], preserve, completion, None)


class TestCheckedPreserveTaskNoWalkedCommitTicks(unittest.TestCase):
    def test_checked_at_the_ref_but_not_the_seed_and_never_ticked_is_refused(self):
        # Fails if the task is skipped without a word, so a preserve task
        # whose tick no walked commit carries passes `--ref` unjudged.
        with tempfile.TemporaryDirectory() as tmp:
            problems = _problems(tmp, {TASK}, set())
            self.assertEqual(len(problems), 1, problems)
            self.assertIn(TASK, problems[0])
            self.assertIn(REF, problems[0])
            self.assertIn(REFUSAL, problems[0])

    def test_a_tick_index_past_the_walked_commits_is_refused(self):
        # Fails if an entry that is not a walked index counts as a tick, so
        # the task is skipped (or indexes past the walk) instead of refused.
        with tempfile.TemporaryDirectory() as tmp:
            problems = _problems(tmp, {TASK}, set(), tick_at={TASK: 5})
            self.assertEqual(len(problems), 1, problems)
            self.assertIn(TASK, problems[0])
            self.assertIn(REFUSAL, problems[0])

    def test_checked_at_the_seed_is_not_refused(self):
        # Fails if a task completed before the branch (checked at the seed) is
        # refused: it was not completed on this branch, so nothing judges it.
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_problems(tmp, {TASK}, {TASK}), [])

    def test_not_checked_at_the_ref_is_not_refused(self):
        # Fails if an open preserve task is refused for having no tick.
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_problems(tmp, set(), set()), [])


class TestSeedOfAWalkWithNoCommits(unittest.TestCase):
    def test_the_ref_is_its_own_seed(self):
        # Fails if `checked_at_seed` is left empty (or read elsewhere) for a
        # walk that ran but found no commits, so a task checked on the target
        # before the branch was cut is refused under `--ref`.
        tasks = PRESERVE_TASKS.replace("- [ ] 1.1 ", "- [x] 1.1 ", 1)
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=tasks)
            completion = gates._task_completion(repo.lane, CHANGE, "HEAD")
            self.assertTrue(completion.walked)
            self.assertIn("1.1", completion.checked_at_ref)
            self.assertEqual(completion.checked_at_seed, completion.checked_at_ref)


if __name__ == "__main__":
    unittest.main()
