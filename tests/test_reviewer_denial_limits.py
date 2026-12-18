"""The reviewer hook's denial message names the limits it enforces."""

import unittest

from _reviewer_hook import REPO, call


class DenialLimits(unittest.TestCase):
    def test_message_names_the_new_limits(self):
        r = call("git commit -m x", REPO)
        self.assertEqual(r.returncode, 2)
        # golden phrase: the whole added clause
        self.assertIn(
            "no $ expansion except ${CLAUDE_PLUGIN_ROOT}/bin/gates, no {a,b} brace list, "
            "no . or .. component in the cd path",
            r.stderr,
        )


if __name__ == "__main__":
    unittest.main()
