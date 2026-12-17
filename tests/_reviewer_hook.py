"""Shared driver for the reviewer Bash hook tests (change `harden-review-locks`, D7).

Stdlib only. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "gate-reviewer-bash.sh"


def call(command, cwd, agent_type="convention-review") -> subprocess.CompletedProcess:
    """Run the reviewer hook on one Bash `command`, as the host sends it."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["CLAUDE_PLUGIN_ROOT"] = str(REPO)
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "agent_type": agent_type,
        "cwd": str(cwd),
        "tool_input": {"command": command},
    }
    return subprocess.run(["bash", str(HOOK)], input=json.dumps(payload), env=env,
                          capture_output=True, text=True)
