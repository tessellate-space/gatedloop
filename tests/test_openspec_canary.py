"""The weekly `openspec-latest` canary opens one issue when it fails and closes
it when it passes again (openspec-2-compat D5). The workflow is read as text.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEXT = (REPO / ".github" / "workflows" / "openspec-latest.yml").read_text()


def step_with(condition: str) -> str:
    """The text of the step whose `if:` is `condition`: from its `- name:` line
    to the next step or the end of the file."""
    marker = f"if: {condition}"
    assert marker in TEXT, f"no step has `{marker}`"
    head = TEXT.index(marker)
    start = TEXT.rfind("\n      - ", 0, head) + 1
    nxt = TEXT.find("\n      - ", head)
    return TEXT[start:] if nxt == -1 else TEXT[start:nxt]


class Canary(unittest.TestCase):
    def test_issues_write_is_granted_and_contents_stay_read(self):
        perms = TEXT[TEXT.index("permissions:"):TEXT.index("jobs:")]
        self.assertIn("issues: write", perms)
        self.assertIn("contents: read", perms)

    def test_the_job_sets_gh_token(self):
        self.assertIn("GH_TOKEN: ${{ github.token }}", TEXT)

    def test_the_version_step_writes_its_output(self):
        self.assertIn("id: version", TEXT)
        self.assertIn('echo "version=$(openspec --version)" >> "$GITHUB_OUTPUT"', TEXT)

    def test_a_failure_step_looks_up_comments_and_creates(self):
        step = step_with("failure()")
        self.assertIn("gh issue list --label openspec-canary --state open", step)
        self.assertIn("gh issue create", step)
        create = step[step.index("gh issue create"):]
        self.assertIn("--label openspec-canary", create)
        self.assertIn("gh issue comment", step)
        self.assertIn("openspec-latest is failing", step)
        self.assertIn("steps.version.outputs.version", step)
        self.assertIn("github.run_id", step)

    def test_the_failure_step_creates_the_label_with_force(self):
        step = step_with("failure()")
        self.assertIn("gh label create openspec-canary", step)
        self.assertIn("--force", step)

    def test_a_success_step_closes_the_issue(self):
        step = step_with("success()")
        self.assertIn("gh issue list --label openspec-canary --state open", step)
        self.assertIn("gh issue close", step)
        self.assertIn("Passing again on OpenSpec", step)
        self.assertNotIn("gh issue create", step)

    def test_the_two_steps_are_the_last_two(self):
        self.assertLess(TEXT.index("./bin/gates run ci"), TEXT.index("if: failure()"))
        self.assertLess(TEXT.index("if: failure()"), TEXT.index("if: success()"))

    def test_it_still_installs_the_latest_openspec(self):
        self.assertIn("@fission-ai/openspec@latest", TEXT)

    def test_the_header_describes_the_issue_not_a_red_run(self):
        self.assertNotIn("a failure shows as a red scheduled run", TEXT)
        self.assertRegex(TEXT, r"opens or updates one issue labelled `openspec-canary`")

    def test_it_stays_unrequired_and_publishes_no_status(self):
        self.assertNotIn("marker publish", TEXT)


if __name__ == "__main__":
    unittest.main()
