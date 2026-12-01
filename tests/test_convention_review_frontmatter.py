"""The shipped `agents/convention-review.md` frontmatter (change
`review-provenance`, task 3.2).

The reviewer judges the diff against the rules `gates rules` names, not
against the project's `CLAUDE.md`, and its description says what enforces
its read-only claim. Reads the shipped file; no model runs.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import unittest
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent / "agents" / "convention-review.md"

ENFORCED_CLAUSE = (
    "Read-only, enforced by `hooks/gate-reviewer-bash.sh`, which allows it only "
    "`git diff`, `git show`, `git log`, `git status`, `gates rules` and `gates tests show`;"
)


def _frontmatter() -> dict:
    lines = AGENT.read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError("agents/convention-review.md has no frontmatter")
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        key, sep, value = line.partition(":")
        if sep:
            out[key.strip()] = value.strip()
    raise AssertionError("the frontmatter is never closed")


class ConventionReviewFrontmatterTest(unittest.TestCase):
    def test_the_reviewer_starts_without_the_projects_memory_files(self):
        # Fails if the key is absent or not true: the reviewer would then read
        # the author's CLAUDE.md lore, the blind spot a fresh reviewer exists to avoid.
        self.assertEqual(_frontmatter().get("omitClaudeMd"), "true")

    def test_the_description_names_what_enforces_read_only(self):
        # Fails if the description still claims an unenforced "Read-only;" or
        # does not list the allowed set the hook enforces.
        description = _frontmatter()["description"]
        self.assertIn(ENFORCED_CLAUSE, description)
        self.assertNotIn("Read-only;", description)

    def test_the_agent_still_declares_its_name_and_tools(self):
        # Fails if the edit drops the identity the hooks match on or the
        # tools the reviewer needs (Bash is narrowed by the hook, not removed).
        fm = _frontmatter()
        self.assertEqual(fm.get("name"), "convention-review")
        self.assertIn("Bash", fm.get("tools", ""))


if __name__ == "__main__":
    unittest.main()
