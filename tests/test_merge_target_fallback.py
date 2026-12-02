"""The merge target falls back to the remote-tracking default branch
(change `lock-parity`, task 1.1, design D1; gate-binding's "Merge-target
resolution is generic and degrades loudly").

Observed through `gates run live-check`, the reader the requirement's own
scenarios name: change-level selection takes the merge-base diff against the
merge target, the diff decides which surface is hot, and only a hot
surface's probe runs. Each surface's probe touches its own marker file, so
which probes ran says which target was resolved. (`gates surfaces` reads the
working set only, so it cannot see the target.) Each case runs in a clone of
a real bare `origin` detached at a branch head, because which refs exist
(`origin/HEAD`, a local `main`, `origin/main`) is git's state and the
behaviour under test; no cheaper layer has it.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_parity_fixture import forge_clone
from _merge_fixture import CHANGE, MergeRepo, combined, git


def surfaces(markers: Path) -> str:
    """Two surfaces whose probes each touch a marker under `markers`."""
    return (
        "surfaces:\n"
        "  - name: surf_alpha\n"
        '    match: "alpha/**"\n'
        f"    live-check: \"touch '{markers / 'alpha.ran'}'\"\n"
        "  - name: surf_beta\n"
        '    match: "beta/**"\n'
        f"    live-check: \"touch '{markers / 'beta.ran'}'\"\n"
    )


class FallbackTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.markers = Path(self._tmp.name) / "markers"
        self.markers.mkdir()
        self.repo = MergeRepo(Path(self._tmp.name) / "repo",
                              manifest_extra=surfaces(self.markers))
        self.repo.start_change(lane=True)

    def tearDown(self):
        self._tmp.cleanup()

    def push(self) -> str:
        git(self.repo.lane, "push", "-q", "origin", f"HEAD:refs/heads/{CHANGE}")
        return git(self.repo.lane, "rev-parse", "HEAD")

    def live_check(self, clone: Path) -> str:
        """Run change-level selection in `clone`; return its output."""
        r = self.repo.gates("run", "live-check", "--change", CHANGE, cwd=clone)
        return combined(r) + f"\n[exit {r.returncode}]"

    def ran(self, surface: str) -> bool:
        return (self.markers / f"{surface}.ran").exists()

    def test_a_detached_checkout_resolves_origin_main(self):
        """Fails if a clone with no `origin/HEAD` and no local `main` resolves
        no target: selection then falls back to the clean working set, the
        surface the committed change touched is not hot, and its probe never
        runs."""
        self.repo.task_commit("alpha/x.txt", "x\n", "touch alpha")
        clone = forge_clone(self.repo, self.push())

        out = self.live_check(clone)

        self.assertTrue(self.ran("alpha"), out)
        self.assertFalse(self.ran("beta"), out)

    def test_origin_head_still_wins(self):
        """Fails if the fallback runs before `origin/HEAD`: with `origin/HEAD`
        at `origin/trunk`, which already holds the beta commit, only alpha is
        in the merge-base diff; against `origin/main` beta would be too, and
        its probe would run."""
        self.repo.task_commit("beta/y.txt", "y\n", "touch beta")
        git(self.repo.lane, "push", "-q", "origin", "HEAD:refs/heads/trunk")
        self.repo.task_commit("alpha/x.txt", "x\n", "touch alpha")
        clone = forge_clone(self.repo, self.push())
        git(clone, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")

        out = self.live_check(clone)

        self.assertTrue(self.ran("alpha"), out)
        self.assertFalse(self.ran("beta"), out)


if __name__ == "__main__":
    unittest.main()
