"""Shared fixtures for the python-floor tests: a real interpreter below the
floor (when this machine has one), and a directory holding this interpreter
under the floor's versioned name.

An old interpreter is looked for, never faked, where the test needs one that
really parses and runs a file (the tasks' section note): `/usr/bin/python3`,
then `python3.9` to `python3.14` on PATH. A test that needs one and finds none
is skipped with the reason.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple, Optional

_PROBE = "import sys; print('%d.%d.%d' % sys.version_info[:3]); print(sys.executable)"


class OldPython(NamedTuple):
    path: str        # what the test runs
    version: str     # "X.Y.Z"
    executable: str  # its own sys.executable, which a message names


def old_interpreter(floor) -> Optional[OldPython]:
    """The first interpreter below `floor` ((major, minor)) found at
    `/usr/bin/python3`, then as `python3.9` to `python3.14` on PATH; None
    when there is none."""
    candidates = ["/usr/bin/python3"]
    candidates += [shutil.which(f"python3.{n}") for n in range(9, 15)]
    seen = set()
    for path in candidates:
        if not path or path in seen or not os.access(path, os.X_OK):
            continue
        seen.add(path)
        try:
            r = subprocess.run([path, "-c", _PROBE], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        lines = r.stdout.splitlines()
        if r.returncode != 0 or len(lines) < 2:
            continue
        version = lines[0].strip()
        try:
            key = tuple(int(p) for p in version.split("."))
        except ValueError:
            continue
        if key[:2] < tuple(floor):
            return OldPython(path, version, lines[1].strip())
    return None


NO_OLD_INTERPRETER = ("no interpreter below the floor here (/usr/bin/python3, python3.9 "
                      "to python3.14 on PATH)")


def floor_interpreter_dir(parent, floor) -> str:
    """A directory under `parent` holding only `python3.<floor minor>`, a link
    to this interpreter, so a PATH built from it finds the floor's versioned
    name and nothing else."""
    d = Path(parent) / "floor-bin"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"python{floor[0]}.{floor[1]}").symlink_to(sys.executable)
    return str(d)


def below_floor(floor) -> bool:
    return sys.version_info[:2] < tuple(floor)
