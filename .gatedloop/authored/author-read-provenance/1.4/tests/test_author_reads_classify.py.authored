"""Classifying the test author's reads (change `author-read-provenance`,
task 1.4, design D5): each logged call is classed `list`, `brief`,
`interface`, `test` or `other`, first match wins, and the row's `reads`
holds `{tool, path, class, lines, count}` deduplicated on the first four.

Every case runs end to end through `gates tests reads`, as the hook drives
it: a brief call names the change, the calls under test are logged, and the
handoff closes them into a row whose `reads` is read back. Each case uses
its own agent id, so their rows never mix.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import tempfile
from collections import Counter
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import (  # noqa: E402
    BUILTIN_RULES, CHANGE, DESIGN, HELD_TEST, HELPER, NAMED, OTHER_TEST, PLACED_TEST,
    REWRITE, SOURCE_X, UNNAMED, ReadsRepo, full_row, write,
)


class ClassifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.repo = ReadsRepo(cls._tmp.name)
        # A handoff that placed `tests/test_placed.py` under task 1.1: the
        # change's own handed-off tests are `brief`.
        cls.repo.append(full_row(gate="tests-handoff", exit=0, author="test-author",
                                 tests={"1.1": {PLACED_TEST: "0" * 40}}))
        write(cls.repo.root, HELD_TEST, "def test_widget():\n    assert False\n")
        cls.outside = Path(cls._tmp.name).resolve() / "outside.txt"
        cls.outside.write_text("not in the repository\n")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def agent(self) -> str:
        return self.id().rsplit(".", 1)[-1]

    def dispatch(self, *calls) -> list[dict]:
        """Brief, each `(tool, tool_input[, cwd])` call, handoff: the one
        row's `reads`."""
        repo, agent = self.repo, self.agent()
        procs = [repo.brief(agent)]
        for call in calls:
            tool, tool_input, *cwd = call
            procs.append(repo.call(agent, tool, tool_input, cwd[0] if cwd else None))
        procs.append(repo.handoff(agent))
        for proc in procs:
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        rows = repo.author_rows(agent)
        self.assertEqual(len(rows), 1, rows)
        return rows[0]["reads"]

    def read(self, rel_or_abs, **extra) -> tuple:
        p = Path(rel_or_abs)
        return ("Read", {"file_path": str(p if p.is_absolute() else self.repo.root / p), **extra})

    def bash(self, command: str, cwd=None) -> tuple:
        call = ("Bash", {"command": command, "description": "run"})
        return call + (cwd,) if cwd is not None else call

    def only(self, reads: list[dict]) -> dict:
        self.assertEqual(len(reads), 1, reads)
        return reads[0]

    # ---- brief ----------------------------------------------------------------

    def test_the_change_design_is_brief(self):
        e = self.only(self.dispatch(self.read(DESIGN)))
        self.assertEqual((e["tool"], e["path"], e["class"]), ("Read", DESIGN, "brief"))

    def test_the_builtin_rules_file_outside_the_repository_is_brief(self):
        self.assertNotEqual(BUILTIN_RULES.parent.parent, self.repo.root)
        e = self.only(self.dispatch(self.read(BUILTIN_RULES)))
        self.assertEqual(e["class"], "brief")

    def test_a_placed_test_not_declared_as_a_rewrite_is_brief(self):
        e = self.only(self.dispatch(self.read(PLACED_TEST)))
        self.assertEqual((e["path"], e["class"]), (PLACED_TEST, "brief"))

    def test_a_declared_rewrite_read_directly_is_brief(self):
        e = self.only(self.dispatch(self.read(REWRITE)))
        self.assertEqual((e["path"], e["class"]), (REWRITE, "brief"))

    def test_a_listed_helper_is_brief(self):
        e = self.only(self.dispatch(self.read(HELPER)))
        self.assertEqual((e["path"], e["class"]), (HELPER, "brief"))

    def test_a_held_authored_file_under_tests_is_brief_not_test(self):
        e = self.only(self.dispatch(self.read(HELD_TEST)))
        self.assertEqual((e["path"], e["class"]), (HELD_TEST, "brief"))

    # ---- interface and lines ----------------------------------------------------

    def test_a_named_source_path_is_interface_with_its_line_range(self):
        e = self.only(self.dispatch(self.read(NAMED, offset=10, limit=31)))
        self.assertEqual((e["path"], e["class"], e["lines"]), (NAMED, "interface", "10-40"))

    def test_the_four_lines_cases(self):
        reads = self.dispatch(self.read(NAMED, offset=10, limit=31), self.read(NAMED, offset=5),
                              self.read(NAMED, limit=20), self.read(NAMED))
        self.assertEqual(Counter(e["lines"] for e in reads),
                         Counter(["10-40", "5-", "1-20", None]))
        self.assertEqual({e["class"] for e in reads}, {"interface"})

    # ---- outside the brief, and listings -----------------------------------------

    def test_an_undeclared_unplaced_test_is_test(self):
        e = self.only(self.dispatch(self.read(OTHER_TEST)))
        self.assertEqual((e["path"], e["class"]), (OTHER_TEST, "test"))

    def test_a_content_grep_of_the_whole_repository_is_other(self):
        e = self.only(self.dispatch(("Grep", {"pattern": "X", "output_mode": "content"})))
        self.assertEqual((e["tool"], e["class"]), ("Grep", "other"))

    def test_a_grep_listing_files_is_list(self):
        e = self.only(self.dispatch(("Grep", {"pattern": "X", "output_mode": "files_with_matches",
                                              "path": str(self.repo.root / "src")})))
        self.assertEqual((e["tool"], e["class"]), ("Grep", "list"))

    def test_a_glob_is_list(self):
        e = self.only(self.dispatch(("Glob", {"pattern": "tests/**/*.py"})))
        self.assertEqual((e["tool"], e["class"]), ("Glob", "list"))

    def test_an_absolute_path_outside_the_repository_is_other(self):
        e = self.only(self.dispatch(self.read(self.outside)))
        self.assertEqual(e["class"], "other")

    # ---- what each tool names -----------------------------------------------------

    def test_a_gates_call_is_not_a_read(self):
        reads = self.dispatch(self.bash(f"./bin/gates tests show {CHANGE}"), self.read(DESIGN))
        self.assertEqual([(e["tool"], e["path"]) for e in reads], [("Read", DESIGN)])

    def test_a_shell_read_names_its_path(self):
        e = self.only(self.dispatch(self.bash(f"cat {SOURCE_X}")))
        self.assertEqual((e["tool"], e["path"], e["class"]), ("Bash", SOURCE_X, "other"))

    def test_a_shell_path_resolves_against_the_call_cwd(self):
        e = self.only(self.dispatch(self.bash("cat x.py", cwd=self.repo.root / "src")))
        self.assertEqual((e["tool"], e["path"]), ("Bash", SOURCE_X))

    def test_a_redirected_read_is_other_carrying_the_program(self):
        e = self.only(self.dispatch(self.bash(f"cat < {SOURCE_X}")))
        self.assertEqual((e["tool"], e["path"], e["class"]), ("Bash", "cat", "other"))

    def test_a_command_that_cannot_be_split_is_one_other_read_of_its_first_word(self):
        e = self.only(self.dispatch(self.bash('cat "unterminated')))
        self.assertEqual((e["tool"], e["path"], e["class"]), ("Bash", "cat", "other"))

    def test_a_handoff_inside_a_command_that_cannot_be_split_closes_nothing(self):
        repo, agent = self.repo, self.agent()
        repo.brief(agent)
        repo.read(agent, DESIGN)
        repo.bash(agent, f'gates tests handoff {CHANGE} "unterminated')
        self.assertEqual(repo.author_rows(agent), [])
        self.assertTrue(repo.log(agent).exists())

    def test_two_identical_reads_collapse_to_one_entry_counted_twice(self):
        e = self.only(self.dispatch(self.read(UNNAMED), self.read(UNNAMED)))
        self.assertEqual((e["path"], e["count"]), (UNNAMED, 2))


class PreflightEndToEndTest(unittest.TestCase):
    """The spec's "Preflight author on a plan branch" and "Stop after
    handoff", on the 1.3 preflight fixture."""

    def test_each_close_holds_only_the_reads_since_the_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, agent = ReadsRepo(tmp), "agent-pre"
            for proc in (repo.brief(agent, preflight=True), repo.read(agent, DESIGN),
                         repo.read(agent, NAMED), repo.handoff(agent, "--dry-run"),
                         repo.read(agent, UNNAMED), repo.stop(agent, repo.transcript())):
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            first, second = repo.author_rows(agent)
            self.assertEqual(sorted((e["tool"], e["path"]) for e in first["reads"]),
                             sorted([("Read", DESIGN), ("Read", NAMED)]))
            self.assertEqual([(e["tool"], e["path"]) for e in second["reads"]],
                             [("Read", UNNAMED)])


if __name__ == "__main__":
    unittest.main()
