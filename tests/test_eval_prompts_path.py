"""scripts/eval-prompts: `run_path(git_dir, host_path=None)` gives the runs a `git` script
(eval-reliability D3), and the wrapper writes it where `GATEDLOOP_EVAL_PATH_DIR` points.

`run_path` is exercised directly, on the script loaded with `SourceFileLoader`, against
temporary directories holding fake `git`s; the one wrapper run goes through the shared fake
`claude` in tests/_eval_fixture.py. No model is reached and the checkout's own
`.gatedloop/out/eval-path` is never written.
"""
import importlib.machinery
import importlib.util
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from _eval_fixture import ROOT, SCRIPT, EvalWrapperCase, case

USR_BIN_GIT = Path("/usr/bin/git")
MARKER = "fake-git-was-run"
REFUSAL = "resolves a different `claude`"


def load_script():
    """A fresh copy of the wrapper as a module, so a test may rebind its globals."""
    loader = importlib.machinery.SourceFileLoader("eval_prompts_under_test", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def write_fake_git(directory):
    directory.mkdir(parents=True, exist_ok=True)
    git = directory / "git"
    git.write_text(f"#!/bin/sh\necho {MARKER}\n")
    git.chmod(0o755)
    return git


def entries(path):
    return [os.path.realpath(p) for p in path.split(os.pathsep)]


class RunPathTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = load_script()
        self.git_dir = self.tmp / "eval-path"

    def run_script(self):
        return subprocess.run([str(self.git_dir / "git")], capture_output=True, text=True,
                              timeout=30)

    def test_a_git_outside_usr_bin_gets_a_script_alone_in_git_dir(self):
        # fails if the runs get a symlink (the sandbox's lookup cannot stat through it), a
        # stale entry survives in git_dir, /usr/bin's git is taken because it is listed
        # first, or git_dir is not second on the PATH after this checkout's bin/
        fakebin = self.tmp / "fakebin"
        write_fake_git(fakebin)
        self.git_dir.mkdir()
        (self.git_dir / "stale").write_text("left by an earlier run\n")
        host = os.pathsep.join(["/usr/bin", str(fakebin), "/bin"])
        path = self.mod.run_path(self.git_dir, host_path=host)
        script = self.git_dir / "git"
        self.assertTrue(script.is_file() and not script.is_symlink(), script)
        self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o755)
        self.assertEqual(os.listdir(self.git_dir), ["git"])
        self.assertIn(MARKER, self.run_script().stdout)
        self.assertEqual(entries(path)[:2],
                         [os.path.realpath(ROOT / "bin"), os.path.realpath(self.git_dir)])
        self.assertEqual(entries(path)[2:], entries(host))

    def test_a_host_whose_only_git_is_in_usr_bin_gets_no_script(self):
        # fails if /usr/bin's git (the macOS shim) is wrapped, or a git_dir is still put
        # on the PATH when there is nothing to put in it
        empty = self.tmp / "empty"
        empty.mkdir()
        host = os.pathsep.join([str(empty), "/usr/bin"])
        path = self.mod.run_path(self.git_dir, host_path=host)
        self.assertFalse(self.git_dir.exists())
        self.assertEqual(entries(path), [os.path.realpath(ROOT / "bin"), *entries(host)])

    def test_a_checkout_bin_holding_another_claude_is_refused(self):
        # fails if the guard is dropped, so the runs' PATH can lead with a second claude
        checkout = self.tmp / "checkout"
        claude = checkout / "bin" / "claude"
        claude.parent.mkdir(parents=True)
        claude.write_text("#!/bin/sh\nexit 0\n")
        claude.chmod(0o755)
        hostbin = self.tmp / "hostbin"
        hostbin.mkdir()
        host_claude = hostbin / "claude"
        host_claude.write_text("#!/bin/sh\nexit 0\n")
        host_claude.chmod(0o755)
        self.mod.ROOT = checkout
        with self.assertRaises(SystemExit) as raised:
            self.mod.run_path(self.git_dir, host_path=str(hostbin))
        self.assertIn(REFUSAL, str(raised.exception.code))

    @unittest.skipUnless(USR_BIN_GIT.exists(), "no /usr/bin/git on this host")
    def test_a_directory_linking_to_usr_bin_is_skipped(self):
        # fails if the entry is compared unresolved, so a /bin -> /usr/bin link hands the
        # runs the shim
        link = self.tmp / "linked-usr-bin"
        link.symlink_to("/usr/bin")
        fakebin = self.tmp / "fakebin"
        write_fake_git(fakebin)
        self.mod.run_path(self.git_dir, host_path=os.pathsep.join([str(link), str(fakebin)]))
        self.assertIn(MARKER, self.run_script().stdout)

    @unittest.skipUnless(USR_BIN_GIT.exists(), "no /usr/bin/git on this host")
    def test_a_git_that_links_to_usr_bin_git_is_picked_by_its_own_path(self):
        # fails if the git itself is resolved, so a /usr/local/bin/git -> /usr/bin/git is
        # skipped or the script execs the resolved /usr/bin/git
        linkbin = self.tmp / "linkbin"
        linkbin.mkdir()
        (linkbin / "git").symlink_to(USR_BIN_GIT)
        path = self.mod.run_path(self.git_dir, host_path=str(linkbin))
        script = self.git_dir / "git"
        self.assertTrue(script.is_file() and not script.is_symlink(), script)
        self.assertIn(str(linkbin / "git"), script.read_text())
        self.assertEqual(entries(path)[1], os.path.realpath(self.git_dir))

    def test_the_default_git_dir_is_outside_evals(self):
        # fails if the script's home moves back under evals/, which a run cannot read
        out = (self.mod.ROOT / ".gatedloop" / "out").resolve()
        default = Path(self.mod.EVAL_PATH_DIR).resolve()
        self.assertTrue(default.is_relative_to(out), default)
        self.assertFalse(default.is_relative_to((self.mod.ROOT / "evals").resolve()), default)


def snapshot(directory):
    """Entry names and mtimes of `directory`, or None when it does not exist."""
    if not directory.exists():
        return None
    return (directory.stat().st_mtime_ns,
            sorted((p.name, p.lstat().st_mtime_ns) for p in directory.iterdir()))


class WrapperEvalPathTest(EvalWrapperCase):
    def test_the_override_receives_the_script_and_the_checkout_is_untouched(self):
        # fails if main ignores GATEDLOOP_EVAL_PATH_DIR, so a test (or two parallel ones)
        # writes into the checkout's .gatedloop/out/eval-path
        write_fake_git(self.bindir)
        checkout_dir = ROOT / ".gatedloop" / "out" / "eval-path"
        before = snapshot(checkout_dir)
        proc = self.run_wrapper(cases=[case("a", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        script = self.eval_path_dir / "git"
        self.assertTrue(script.is_file() and not script.is_symlink(), script)
        ran = subprocess.run([str(script)], capture_output=True, text=True, timeout=30)
        self.assertIn(MARKER, ran.stdout)
        self.assertEqual(snapshot(checkout_dir), before)


if __name__ == "__main__":
    unittest.main()
