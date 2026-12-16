"""No test starts a real OpenSpec `init` or `update` against the developer's
home (openspec-2-compat D8): OpenSpec 2.1+ writes `~/.agents/skills` and
`~/.claude/skills`. Every `tests/*.py` that spells such an argv passes
`openspec_env(`, from `tests/_openspec_home.py`.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _openspec_home import openspec_env  # noqa: E402

# Built from pieces so this file does not contain the needles it scans for.
NEEDLES = ('"openspec", ' + '"init"', '"openspec", ' + '"update"')
SAFE = "openspec_env" + "("


def offenders() -> list[str]:
    out = []
    for path in sorted(TESTS.glob("*.py")):
        text = path.read_text()
        if any(n in text for n in NEEDLES) and SAFE not in text:
            out.append(path.name)
    return out


class OpenspecHomeIsolation(unittest.TestCase):
    def test_every_module_that_runs_openspec_init_or_update_passes_a_temporary_home(self):
        bad = offenders()
        self.assertEqual(bad, [], "these modules start `openspec init`/`update` without "
                                  "`openspec_env(`: " + ", ".join(bad))

    def test_the_session_brief_tests_pass_a_temporary_home(self):
        text = (TESTS / "test_session_brief.py").read_text()
        self.assertIn(NEEDLES[0], text)
        self.assertIn(SAFE, text)


class OpenspecEnv(unittest.TestCase):
    def test_it_points_home_and_xdg_at_a_temporary_directory_and_creates_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("CLAUDE_CONFIG_DIR")
            os.environ["CLAUDE_CONFIG_DIR"] = "/somewhere"
            try:
                env = openspec_env(Path(tmp))
            finally:
                if old is None:
                    os.environ.pop("CLAUDE_CONFIG_DIR")
                else:
                    os.environ["CLAUDE_CONFIG_DIR"] = old
            home = Path(tmp) / "home"
            self.assertEqual(env["HOME"], str(home))
            self.assertEqual(env["XDG_CONFIG_HOME"], str(home / ".config"))
            self.assertEqual(env["XDG_DATA_HOME"], str(home / ".local" / "share"))
            self.assertNotIn("CLAUDE_CONFIG_DIR", env)
            self.assertEqual(env["OPEN_SPEC_INTERACTIVE"], "0")
            for d in (home, home / ".config", home / ".local" / "share"):
                self.assertTrue(d.is_dir(), d)

    def test_it_leaves_the_running_environment_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = dict(os.environ)
            openspec_env(Path(tmp))
            self.assertEqual(dict(os.environ), before)


if __name__ == "__main__":
    unittest.main()
