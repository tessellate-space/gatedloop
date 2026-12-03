"""The shipped `preserve-oracle` adoption item, end to end through `gates
adoption status` (openspec change `preserve-oracle`, design D7).

From 0.14.0 a project that declares `loop.task-oracle` is asked whether its
planner should tag refactor tasks `[oracle: <gate> preserve]`. "Yes" names
the clause the `rules.tasks` line (or the rules-doc rule) gains and how it
differs from the forms the project already uses; the item says the modifier
needs 0.14.0 or later and a new session. A project that never tags, or an
install before 0.14.0, is not asked.

Stdlib only, per `zero-dep-shim`. Every project is a throwaway git repo,
driven by a copy of the shim beside the shipped catalogue
(`test_adoption_test_rewrites.installed`).

Run with:  python3 -m unittest discover -s tests
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _usage_fixture import GATES_SHIM, REPO, env  # noqa: E402
from test_adoption_test_rewrites import BASE, TAGGING, _listed, _rule_line, installed  # noqa: E402

ITEM = "preserve-oracle"
SINCE = "0.14.0"
TEMPLATE_RULES = REPO / "templates" / "rules-doc.template.md"
CLAUSE_START = "`[oracle: <gate> preserve]`"


def _item():
    items = json.loads((REPO / "adoption" / "catalog.json").read_text())["items"]
    return next(i for i in items if i["id"] == ITEM)


def _clause(path):
    """The preserve clause of the `task-oracle-tags` rule line: from its tag to
    the close of the parenthesis it sits in."""
    line = _rule_line(path)
    start = line.index(CLAUSE_START)
    return line[start:line.index(")", start)]


class TestTheDetector(unittest.TestCase):
    """Regressions guarded: a tagging project never told about the modifier,
    a project that never tags asked about it, and an older install offered a
    tag its shim refuses."""

    def test_the_item_is_decision_only_and_applies_when_tagging(self):
        item = _item()
        self.assertEqual(item["since"], SINCE)
        self.assertEqual(item["detector"], {"kind": "decision-only"})
        self.assertEqual(item["applies_when"], {"kind": "manifest-key", "key": "loop.task-oracle"})

    def test_listed_for_a_tagging_project(self):
        with installed(SINCE, TAGGING) as (plugin, project):
            self.assertIn(ITEM, _listed(plugin, project))

    def test_not_listed_before_its_version(self):
        with installed("0.13.0", TAGGING) as (plugin, project):
            self.assertNotIn(ITEM, _listed(plugin, project))

    def test_not_listed_for_a_project_that_never_tags(self):
        with installed(SINCE, BASE) as (plugin, project):
            self.assertNotIn(ITEM, _listed(plugin, project))


class TestTheAnswer(unittest.TestCase):
    """Regressions guarded: a "yes" with nothing to paste, the clause drifting
    from the line the template and this repo carry, a reader left unsure how
    `preserve` differs from `characterization` and red-first, and an adopter
    on an older install adopting a tag their shim refuses."""

    def test_yes_names_the_preserve_clause_and_no_rewrites(self):
        item = _item()
        detail = item["action"]["detail"]
        self.assertEqual(item["action"]["kind"], "confirm")
        self.assertIn(_clause(TEMPLATE_RULES), detail)
        self.assertNotIn("rewrites:", detail)
        self.assertEqual(item["options"][0]["answer"], "adopted")
        self.assertIn("declined", [o["answer"] for o in item["options"]])

    def test_the_detail_says_how_preserve_differs(self):
        text = _item()["what"] + "\n" + _item()["action"]["detail"]
        for wanted in ("second-word modifier", "characterization", "red-first", "relaxed"):
            self.assertIn(wanted, text)

    def test_the_item_names_its_version_and_a_new_session(self):
        text = _item()["what"] + "\n" + _item()["action"]["detail"]
        self.assertIn(SINCE, text)
        self.assertIn("restart", text.lower())

    def test_this_repo_and_the_template_carry_the_same_clause(self):
        self.assertEqual(_clause(REPO / "docs" / "conventions.md"), _clause(TEMPLATE_RULES))

    def test_this_repo_still_validates(self):
        r = subprocess.run([sys.executable, str(GATES_SHIM), "validate"], cwd=REPO,
                           capture_output=True, text=True, env=env(), timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
