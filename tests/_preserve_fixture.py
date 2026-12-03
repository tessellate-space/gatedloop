"""A change whose plan tags a refactor task `[oracle: <gate> preserve]`, for the
tests of change `preserve-oracle`.

`PreserveRepo` is `_merge_fixture.MergeRepo` (a real repository with a bare
`origin`, change `add-thing` planned and approved on `main`) whose project
holds a parser, its pre-existing tests and a Java check, and whose plan is:

- 1.1 `[oracle: unit]`: adds the widget and its authored test;
- 2.1 `[oracle: unit preserve]`: refactors the parser;
- 3.1 `[oracle: unit rewrites: ...]`: rewrites `src/checks/ParserCheck.java`
  (a path no name heuristic classes as a test, so only the change's ledger
  makes it one) and `tests/test_parser.py`.

The `unit` and `integration` gates read their exit status from the untracked
`.unit-rc`, so one repository records both a red run and a green one; `unit`
also declares a precondition that fails while `.no-env` exists. The helpers
walk the loop's own steps -- handoff, task start, place, the oracle run,
tick, commit -- so a test arranges a history as a lane writes it. No git hook
is installed: a plain commit here is a commit the commit hooks never saw.

`reference_shim` extracts the shim of a release tag from this repository's
own history, and fails loudly when the tag cannot be read: a comparison with
an earlier release is never skipped.

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import io
import json
import subprocess
import tarfile
from pathlib import Path

from _merge_fixture import CHANGE, LEDGER_REL, REPO, MergeRepo, clean_env, combined, git

REFERENCE_TAG = "v0.13.0"
HOLDING = f".gatedloop/authored/{CHANGE}"
TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"

_RC_COMMAND = "sh -c 'exit $(cat .unit-rc)'"


def manifest(extra: str = "", gates_extra: str = "") -> str:
    """`ci` always green; `unit` (with a precondition) and `integration`
    read `.unit-rc`; tags optional. `extra` is appended at the top level."""
    return (
        "gatesVersion: 1\n"
        "gates:\n"
        '  ci: "true"\n'
        "  unit:\n"
        f'    run: "{_RC_COMMAND}"\n'
        '    requires: "test ! -e .no-env"\n'
        f'  integration: "{_RC_COMMAND}"\n'
        + gates_extra
        + "loop:\n"
        "  task-oracle: optional\n"
        + extra
    )


ACCEPTANCE_FEATURES = 'acceptance:\n  match: "features/**/*.feature"\n'
ACCEPTANCE_BRACED = 'acceptance:\n  match: "{features,acceptance}/**/*.feature"\n'
# No `match`, and a key the block does not take: `gates validate` rejects it.
ACCEPTANCE_MALFORMED = 'acceptance:\n  pattern: "features/*.feature"\n'

# ---- the project ----------------------------------------------------------

PARSER_SRC = "def parse(text):\n    return text.split()\n"
PARSER_SRC_V2 = "def parse(text):\n    words = text.split()\n    return words\n"
PARSER_SRC_V3 = "def parse(text):\n    return [w for w in text.split()]\n"
PARSER_TEST = "from parser import parse\n\n\ndef test_words():\n    assert parse('a b') == ['a', 'b']\n"
PARSER_TEST_EDITED = PARSER_TEST.replace("'a b'", "'a  b'")
PARSER_TEST_V2 = PARSER_TEST + "\n\ndef test_empty():\n    assert parse('') == []\n"
CHECK_SRC = "class ParserCheck {}\n"
CHECK_SRC_EDITED = "class ParserCheck {\n}\n"
CHECK_SRC_V2 = "class ParserCheck {\n  void check() {}\n}\n"
WIDGET_SRC = "def widget():\n    return 1\n"
WIDGET_TEST = "def test_widget():\n    assert widget() == 1\n"
FEATURE = "Feature: login\n\n  Scenario: It works\n    Given a user\n"
FEATURE_EDITED = FEATURE + "    Then the user is in\n"

_API_LINES = [
    "def test_get():", "    assert get() == 1", "",
    "# one", "# two", "# three", "# four", "# five", "# six", "",
    "def test_put():", "    assert put() == 1",
]


def api_test(top: str | None = None, bottom: str | None = None) -> str:
    """`tests/test_api.py`, with its first assertion (`top`) or its last
    (`bottom`) replaced: two edits far enough apart for git to merge."""
    lines = list(_API_LINES)
    if top is not None:
        lines[1] = top
    if bottom is not None:
        lines[11] = bottom
    return "\n".join(lines) + "\n"


PROJECT = {
    "src/parser.py": PARSER_SRC,
    "tests/test_parser.py": PARSER_TEST,
    "tests/test_api.py": api_test(),
    "src/checks/ParserCheck.java": CHECK_SRC,
}

TASKS = """\
## 1. Widget

