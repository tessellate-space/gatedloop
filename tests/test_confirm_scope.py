"""A per-surface `confirm` override (change `confirm-scoping`).

`gates validate` accepts a `confirm` override beside `ci`/`unit` and refuses
one that could never run: with no global `confirm` to narrow from, or on a
catch-all surface, which selection ignores (design D1). `gates run confirm`
selects over `--changed` by the rule scoped `ci` uses, announces the scope
and records it in its ledger row (D3, D4).

Every case runs the real shim in a throwaway repository on the change's
branch: the verdicts are the shim's exit status, its output, which command
ran (each `confirm` command writes its own marker file outside the
repository) and the ledger row it appends.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _provenance_fixture import ProvRepo, gates, git, read_rows


def out(proc) -> str:
    return (proc.stdout or "") + (proc.stderr or "")


def lines_with(text: str, *needles: str) -> list:
    """Every output line holding all of `needles`."""
    return [ln for ln in text.splitlines() if all(n in ln for n in needles)]


def latest(rows: list, gate: str) -> dict:
    mine = [r for r in rows if r.get("gate") == gate]
    if not mine:
        raise AssertionError(f"no `{gate}` row in {rows}")
    return mine[-1]


def manifest(global_gates: str, surfaces: str) -> str:
    """A manifest declaring `ci` plus `global_gates` (lines under `gates:`),
    and the `surfaces:` block `surfaces`."""
    return 'gatesVersion: 1\ngates:\n  ci: "true"\n' + global_gates + "surfaces:\n" + surfaces


GLOBAL_CONFIRM = '  confirm: "true"\n'
GLOBAL_VERIFY = '  verify: "true"\n'


def surface(name: str, match: str, gate: str | None = None) -> str:
    text = f'  - name: {name}\n    match: "{match}"\n'
    if gate:
        text += f'    gates:\n      {gate}: "true"\n'
    return text


class ValidateConfirmOverride(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def validate(self, text: str):
        repo = ProvRepo(self.tmp, manifest=text)
        return gates(repo.root, "validate")

    def test_confirm_override_without_global_confirm_is_refused_as_ungrounded(self):
        r = self.validate(manifest("", surface("app", "app/**", "confirm")))
        text = out(r)
        self.assertNotEqual(r.returncode, 0, text)
        self.assertTrue(lines_with(text, "app", "confirm"), text)
        # The refusal is the missing global, not "this gate is not scopable".
        self.assertNotIn("may be overridden per-surface", text)

    def test_confirm_override_on_catchall_surface_is_refused(self):
        r = self.validate(manifest(GLOBAL_CONFIRM, surface("everything", "**", "confirm")))
        text = out(r)
        self.assertNotEqual(r.returncode, 0, text)
        self.assertTrue(lines_with(text, "everything", "never selected"), text)

    def test_confirm_override_on_a_scoped_surface_validates(self):
        r = self.validate(manifest(GLOBAL_CONFIRM, surface("app", "app/**", "confirm")))
        self.assertEqual(r.returncode, 0, out(r))

    def test_another_gates_override_is_refused_naming_the_three_scopable_gates(self):
        r = self.validate(manifest(GLOBAL_VERIFY, surface("app", "app/**", "verify")))
        text = out(r)
        self.assertNotEqual(r.returncode, 0, text)
        self.assertTrue(lines_with(text, "verify", "'ci'/'unit'/'confirm'"), text)

    def test_catchall_ci_override_still_validates(self):
        r = self.validate(manifest("", surface("everything", "**", "ci")))
        self.assertEqual(r.returncode, 0, out(r))

    def test_bad_brace_surface_with_confirm_override_lists_every_error(self):
        surfaces = surface("broken", "src/{a,b", "confirm") + surface("app", "app/**", "verify")
        r = self.validate(manifest(GLOBAL_CONFIRM + GLOBAL_VERIFY, surfaces))
        text = out(r)
        self.assertNotEqual(r.returncode, 0, text)
        self.assertIn("unbalanced '{'", text)
        self.assertTrue(lines_with(text, "verify"), text)
        self.assertNotIn("never selected", text)
        self.assertNotIn("Traceback", text)


class RunConfirmScope(unittest.TestCase):
    """`gates run confirm` on the change's branch, with surfaces `app` and
    `web` each declaring a `confirm` override (unless a test builds the
    manifest without them)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.markers = {
            "global": self.tmp / "ran-confirm-global",
            "app": self.tmp / "ran-confirm-app",
            "web": self.tmp / "ran-confirm-web",
            "ci": self.tmp / "ran-ci-global",
        }

    def build(self, overrides: bool = True) -> str:
        mk = self.markers
        text = (
            "gatesVersion: 1\ngates:\n"
            f'  ci: "touch {mk["ci"]}"\n'
            f'  confirm: "touch {mk["global"]}"\n'
            "surfaces:\n"
        )
        for name in ("app", "web"):
            text += f'  - name: {name}\n    match: "{name}/**"\n'
            if overrides:
                text += f'    gates:\n      confirm: "touch {mk[name]}"\n'
        return text

    def repo(self, overrides: bool = True) -> ProvRepo:
        return ProvRepo(self.tmp, manifest=self.build(overrides))

    def ran(self) -> set:
        return {name for name, path in self.markers.items() if path.exists()}

    def confirm(self, repo: ProvRepo, *changed: str):
        args = ["run", "confirm"]
        if changed:
            args += ["--changed", *changed]
        return gates(repo.root, *args)

    def test_changed_set_on_one_surface_runs_its_override_and_records_the_scope(self):
        repo = self.repo()
        r = self.confirm(repo, "app/thing.py")
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"app"})
        self.assertTrue(lines_with(out(r), "confirm[app]"), out(r))
        self.assertEqual(latest(read_rows(repo.root), "confirm").get("scope"), "app")

    def test_changed_set_across_two_overriding_surfaces_runs_the_global_confirm(self):
        repo = self.repo()
        r = self.confirm(repo, "app/thing.py", "web/page.js")
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"global"})
        self.assertEqual(latest(read_rows(repo.root), "confirm").get("scope"), "full")

    def test_unmatched_changed_path_runs_the_global_confirm_and_names_the_path(self):
        repo = self.repo()
        r = self.confirm(repo, "app/thing.py", "tools/run.sh")
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"global"})
        self.assertTrue(lines_with(out(r), "confirm[full]", "tools/run.sh"), out(r))

    def test_no_changed_set_runs_the_global_confirm_and_says_so(self):
        repo = self.repo()
        r = self.confirm(repo)
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"global"})
        self.assertTrue(lines_with(out(r), "confirm[full]", "no changed set"), out(r))
        self.assertEqual(latest(read_rows(repo.root), "confirm").get("scope"), "full")

    def test_without_any_override_the_global_confirm_records_scope_full(self):
        repo = self.repo(overrides=False)
        r = self.confirm(repo, "app/thing.py")
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"global"})
        self.assertEqual(latest(read_rows(repo.root), "confirm").get("scope"), "full")

    def test_a_confirm_only_override_leaves_ci_on_the_global_ci(self):
        repo = self.repo()
        f = repo.root / "app" / "thing.py"
        f.parent.mkdir(parents=True)
        f.write_text("x = 1\n")
        git(repo.root, "add", "-A")
        r = gates(repo.root, "run", "ci")
        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(self.ran(), {"ci"})


if __name__ == "__main__":
    unittest.main()
