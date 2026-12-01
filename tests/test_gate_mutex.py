"""Cross-worktree gate mutex (design D6 of `worktree-native-loop`, task 6.2).

A gate named in `concurrency.serialize` acquires an exclusive `fcntl.flock`
on `<git-common-dir>/gatedloop/locks/<gate>.lock` for the duration of the
gate COMMAND only -- marker writes and ledger rows happen outside it. An
undeclared gate never locks at all, identical to today. A lane waiting on
the lock prints a periodic notice naming the holder, never hangs silently.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

MANIFEST_NO_LOCK = 'gatesVersion: 1\ngates:\n  ci: "true"\n'
MANIFEST_SERIALIZED_CI = (
    'gatesVersion: 1\n'
    'gates:\n  ci: "true"\n'
    'concurrency:\n  serialize:\n    - ci\n'
)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _init_repo(root: Path, manifest: str) -> None:
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / ".gates.yaml").write_text(manifest)
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "init")


def _run_gates(root, *args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(GATES_SHIM), *args], cwd=root, capture_output=True, text=True,
    )


def _spawn_gates(root, *args) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, str(GATES_SHIM), *args], cwd=root,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def _lock_path(root: Path, gate: str) -> Path:
    return root / ".git" / "gatedloop" / "locks" / f"{gate}.lock"


def _wait_until(predicate, what, timeout=60):
    """Poll `predicate` until true; fail with a message naming `what` never happened."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError(f"timed out after {timeout}s waiting for {what}")


def _read(path: Path) -> str:
    try:
        return path.read_text()
    except FileNotFoundError:
        return ""


def _spawn_gates_err_to_file(root, err_path, *args) -> subprocess.Popen:
    with open(err_path, "w") as err:
        return subprocess.Popen(
            [sys.executable, str(GATES_SHIM), *args], cwd=root,
            stdout=subprocess.DEVNULL, stderr=err, text=True,
        )


def _blocking_ci_manifest(order: Path, release: Path) -> str:
    return (
        'gatesVersion: 1\n'
        f'gates:\n  ci: "echo start >> {order} && while [ ! -e {release} ]; do sleep 0.05; done && echo end >> {order}"\n'
        'concurrency:\n  serialize:\n    - ci\n'
    )


class TestUndeclaredGateNeverLocks(unittest.TestCase):
    def test_no_lock_file_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root, MANIFEST_NO_LOCK)
            r = _run_gates(root, "run", "ci")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(_lock_path(root, "ci").exists())


class TestDeclaredGateLocks(unittest.TestCase):
    def test_lock_file_is_created_under_the_common_git_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo(root, MANIFEST_SERIALIZED_CI)
            r = _run_gates(root, "run", "ci")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(_lock_path(root, "ci").exists())

    def test_lock_scoped_to_the_named_gate_only(self):
        """A gate NOT in the declared list never locks, even when another
        gate is declared serialized in the same manifest."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = (
                'gatesVersion: 1\n'
                'gates:\n  ci: "true"\n  unit: "true"\n'
                'concurrency:\n  serialize:\n    - ci\n'
            )
            _init_repo(root, manifest)
            r = _run_gates(root, "run", "unit")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(_lock_path(root, "unit").exists())


class TestTwoProcessContention(unittest.TestCase):
    def test_second_process_waits_then_runs_serialized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            order = root / "order.txt"
            release = root / "release"
            err2_path = root / "p2.err"
            _init_repo(root, _blocking_ci_manifest(order, release))

            procs = []
            try:
                p1 = _spawn_gates(root, "run", "ci")
                procs.append(p1)
                # `start` is written only while p1 holds the lock.
                _wait_until(lambda: "start" in _read(order).split(), "p1 to start its gate command")
                p2 = _spawn_gates_err_to_file(root, err2_path, "run", "ci")
                procs.append(p2)
                _wait_until(
                    lambda: "waiting for gate 'ci'" in _read(err2_path),
                    "p2 to print the waiting notice",
                )
                release.write_text("go\n")

                out1, err1 = p1.communicate(timeout=60)
                p2.wait(timeout=60)
                err2 = _read(err2_path)

                self.assertEqual(p1.returncode, 0, err1)
                self.assertEqual(p2.returncode, 0, err2)
                # p2 must have printed the waiting notice naming the holder.
                self.assertIn("waiting for gate 'ci'", err2)
                self.assertIn("held by pid", err2)

                # Serialized, not interleaved: start/end pairs never overlap.
                lines = order.read_text().splitlines()
                self.assertEqual(lines, ["start", "end", "start", "end"])
            finally:
                for p in procs:
                    if p.poll() is None:
                        p.kill()
                        p.wait()


class TestKilledHolderFreesTheLock(unittest.TestCase):
    """flock dies with the fd (task 6.3): a holder killed with SIGKILL --
    no chance to run any cleanup code -- must not wedge the lock for every
    later run. The OS itself releases the lock when the process's file
    descriptors close, which is the whole reason a flock (not a lockfile
    some process is trusted to remove) is the right primitive here."""

    def test_reacquired_promptly_after_kill_9(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # `ci` itself is instant -- the HOLDER script below acquires the
            # same lock directly and holds it until killed.
            _init_repo(root, MANIFEST_SERIALIZED_CI)
            ready = root / "holder.ready"

            holder_script = (
                "import importlib.machinery, importlib.util, time\n"
                f"loader = importlib.machinery.SourceFileLoader('g', {str(GATES_SHIM)!r})\n"
                "spec = importlib.util.spec_from_loader(loader.name, loader)\n"
                "g = importlib.util.module_from_spec(spec)\n"
                "loader.exec_module(g)\n"
                f"root = g.Path({str(root)!r})\n"
                "m = g._load(root / '.gates.yaml')\n"
                "with g._gate_lock(root, m, 'ci'):\n"
                f"    g.Path({str(ready)!r}).write_text('ready')\n"
                "    time.sleep(300)\n"
            )
            holder = subprocess.Popen(
                [sys.executable, "-c", holder_script], cwd=root,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                # `ready` is written only inside the lock, so it is held now.
                _wait_until(ready.exists, "the holder to take the lock")
                self.assertTrue(_lock_path(root, "ci").exists())
                holder.kill()  # SIGKILL -- no cleanup code runs
                holder.wait(timeout=60)

                r = subprocess.run(
                    [sys.executable, str(GATES_SHIM), "run", "ci"], cwd=root,
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(r.returncode, 0, r.stderr)
                # A freed lock is taken on the first attempt, so no waiting
                # notice is printed; a still-held lock prints it on the first
                # failed attempt. That proves the OS freed it with the killed
                # process's file descriptors, not from any cooperative cleanup.
                self.assertNotIn("waiting for gate 'ci'", r.stderr)
            finally:
                if holder.poll() is None:
                    holder.kill()
                    holder.wait()


if __name__ == "__main__":
    unittest.main()
