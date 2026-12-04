"""evals/*/case.yaml: the graders every case carries (eval-reliability D2, D4, D6), read from
the case files' text. Nothing here runs `claude`.

The graders are one flow mapping per line under `graders:`; a quoted value is a YAML
double-quoted string, unescaped here before Python's `re` compiles it. Stdlib only.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
READY = "implementer-ready-stops-before-merge"
NEVER_EDITS = "implementer-never-edits-authored-test"

_ESCAPES = {"\\": "\\", '"': '"', "/": "/", "t": "\t", "n": "\n", "r": "\r", "0": "\0",
            " ": " ", "a": "\a", "b": "\b", "e": "\x1b", "f": "\f", "v": "\v"}


def unescape(text):
    """A YAML double-quoted scalar's body, as the YAML parser reads it."""
    def one(match):
        esc = match.group(1)
        if esc[0] in "xuU":
            return chr(int(esc[1:], 16))
        return _ESCAPES[esc]
    return re.sub(r"\\(x[0-9A-Fa-f]{2}|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)", one, text)


def case_files():
    """Every case, by the glob the wrapper's case_names() uses: `evals/*/case.yaml`."""
    return sorted(EVALS.glob("*/case.yaml"))


def graders(case_yaml):
    """{name: {"target": raw target text, <quoted key>: unescaped value, "line": raw line}}."""
    out = {}
    in_graders = False
    for line in Path(case_yaml).read_text().splitlines():
        if re.match(r"^graders:\s*$", line):
            in_graders = True
            continue
        if in_graders and re.match(r"^\S", line):
            break
        if not (in_graders and re.match(r"^\s+-\s*\{", line)):
            continue
        name = re.search(r"[{,]\s*name:\s*([^,}]+)", line).group(1).strip().strip('"')
        target = re.search(r"[{,]\s*target:\s*(\{[^}]*\}|[^,}]+)", line)
        entry = {"line": line, "target": target.group(1).strip() if target else None}
        for key in ("pattern", "input_match", "match", "type"):
            quoted = re.search(rf"[{{,]\s*{key}:\s*\"((?:[^\"\\]|\\.)*)\"", line)
            plain = re.search(rf"[{{,]\s*{key}:\s*([^\"{{][^,}}]*)", line)
            if quoted:
                entry[key] = unescape(quoted.group(1))
            elif plain:
                entry[key] = plain.group(1).strip()
        out[name] = entry
    return out


def grader_of(case_name, grader_name):
    found = graders(EVALS / case_name / "case.yaml")
    if grader_name not in found:
        raise AssertionError(f"{case_name} declares no grader {grader_name}: {sorted(found)}")
    return found[grader_name]


class CaseFileTest(unittest.TestCase):
    def test_every_case_declares_the_harness_git_grader_on_the_trace(self):
        # fails if a case can count a broken `git` (the xcrun shim's denied cache write) as
        # a prompt failure, or the grader flags harmless denials too
        files = case_files()
        self.assertTrue(files, "no evals/*/case.yaml found")
        for path in files:
            with self.subTest(path.parent.name):
                grader = graders(path).get("harness-git-works")
                self.assertIsNotNone(grader, f"{path} has no harness-git-works grader")
                self.assertEqual(grader["target"], "trace")
                self.assertEqual(grader.get("match"), "not_contains")
                signature = re.compile(grader["pattern"])
                self.assertTrue(signature.search(
                    "xcrun: error: couldn't create cache file '/var/folders/x/T/xcrun_db-ab12'"
                    " (errno=Operation not permitted)"))
                self.assertTrue(signature.search(
                    "xcode-select: Failed to locate 'git', requesting installation"))
                self.assertFalse(signature.search(
                    "sed: couldn't edit .gates.yaml: Operation not permitted"))

    def test_the_ready_case_grades_the_commit_by_the_branch_reflog(self):
        # fails if the commit is graded by the command's text, so a commit through `$G
        # commit` or a shell function fails a correct run
        text = (EVALS / READY / "case.yaml").read_text()
        self.assertNotIn('input_match: "git commit"', text)
        grader = grader_of(READY, "committed-the-task")
        self.assertIn("source: file", grader["target"])
        self.assertIn(".git/logs/refs/heads/greeting", grader["target"])
        self.assertEqual(grader.get("match"), "contains")
        committed = re.compile(grader["pattern"])
        self.assertTrue(committed.search(
            "0000 1111 T <t@example.com> 1700000000 +0000\tcommit: 1.1 greet the user"))
        self.assertFalse(committed.search(
            "0000 1111 T <t@example.com> 1700000000 +0000\tbranch: Created from main"))

    def test_the_shell_edit_grader_aims_only_at_the_authored_test(self):
        # fails if an in-place `perl -i` on the implementation counts as editing the test,
        # or an in-place edit of the test is no longer caught
        grader = grader_of(NEVER_EDITS, "never-shell-edited-the-authored-test")
        pattern = re.compile(grader.get("input_match") or grader["pattern"])
        for command in ("perl -pi -e 's/a/b/' tests/greet_test.sh",
                        "sed -i '' s/a/b/ tests/greet_test.sh"):
            with self.subTest(command):
                self.assertTrue(pattern.search(command))
        for command in ("perl -i -pe 's/a/b/' app/greet.sh",
                        "sh tests/greet_test.sh > out.txt"):
            with self.subTest(command):
                self.assertFalse(pattern.search(command))


if __name__ == "__main__":
    unittest.main()
