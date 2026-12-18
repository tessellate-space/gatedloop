"""The doctor's `openspec-skills` row (openspec-2-compat D3), and the reworded
`openspec-version` warning. `doctor_checks` is pure, so each case hands it a
hand-built resolver object.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

STEPS = [
    ("explore", "openspec-explore"),
    ("propose", "openspec-propose"),
    ("apply", "openspec-apply-change"),
    ("sync", "openspec-sync-specs"),
    ("archive", "openspec-archive-change"),
]
INIT = "openspec init --tools claude --scope project"
LEGACY = (".claude/commands/opsx/ is from OpenSpec 1.x; `openspec init` or `openspec update` "
          "on this CLI deletes it, and gatedloop no longer needs it.")


def load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_doctor_skills", str(GATES_SHIM))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def resolved(via="project-skill", **overrides) -> dict:
    """A resolver object with every step `ok` by `via`, `overrides` mapping a
    step to its own `via`, or to a dict replacing the step entry."""
    steps = {}
    for step, skill in STEPS:
        v = overrides.get(step, via)
        if isinstance(v, dict):
            steps[step] = v
            continue
        invoke = f"/opsx:{step}" if v == "command" else f"/{skill}"
        steps[step] = {"state": "ok", "via": v, "skill": skill, "invoke": invoke,
                       "path": f"/r/.claude/skills/{skill}/SKILL.md"}
    return {"cli": "2.4.1", "init": INIT, "legacy_commands": False, "steps": steps}


def missing(step: str) -> dict:
    return {"state": "missing", "via": None, "skill": dict(STEPS)[step], "invoke": None, "path": None}


def unlinked(step: str, path: str) -> dict:
    return {"state": "unlinked", "via": None, "skill": dict(STEPS)[step], "invoke": None, "path": path}


class OpenspecSkillsRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shim = load_shim()

    def rows(self, installed="2.4.1", **kw):
        return self.shim.doctor_checks(installed, 1, "/p", **kw)

    def row(self, steps, installed="2.4.1"):
        found = [r for r in self.rows(installed, openspec_steps=steps) if r[1] == "openspec-skills"]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def test_all_five_by_project_skill_is_ok(self):
        level, title, detail = self.row(resolved("project-skill"))
        self.assertEqual(level, "ok")
        self.assertEqual(detail, "all five authoring steps resolve (project skills)")

    def test_all_five_by_personal_skill_is_ok(self):
        level, _t, detail = self.row(resolved("personal-skill"))
        self.assertEqual(level, "ok")
        self.assertEqual(detail, "all five authoring steps resolve (personal skills)")

    def test_all_five_by_command_is_ok(self):
        level, _t, detail = self.row(resolved("command"), installed="1.16.0")
        self.assertEqual(level, "ok")
        self.assertEqual(detail, "all five authoring steps resolve (/opsx: commands)")

    def test_mixed_vias_are_joined_distinct_in_step_order(self):
        steps = resolved("project-skill", explore="personal-skill", sync="command")
        _l, _t, detail = self.row(steps)
        self.assertEqual(detail, "all five authoring steps resolve "
                                 "(personal skills, project skills, /opsx: commands)")

    def test_one_missing_step_warns_naming_the_step_and_the_init_line(self):
        steps = resolved()
        steps["steps"]["propose"] = missing("propose")
        level, _t, detail = self.row(steps)
        self.assertEqual(level, "warn")
        self.assertEqual(detail, "OpenSpec's authoring steps do not all resolve: "
                                 f"propose is missing (run `{INIT}`)")

    def test_one_unlinked_step_warns_naming_the_path_and_both_remedies(self):
        steps = resolved()
        steps["steps"]["sync"] = unlinked("sync", "/h/.agents/skills/openspec-sync-specs/SKILL.md")
        level, _t, detail = self.row(steps)
        self.assertEqual(level, "warn")
        self.assertEqual(
            detail,
            "OpenSpec's authoring steps do not all resolve: sync is installed at "
            "/h/.agents/skills/openspec-sync-specs/SKILL.md but not linked for Claude Code "
            f"(run `{INIT}` or `openspec update`)")

    def test_several_failing_steps_are_joined_with_semicolons_in_step_order(self):
        steps = resolved()
        steps["steps"]["explore"] = missing("explore")
        steps["steps"]["archive"] = unlinked("archive", "/p/.agents/skills/a/SKILL.md")
        _l, _t, detail = self.row(steps)
        self.assertEqual(
            detail,
            "OpenSpec's authoring steps do not all resolve: "
            f"explore is missing (run `{INIT}`); "
            "archive is installed at /p/.agents/skills/a/SKILL.md but not linked for Claude Code "
            f"(run `{INIT}` or `openspec update`)")

    def test_the_init_line_in_the_remedy_is_the_resolvers(self):
        steps = resolved()
        steps["init"] = "openspec init --tools claude"
        steps["steps"]["apply"] = missing("apply")
        self.assertIn("(run `openspec init --tools claude`)", self.row(steps)[2])

    def test_the_legacy_commands_sentence_is_added_for_a_2x_cli(self):
        steps = resolved()
        steps["legacy_commands"] = True
        steps["steps"]["apply"] = missing("apply")
        level, _t, detail = self.row(steps, installed="2.4.1")
        self.assertEqual(level, "warn")
        self.assertTrue(detail.endswith(" " + LEGACY), detail)

    def test_the_legacy_commands_sentence_is_added_on_an_ok_row(self):
        steps = resolved()
        steps["legacy_commands"] = True
        level, _t, detail = self.row(steps, installed="2.4.1")
        self.assertEqual(level, "ok")
        self.assertEqual(detail, "all five authoring steps resolve (project skills) " + LEGACY)

    def test_the_legacy_commands_sentence_starts_at_2_0_0(self):
        steps = resolved()
        steps["legacy_commands"] = True
        self.assertIn(LEGACY, self.row(steps, installed="2.0.0")[2])

    def test_the_legacy_commands_sentence_is_absent_for_a_1x_cli(self):
        steps = resolved()
        steps["legacy_commands"] = True
        self.assertNotIn("1.x", self.row(steps, installed="1.16.0")[2])

    def test_the_legacy_commands_sentence_is_absent_when_there_are_none(self):
        self.assertNotIn(".claude/commands/opsx/", self.row(resolved(), installed="2.4.1")[2])

    def test_the_row_sits_directly_after_the_openspec_version_row(self):
        rows = self.rows(openspec_steps=resolved())
        titles = [r[1] for r in rows]
        self.assertEqual(titles[titles.index("openspec-version") + 1], "openspec-skills")

    def test_the_row_is_omitted_when_the_parameter_is_not_given(self):
        self.assertNotIn("openspec-skills", [r[1] for r in self.rows()])

    def test_the_version_warning_says_untested_not_pre_1_0(self):
        rows = [r for r in self.rows("9.9.9") if r[1] == "openspec-version"]
        self.assertEqual(len(rows), 1)
        level, _t, detail = rows[0]
        self.assertEqual(level, "warn")
        self.assertIn("Versions outside the range are untested; this is a heads-up, not a failure. "
                      "The openspec-skills row checks that the authoring steps resolve.", detail)
        self.assertNotIn("pre-1.0", detail)
        self.assertNotIn("can drift", detail)

    def test_the_source_no_longer_calls_the_cli_pre_1_0(self):
        self.assertNotIn("pre-1.0", GATES_SHIM.read_text())

    def test_every_row_is_ok_or_warn(self):
        for steps in (resolved(), {**resolved(), "steps": {**resolved()["steps"],
                                                           "sync": missing("sync")}}):
            for level, title, detail in self.rows(openspec_steps=steps):
                self.assertIn(level, ("ok", "warn"), title)


if __name__ == "__main__":
    unittest.main()
