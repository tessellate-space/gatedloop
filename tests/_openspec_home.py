"""A temporary home for every test that starts a real OpenSpec `init` or
`update` (openspec-2-compat D8).

OpenSpec 2.1 and later install their skills into the user's home
(`~/.agents/skills`, linked into `~/.claude/skills`). A test that runs them
with the developer's own `HOME` writes there on every run, so each such test
passes `openspec_env(tmp)` to the subprocess, and to the hook it checks, so a
global install lands in, and is read from, the temporary home.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import os
from pathlib import Path


def openspec_env(tmp: Path) -> dict:
    """A copy of `os.environ` with `HOME`, `XDG_CONFIG_HOME` and `XDG_DATA_HOME`
    under `<tmp>/home`, `CLAUDE_CONFIG_DIR` removed and `OPEN_SPEC_INTERACTIVE=0`.
    Creates `<tmp>/home`, `<tmp>/home/.config` and `<tmp>/home/.local/share`."""
    home = Path(tmp) / "home"
    config = home / ".config"
    data = home / ".local" / "share"
    for d in (home, config, data):
        d.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("CLAUDE_CONFIG_DIR", None)
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(config), XDG_DATA_HOME=str(data),
               OPEN_SPEC_INTERACTIVE="0")
    return env
