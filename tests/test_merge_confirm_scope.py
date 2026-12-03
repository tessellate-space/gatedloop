"""Step 5 of `gates merge` scopes `confirm` over the merged diff (change
`confirm-scoping`, design D2, D5).

`_merge_confirm` selects over `git diff --name-only <tip> HEAD` without the
loop's state under `.gatedloop/` and the change's own `tasks.md`, by the rule
scoped `ci` uses; anything else, an unreadable diff included, runs the
global `confirm`. Step 5's messages and the `confirm` row name the scope.

These run on `_merge_fixture.MergeRepo` (real git, a bare `origin`): the
merged diff, the merge-row commit the green row is amended into and the
failure row committed on the change's branch are git's, so no cheaper layer
can observe them. Each `confirm` command writes its own marker file outside
the repository, so a test sees which one ran.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _merge_fixture import (
    CHANGE, GATES_SHIM, LEDGER_REL, MergeRepo, combined, git, rows_from_text,
)

_SHIM = None


def _shim():
    """`bin/gates` loaded as a module (it has no `.py` suffix), once."""
    global _SHIM
    if _SHIM is None:
        loader = importlib.machinery.SourceFileLoader("gates_shim_merge_confirm_scope", str(GATES_SHIM))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        _SHIM = module
    return _SHIM


def lines_with(text: str, *needles: str) -> list:
    """Every output line holding all of `needles`."""
    return [ln for ln in text.splitlines() if all(n in ln for n in needles)]


def latest_confirm(rows: list) -> dict:
    mine = [r for r in rows if r.get("gate") == "confirm"]
    if not mine:
        raise AssertionError(f"no `confirm` row in {rows}")
    return mine[-1]


TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"


class MergeConfirmScope(unittest.TestCase):
    """Surfaces `app` and `docs`, each declaring a `confirm` override (unless
    a test builds the manifest without them), beside a global `confirm`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.markers = {
            "global": self.tmp / "ran-confirm-global",
            "app": self.tmp / "ran-confirm-app",
            "docs": self.tmp / "ran-confirm-docs",
        }

    # ---- arranging ---------------------------------------------------------

    def build(self, overrides: bool = True, app_red: bool = False) -> str:
        """Lines appended to `_merge_fixture.BASE_MANIFEST` (which ends
        inside `gates:`)."""
        mk = self.markers
        text = f'  confirm: "touch {mk["global"]}"\nsurfaces:\n'
        for name in ("app", "docs"):
            text += f'  - name: {name}\n    match: "{name}/**"\n'
            if overrides:
                command = "false" if (name == "app" and app_red) else f"touch {mk[name]}"
                text += f'    gates:\n      confirm: "{command}"\n'
        return text

    def untick_on_main(self, repo: MergeRepo) -> None:
        """Plan the change's task open on `main`, so the branch's task
        commit carries its tick into the merged diff."""
        (repo.primary / TASKS_REL).write_text("## 1. Do it\n\n- [ ] 1.1 Add the thing\n")
        repo.approve_plan()
        git(repo.primary, "add", "-A")
        git(repo.primary, "commit", "-q", "-m", "plan: add-thing, task open")
        git(repo.primary, "push", "-q", "origin", "HEAD:main")
        repo.push_log.write_text("")

    def change(self, *paths: str, overrides: bool = True, app_red: bool = False,
               tick: bool = False, prove: bool = True) -> MergeRepo:
        """Change `add-thing` on its branch in the primary checkout, one task
        commit adding `paths` (and ticking `tasks.md` when `tick`), its head
        proven."""
        repo = MergeRepo(self.tmp, manifest_extra=self.build(overrides, app_red))
        if tick:
            self.untick_on_main(repo)
        lane = repo.start_change(lane=False)
        if tick:
            (lane / TASKS_REL).write_text("## 1. Do it\n\n- [x] 1.1 Add the thing\n")
        for rel in paths[:-1]:
            f = lane / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f"{rel}\n")
        repo.task_commit(paths[-1], f"{paths[-1]}\n", "1.1 add the thing")
        if prove:
            repo.prove_head()
        return repo

    def ran(self) -> set:
        return {name for name, path in self.markers.items() if path.exists()}

    def merged(self, repo: MergeRepo) -> str:
        r = repo.merge()
        self.assertEqual(r.returncode, 0, combined(r))
        return combined(r)

    def published_confirm(self, repo: MergeRepo) -> dict:
        return latest_confirm(repo.rows_at(repo.origin_main()))

    # ---- through `gates merge` ---------------------------------------------

    def test_single_surface_merge_with_ledger_and_tick_runs_the_override(self):
        repo = self.change("app/thing.py", tick=True)
        text = self.merged(repo)
        self.assertEqual(self.ran(), {"app"})
        self.assertEqual(self.published_confirm(repo).get("scope"), "app")
        self.assertTrue(lines_with(text, "`confirm[app]`"), text)

    def test_docs_only_merge_runs_the_docs_confirm(self):
        repo = self.change("docs/guide.md")
        self.merged(repo)
        self.assertEqual(self.ran(), {"docs"})

    def test_two_surface_merge_runs_the_global_confirm_and_records_full(self):
        repo = self.change("app/thing.py", "docs/guide.md")
        text = self.merged(repo)
        self.assertEqual(self.ran(), {"global"})
        self.assertEqual(self.published_confirm(repo).get("scope"), "full")
        self.assertTrue(lines_with(text, "confirm[full] — "), text)
        self.assertTrue(lines_with(text, "`confirm[full]`"), text)

    def test_unmatched_path_runs_the_global_confirm_and_names_the_path(self):
        repo = self.change("app/thing.py", "tools/run.sh")
        text = self.merged(repo)
        self.assertEqual(self.ran(), {"global"})
        self.assertTrue(lines_with(text, "confirm[full]", "tools/run.sh"), text)

    def test_no_override_declared_runs_the_global_confirm(self):
        repo = self.change("app/thing.py", overrides=False)
        self.merged(repo)
        self.assertEqual(self.ran(), {"global"})
        self.assertEqual(self.published_confirm(repo).get("scope"), "full")

    def test_red_scoped_confirm_publishes_nothing_and_records_its_scope_on_the_branch(self):
        repo = self.change("app/thing.py", app_red=True)
        before = repo.origin_main()
        r = repo.merge()
        text = combined(r)
        self.assertNotEqual(r.returncode, 0, text)
        self.assertEqual(repo.origin_main(), before)
        self.assertEqual(repo.pushes(), 0)
        self.assertEqual(latest_confirm(repo.rows_at(f"refs/heads/{CHANGE}")).get("scope"), "app", text)
        self.assertTrue(lines_with(text, "`confirm[app]`"), text)

    # ---- in process: a merged diff git cannot read ---------------------------

    def test_unreadable_merged_diff_runs_the_global_confirm_announced_full(self):
        # `gates merge` computes `tip` itself, so a failing `git diff` cannot
        # be provoked through the CLI: `_merge_confirm` is called directly
        # with a tip naming no commit.
        repo = self.change("app/thing.py", prove=False)
        shim = _shim()
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, repo.env(), clear=True):
            self.addCleanup(os.chdir, os.getcwd())
            os.chdir(repo.primary)
            m, _path = shim.load_manifest()
            root = Path(m["__root__"])
            position = shim._head_position(root)
            tip = "0" * 40
            stub = mock.patch.object(shim, "_merge_commit", lambda *a, **k: "0" * 40)
            stub.start()
            self.addCleanup(stub.stop)
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                result = shim._merge_confirm(m, root, CHANGE, tip, position)
        text = stdout.getvalue() + stderr.getvalue()
        self.assertIsNone(result, text)
        self.assertEqual(self.ran(), {"global"})
        needle = "confirm[full] — the merged diff could not be read: "
        found = lines_with(text, needle)
        self.assertTrue(found, text)
        self.assertTrue(found[0].split(needle, 1)[1].strip(), text)
        ledger = repo.primary / LEDGER_REL
        self.assertEqual(latest_confirm(rows_from_text(ledger.read_text())).get("scope"), "full")


if __name__ == "__main__":
    unittest.main()
