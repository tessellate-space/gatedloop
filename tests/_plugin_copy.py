"""One way to lay a scratch plugin directory out: the shim and the parser it
bundles (openspec change `bundle-pyyaml`, design D7).

`bin/gates` finds its YAML parser at `<plugin root>/vendor/pyyaml/`, so a
fixture that copies the shim alone leaves it without one. Every fixture that
builds a scratch plugin calls `copy_shim`.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def copy_shim(plugin_root: Path) -> None:
    """Copy `bin/gates` to `<plugin_root>/bin/gates` and `vendor/` to
    `<plugin_root>/vendor/`, creating the directories."""
    plugin_root = Path(plugin_root)
    (plugin_root / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "bin" / "gates", plugin_root / "bin" / "gates")
    shutil.copytree(REPO / "vendor", plugin_root / "vendor",
                    ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