- [ ] 1.1 Add the widget in `src/widget.py` [oracle: unit]

## 2. Parser

- [ ] 2.1 Refactor the parser in `src/parser.py` [oracle: unit preserve]

## 3. Checks

- [ ] 3.1 Extend the parser check [oracle: unit rewrites: src/checks/ParserCheck.java, tests/test_parser.py]
"""

# The same plan before the modifier existed: 2.1 an ordinary red-first task.
TASKS_NO_PRESERVE = TASKS.replace("[oracle: unit preserve]", "[oracle: unit]")

# A task id -> {real path: content} (a `CHARACTERIZATION` key is the reason
# file), or a string: that task's NO-TESTS reason.
HELD = {
    "1.1": {"tests/test_widget.py": WIDGET_TEST},
    "2.1": "a refactor: every existing test stays as it is",
    "3.1": {"src/checks/ParserCheck.java": CHECK_SRC_V2, "tests/test_parser.py": PARSER_TEST_V2},
}


def reference_shim(dest: Path, tag: str = REFERENCE_TAG) -> Path:
    """`bin/gates` as `tag` shipped it, written under `dest`. Raises when the
    tag cannot be read: the comparison is required, never skipped."""
    r = subprocess.run(["git", "archive", "--format=tar", tag, "bin/gates"], cwd=REPO,
                       capture_output=True, env=clean_env())
    if r.returncode != 0:
        raise AssertionError(
            f"cannot read {tag} from {REPO} (a clone needs its tags; CI checks out with "
            f"fetch-depth: 0): {r.stderr.decode(errors='replace')}")
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        body = tar.extractfile("bin/gates").read()
    shim = Path(dest) / tag / "bin" / "gates"
    shim.parent.mkdir(parents=True, exist_ok=True)
    shim.write_bytes(body)
    return shim


class PreserveRepo(MergeRepo):
    """`MergeRepo` with the project and plan above approved on `main`, and the
    change branch cut (in a lane worktree unless `lane=False`)."""

    def __init__(self, tmp: Path, tasks: str = TASKS, manifest_extra: str = "",
                 files: dict | None = None, lane: bool = True,
                 manifest_text: str | None = None):
        super().__init__(Path(tmp), manifest=manifest_text if manifest_text is not None
                         else manifest(manifest_extra))
        p = self.primary
        self._exclude(p)
        for rel, text in (PROJECT if files is None else files).items():
            self._write(p, rel, text)
        self._write(p, TASKS_REL, tasks)
        self.approve_plan()
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "the project and the plan")
        git(p, "push", "-q", "origin", "HEAD:main")
        self.push_log.write_text("")
        self.start_change(lane=lane)
        self.unit_rc(1)

    # ---- files -------------------------------------------------------------

    @staticmethod
    def _write(root, rel: str, text: str | None) -> None:
        f = Path(root) / rel
        if text is None:
            f.unlink()
            return
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    @staticmethod
    def _exclude(root) -> None:
        exclude = Path(root) / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a") as f:
            f.write(".unit-rc\n.no-env\n")

    def write(self, rel: str, text: str | None, cwd=None) -> None:
        """Write `rel` in the lane (or `cwd`); None deletes it."""
        self._write(cwd or self.lane, rel, text)

    def unit_rc(self, rc: int, cwd=None) -> None:
        (Path(cwd or self.lane) / ".unit-rc").write_text(f"{rc}\n")

    # ---- the shim ----------------------------------------------------------

    def must(self, *args, cwd=None):
        r = self.gates(*args, cwd=cwd or self.lane)
        if r.returncode != 0:
            raise AssertionError(f"fixture `gates {' '.join(args)}` failed: {combined(r)}")
        return r

    def check(self, *extra, cwd=None):
        """`gates tests check` on the staged index: what both commit hooks run."""
        return self.gates("tests", "check", *extra, cwd=cwd or self.lane)

    def check_ref(self, ref: str = "HEAD", *extra, cwd=None):
        return self.gates("tests", "check", "--ref", ref, *extra, cwd=cwd or self.lane)

    # ---- authoring -----------------------------------------------------------

    def hold(self, held: dict | None = None, cwd=None) -> None:
        base = Path(cwd or self.lane) / HOLDING
        for task, files in (HELD if held is None else held).items():
            if isinstance(files, str):
                self._write(base, f"{task}/NO-TESTS", files + "\n")
                continue
            for rel, text in files.items():
                name = rel if rel == "CHARACTERIZATION" else f"{rel}.authored"
                self._write(base, f"{task}/{name}", text)

    def handoff(self, cwd=None):
        return self.gates("tests", "handoff", CHANGE, cwd=cwd or self.lane)

    def author(self, held: dict | None = None, commit: bool = True) -> None:
        """Hold every task's tests or reason and hand them off; commit the
        authoring unless told not to."""
        self.hold(held)
        r = self.handoff()
        if r.returncode != 0:
            raise AssertionError(f"fixture handoff failed: {combined(r)}")
        if commit:
            self.gated_commit(f"author tests: {CHANGE}")

    # ---- the loop's steps ----------------------------------------------------

    def gated_commit(self, subject: str, task: str | None = None, cwd=None) -> str:
        """Stage everything, a green `gates run ci`, commit with its row."""
        cwd = cwd or self.lane
        git(cwd, "add", "-A")
        self.must("run", "ci", *(["--task", task] if task else []), cwd=cwd)
        git(cwd, "add", "-A")
        git(cwd, "commit", "-q", "--no-verify", "-m", subject)
        return git(cwd, "rev-parse", "HEAD")

    def commit_past_hooks(self, subject: str, cwd=None) -> str:
        cwd = cwd or self.lane
        git(cwd, "add", "-A")
        git(cwd, "commit", "-q", "--no-verify", "-m", subject)
        return git(cwd, "rev-parse", "HEAD")

    def start(self, task: str, cwd=None) -> None:
        self.must("task", "start", task, cwd=cwd)
        self.must("tests", "place", task, cwd=cwd)

    def tick(self, task: str, cwd=None) -> None:
        p = Path(cwd or self.lane) / TASKS_REL
        text = p.read_text()
        box = f"- [ ] {task} "
        if box not in text:
            raise AssertionError(f"fixture: no open task {task} in {p}")
        p.write_text(text.replace(box, f"- [x] {task} ", 1))

    def run_gate(self, task: str, passing: bool, gate: str = "unit", cwd=None):
        """One recorded run of `gate` for `task`, red or green."""
        cwd = Path(cwd or self.lane)
        self.unit_rc(0 if passing else 1, cwd)
        r = self.gates("run", gate, "--task", task, cwd=cwd)
        self.unit_rc(1, cwd)
        if (r.returncode == 0) != passing:
            raise AssertionError(f"fixture {gate} run for {task} came out the wrong way: {combined(r)}")
        return r

    def green(self, task: str, gate: str = "unit", cwd=None) -> None:
        """Stage everything, then a passing run of `gate` for `task` on that
        staged tree, its row staged after it."""
        cwd = cwd or self.lane
        git(cwd, "add", "-A")
        self.run_gate(task, True, gate, cwd)
        git(cwd, "add", "-A")

    def red_task(self, task: str, edits: dict, commit: bool = True, cwd=None):
        """A red-first task: start, place, a red run, its edits and its tick;
        committed through a green `ci` unless told only to stage."""
        self.start(task, cwd)
        self.run_gate(task, False, cwd=cwd)
        for rel, text in edits.items():
            self.write(rel, text, cwd)
        self.tick(task, cwd)
        if commit:
            return self.gated_commit(f"task {task}", task, cwd)
        git(cwd or self.lane, "add", "-A")
        return None

    def widget_task(self, extra: dict | None = None, cwd=None) -> str:
        """Task 1.1 done and committed; `extra` edits ride along in its commit."""
        return self.red_task("1.1", {"src/widget.py": WIDGET_SRC, **(extra or {})}, cwd=cwd)

    def preserve_stage(self, edits: dict, task: str = "2.1", gate: str = "unit",
                       green: bool = True, start: bool = True, cwd=None) -> None:
        """The preserve task in flight: started (unless already), its edits and
        its tick staged and, unless told not to, `gate` green on that tree."""
        if start:
            self.start(task, cwd)
        for rel, text in edits.items():
            self.write(rel, text, cwd)
        self.tick(task, cwd)
        git(cwd or self.lane, "add", "-A")
        if green:
            self.green(task, gate, cwd)

    # ---- the merge target and other branches ---------------------------------

    def advance_target(self, rel: str, text: str, subject: str = "the target moves") -> str:
        """A commit on `main` (local and `origin`), as another change's merge."""
        self._write(self.primary, rel, text)
        git(self.primary, "add", "-A")
        git(self.primary, "commit", "-q", "-m", subject)
        git(self.primary, "push", "-q", "origin", "HEAD:main")
        self.push_log.write_text("")
        return git(self.primary, "rev-parse", "HEAD")

    def merge_target(self) -> subprocess.CompletedProcess:
        """Start a sync of the target in the lane, left uncommitted."""
        return subprocess.run(["git", "merge", "--no-ff", "--no-commit", "main"], cwd=self.lane,
                              capture_output=True, text=True, env=clean_env())

    def merge_side_branch(self, rel: str, text: str) -> str:
        """Commit `rel` on a branch that is not in the merge target, and merge
        it into the lane. Returns the merge commit."""
        lane = self.lane
        git(lane, "checkout", "-q", "-b", "side")
        self.write(rel, text)
        git(lane, "add", rel)
        git(lane, "commit", "-q", "--no-verify", "-m", "a side branch")
        git(lane, "checkout", "-q", CHANGE)
        git(lane, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge side", "side")
        return git(lane, "rev-parse", "HEAD")

    def clone(self, name: str, shallow: bool = False, target: bool = True) -> Path:
        """Push the lane's branch and clone it from `origin`: a fresh clone
        holding only commits. `shallow` keeps one commit of each branch, so
        the merge-base is missing; `target=False` leaves no merge target."""
        git(self.lane, "push", "-q", "origin", f"HEAD:refs/heads/{CHANGE}")
        self.push_log.write_text("")
        dest = self.tmp / name
        source = self.bare.as_uri() if shallow else str(self.bare)
        git(self.tmp, "clone", "-q", *(["--depth", "1"] if shallow else []), "--branch", CHANGE,
            source, str(dest))
        git(dest, "config", "user.email", "t@example.com")
        git(dest, "config", "user.name", "T")
        self._exclude(dest)
        if not target:
            git(dest, "remote", "remove", "origin")
            return dest
        if shallow:
            git(dest, "fetch", "-q", "--depth", "1", "origin",
                "+refs/heads/main:refs/remotes/origin/main")
        git(dest, "branch", "main", "origin/main")
        git(dest, "remote", "set-head", "origin", "main")
        return dest

    def drop_tree(self, spec: str) -> str:
        """Delete the loose object of the tree `spec` names (e.g. `<sha>:src`),
        so git can no longer list it. Returns its id."""
        obj = git(self.lane, "rev-parse", spec)
        common = Path(git(self.lane, "rev-parse", "--git-common-dir"))
        if not common.is_absolute():
            common = (self.lane / common).resolve()
        path = common / "objects" / obj[:2] / obj[2:]
        if not path.is_file():
            raise AssertionError(f"fixture: tree {obj} is not a loose object at {path}")
        path.chmod(0o644)
        path.unlink()
        return obj

    # ---- reading ---------------------------------------------------------------

    def head(self, cwd=None) -> str:
        return git(cwd or self.lane, "rev-parse", "HEAD")

    def rows(self, cwd=None) -> list:
        p = Path(cwd or self.lane) / LEDGER_REL
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]

    def handoff_rows(self, cwd=None) -> list:
        return [r for r in self.rows(cwd) if r.get("gate") == "tests-handoff"]
