"""A per-surface `confirm` override (change `confirm-scoping`).

`gates validate` accepts a `confirm` override beside `ci`/`unit` and refuses
one that could never run: with no global `confirm` to narrow from, or on a
catch-all surface, which selection ignores (design D1). Every case runs the
real shim on a manifest in a throwaway repository, because the verdict is
`gates validate`'s exit status and its listed errors.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _provenance_fixture import ProvRepo, gates


def out(proc) -> str:
    return (proc.stdout or "") + (proc.stderr or "")


def lines_with(text: str, *needles: str) -> list:
    """Every output line holding all of `needles`."""
    return [ln for ln in text.splitlines() if all(n in ln for n in needles)]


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


if __name__ == "__main__":
    unittest.main()
