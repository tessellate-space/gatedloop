"""The full tier's default round budget is 5 (openspec change
`plan-rounds-five`, design D2; task 1.1).

The `plan-preflight` requirement's "A stalled loop" scenario, end to end: a
real repository whose manifest does not set `rounds` (the fixture's
`MANIFEST`, no `loop` key) and whose plan's floor is the full tier (its spec
delta modifies a requirement), driven through `gates plan round` as the
planner drives it. Five rounds open, counted out of 5; the sixth stalls.

Stdlib only, per `zero-dep-shim`. Run with:
python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _preflight_fixture import CHANGE, MANIFEST, PreflightRepo  # noqa: E402

# A spec delta that modifies a requirement, which puts the plan's floor at
# the full tier (D2), so no `--tier` override and no classifier verdict is
# needed to open a full-tier round.
MODIFIED_SPEC = """\
# Spec Delta

## MODIFIED Requirements

### Requirement: Widgets widget

The system SHALL widget twice.

#### Scenario: Widgeting

- **WHEN** it widgets
- **THEN** it is widgeted twice
"""


class DefaultRoundBudgetTest(unittest.TestCase):
    def test_a_full_tier_loop_without_rounds_stalls_after_five(self):
        # Fails if the default budget is not 5: a budget of 3 says "of 3" and
        # stalls at round 4; a larger one opens a sixth round.
        with tempfile.TemporaryDirectory() as tmp:
            r = PreflightRepo(tmp, manifest=MANIFEST, specs={"widget": MODIFIED_SPEC})
            for n in range(1, 6):
                out = r.gates("plan", "round", CHANGE)
                self.assertEqual(out.returncode, 0, (n, out.stdout + out.stderr))
                self.assertIn(f"round {n} of 5", out.stdout)

            before = len(r.rows())
            sixth = r.gates("plan", "round", CHANGE)
            self.assertEqual(sixth.returncode, 1, sixth.stdout + sixth.stderr)
            self.assertIn("stalled", sixth.stderr)
            new = r.rows()[before:]
            self.assertEqual([(x["gate"], x["outcome"]) for x in new],
                             [("plan-round", "stalled")])

            status = r.gates("plan", "status", CHANGE, "--json")
            self.assertEqual(json.loads(status.stdout)["state"], "stalled", status.stderr)


if __name__ == "__main__":
    unittest.main()
