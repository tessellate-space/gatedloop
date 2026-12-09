"""`gates plan check` reports what an approval writer would refuse (change
`plan-check-attest-files`).

The writers legitimate under the declared `approval.plan` policy each need
certain files in the change directory: `.openspec.yaml` always, `proposal.md`
under `self` (`--merged`), a plan artifact under `review` (`--pr`). The plan
check reports each one missing as an `attest-absent` finding, so the loop
stops before the plan PR merges rather than at the attestation.

Every case runs the shim as a subprocess on a real repository
(`_preflight_fixture.PreflightRepo`, or `_plan_fixture.PlanRepo` for a plan
merged through a plan PR with the fake forge), with files removed from the
change directory after the fixture writes them. Stdlib only.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _merge_fixture import combined
from _plan_fixture import PLAN, PLAN_DIR, PLAN_HEAD, MERGED_AT, PlanRepo
from _preflight_fixture import MANIFEST, PROPOSAL, PreflightRepo, git, write

SELF = "approval:\n  plan: self\n"
RUN = "loop:\n  plan-preflight: run\n"

# A spec delta that modifies an existing requirement: the `existing-requirements`
# signal makes the tier's floor full, so a round opens with no classifier.
MODIFIED_SPEC = """\
# Spec Delta

## MODIFIED Requirements

### Requirement: Widgets widget

The system SHALL widget, twice.

#### Scenario: Widgeting

- **WHEN** it widgets
- **THEN** it is widgeted twice
"""

POLICIES = {"self": MANIFEST + SELF, "review": MANIFEST}


def attest_absent(doc: dict) -> list[dict]:
    return [f for f in doc["findings"] if f["kind"] == "attest-absent"]


def check_json(repo: PreflightRepo, *extra):
    r = repo.gates("plan", "check", repo.change, "--json", *extra)
    return r, json.loads(r.stdout)


def remove(repo: PreflightRepo, *names: str) -> None:
    """Delete files (or a directory's files) from the change directory's
    working tree, after the fixture wrote and committed them."""
    for name in names:
        p = repo.change_dir / name
        if p.is_dir():
            for f in sorted(p.rglob("*"), reverse=True):
                f.unlink() if f.is_file() else f.rmdir()
            p.rmdir()
        else:
            p.unlink()


def plan_rounds(repo: PreflightRepo) -> list[dict]:
    return [r for r in repo.rows() if r.get("gate") == "plan-round"]


class PlanCheckAttestAbsent(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def repo(self, manifest: str, name: str = "repo", **kw) -> PreflightRepo:
        return PreflightRepo(self.tmp / name, manifest=manifest, **kw)

    def test_self_plan_without_proposal_fails_the_check_and_opens_no_round(self):
        repo = self.repo(MANIFEST + SELF + RUN, specs={"widget": MODIFIED_SPEC})
        remove(repo, "proposal.md")

        text = repo.gates("plan", "check", repo.change)
        self.assertEqual(text.returncode, 1, combined(text))
        r, doc = check_json(repo)
        found = attest_absent(doc)
        self.assertEqual(len(found), 1, doc["findings"])
        self.assertEqual(found[0]["path"], f"{repo.rel_dir}/proposal.md")
        self.assertIn("--merged", found[0]["detail"])

        rnd = repo.gates("plan", "round", repo.change)
        self.assertEqual(rnd.returncode, 1, combined(rnd))
        self.assertEqual(plan_rounds(repo), [])

        # The same plan with its proposal back opens a round: the refusal
        # above was the missing file's.
        write(repo.root, f"{repo.rel_dir}/proposal.md", PROPOSAL)
        rnd = repo.gates("plan", "round", repo.change)
        self.assertEqual(rnd.returncode, 0, combined(rnd))
        self.assertEqual(len(plan_rounds(repo)), 1)

    def test_json_form_of_the_finding(self):
        repo = self.repo(MANIFEST + SELF)
        remove(repo, "proposal.md")
        r, doc = check_json(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        (finding,) = attest_absent(doc)
        self.assertEqual(set(finding), {"kind", "task", "path", "detail"})
        self.assertIsNone(finding["task"])
        self.assertEqual(finding["path"], f"openspec/changes/{repo.change}/proposal.md")
        self.assertIsInstance(finding["detail"], str)

    def test_review_plan_without_proposal_is_not_flagged(self):
        repo = self.repo(MANIFEST)
        remove(repo, "proposal.md")
        r, doc = check_json(repo)
        self.assertEqual(attest_absent(doc), [], doc["findings"])

    def test_review_plan_with_no_plan_artifact_is_flagged_on_the_directory(self):
        repo = self.repo(MANIFEST)
        remove(repo, "proposal.md", "design.md", "specs")
        r, doc = check_json(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        found = attest_absent(doc)
        self.assertEqual(len(found), 1, doc["findings"])
        self.assertEqual(found[0]["path"], f"{repo.rel_dir}/")
        self.assertIn("--pr", found[0]["detail"])

    def test_missing_openspec_yaml_is_flagged_under_each_policy(self):
        for policy, manifest in POLICIES.items():
            with self.subTest(policy=policy):
                repo = self.repo(manifest, name=policy)
                remove(repo, ".openspec.yaml")
                r, doc = check_json(repo)
                self.assertEqual(r.returncode, 1, combined(r))
                paths = [f["path"] for f in attest_absent(doc)]
                self.assertIn(f"{repo.rel_dir}/.openspec.yaml", paths)

    def test_two_missing_files_are_listed_yaml_first(self):
        repo = self.repo(MANIFEST + SELF)
        remove(repo, ".openspec.yaml", "proposal.md")
        r, doc = check_json(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertEqual([f["path"] for f in attest_absent(doc)],
                         [f"{repo.rel_dir}/.openspec.yaml", f"{repo.rel_dir}/proposal.md"])

    def test_attest_absent_precedes_drift_under_against(self):
        repo = self.repo(MANIFEST + SELF)
        # A path the plan names (task 1.2's rewrite) changes on main after the
        # plan's base.
        git(repo.root, "checkout", "-q", "main")
        write(repo.root, "tests/test_gadget.py", "def test_gadget():\n    assert 1\n")
        git(repo.root, "commit", "-q", "-am", "gadget moves on main")
        git(repo.root, "checkout", "-q", f"plan/{repo.change}")
        remove(repo, "proposal.md")

        r, doc = check_json(repo, "--against", "main")
        self.assertEqual(r.returncode, 1, combined(r))
        kinds = [f["kind"] for f in doc["findings"]]
        self.assertIn("drift", kinds, doc["findings"])
        self.assertIn("attest-absent", kinds, doc["findings"])
        self.assertLess(kinds.index("attest-absent"), kinds.index("drift"))

    def test_complete_plan_is_not_flagged_under_each_policy(self):
        for policy, manifest in POLICIES.items():
            with self.subTest(policy=policy):
                repo = self.repo(manifest, name=policy)
                r, doc = check_json(repo)
                self.assertEqual(attest_absent(doc), [], doc["findings"])


class WritersAgreeWithTheCheck(unittest.TestCase):
    """A plan the check flags is refused by the writer; one it passes is
    attested."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def _merge_without_proposal(plan: PlanRepo, number: int = 42) -> None:
        """`PlanRepo.merge_plan_pr`, with the plan's proposal left out."""
        plan.write_plan(proposal=False)
        squash = plan.commit_on_main(f"propose: {PLAN} (#{number})")
        plan.push_main()
        plan.forge.add_pr(number, PLAN_HEAD, base="main", merged_by="alice",
                          merged_at=MERGED_AT, merge_commit=squash)
        plan.forge.add_merged_pull(number, PLAN_HEAD, squash)

    def _attest_absent(self, plan: PlanRepo) -> list[dict]:
        r = plan.gates("plan", "check", PLAN, "--json")
        return attest_absent(json.loads(r.stdout))

    def test_merged_writer_refuses_what_the_check_flags_and_attests_what_it_passes(self):
        flagged = PlanRepo(self.tmp / "flagged", policy="self")
        self._merge_without_proposal(flagged)
        self.assertEqual([f["path"] for f in self._attest_absent(flagged)],
                         [f"{PLAN_DIR}/proposal.md"])
        r = flagged.gates("approval", "attest", PLAN, "--merged", "42")
        self.assertNotEqual(r.returncode, 0, combined(r))
        self.assertIn("proposal.md", combined(r))
        self.assertEqual(flagged.approval(), {})

        passed = PlanRepo(self.tmp / "passed", policy="self")
        passed.merge_plan_pr(42)
        self.assertEqual(self._attest_absent(passed), [])
        r = passed.gates("approval", "attest", PLAN, "--merged", "42")
        self.assertEqual(r.returncode, 0, combined(r))
        self.assertTrue(passed.approval().get("sha"))

    def test_local_writer_refuses_a_plan_the_check_flags_for_no_plan_artifact(self):
        repo = PreflightRepo(self.tmp / "local", manifest=MANIFEST + SELF)
        remove(repo, "proposal.md", "design.md", "specs")
        r, doc = check_json(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertNotEqual(attest_absent(doc), [], doc["findings"])

        yaml = repo.change_dir / ".openspec.yaml"
        before = yaml.read_text()
        r = repo.gates("approval", "attest", repo.change, "--local")
        self.assertNotEqual(r.returncode, 0, combined(r))
        self.assertEqual(yaml.read_text(), before)

    def test_local_writer_refuses_a_plan_the_check_flags_for_no_openspec_yaml(self):
        repo = PreflightRepo(self.tmp / "local-yaml", manifest=MANIFEST + SELF)
        remove(repo, ".openspec.yaml")
        r, doc = check_json(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertEqual([f["path"] for f in attest_absent(doc)],
                         [f"{repo.rel_dir}/.openspec.yaml"])

        r = repo.gates("approval", "attest", repo.change, "--local")
        self.assertNotEqual(r.returncode, 0, combined(r))
        self.assertFalse((repo.change_dir / ".openspec.yaml").exists())


WIDGET_TEST = "from widget import widget\n\n\ndef test_widget():\n    assert widget() == 1\n"
GADGET_REWRITE = "def test_gadget():\n    assert True\n\n\ndef test_gadget_again():\n    assert True\n"


def full_tier_repo(root: Path, manifest: str = MANIFEST + RUN) -> PreflightRepo:
    """A full-tier plan (a modified requirement) whose preflight store holds
    a held file for every task, and the preflight brief written, so its dry
    run is clean (`DryRunCheckerReadsTheRequirement.test_the_fixtures_dry_run_is_clean`)."""
    repo = PreflightRepo(root, manifest=manifest, specs={"widget": MODIFIED_SPEC})
    repo.hold("1.1", "tests/test_widget.py.authored", WIDGET_TEST)
    repo.hold("1.2", "tests/test_gadget.py.authored", GADGET_REWRITE)
    repo.hold("2.1", "NO-TESTS", "documentation only\n")
    brief = repo.gates("tests", "brief", repo.change, "--preflight")
    assert brief.returncode == 0, combined(brief)
    return repo


def dry_run_reviews(repo: PreflightRepo) -> list[dict]:
    return [r for r in repo.rows()
            if r.get("gate") == "plan-review" and r.get("checker") == "dry-run"]


def stamp(path: Path):
    return path.stat().st_mtime_ns if path.exists() else None


class DryRunCheckerReadsTheRequirement(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def open_round(self, name: str = "repo") -> PreflightRepo:
        repo = full_tier_repo(self.tmp / name)
        r = repo.gates("plan", "round", repo.change)
        self.assertEqual(r.returncode, 0, combined(r))
        return repo

    def record(self, repo: PreflightRepo, *extra):
        return repo.gates("plan", "record", repo.change, "--checker", "dry-run", *extra)

    def report_text(self, repo: PreflightRepo, row: dict) -> str:
        return (repo.store / "reports" / f"{row['loop']}.{row['round']}-dry-run.md").read_text()

    def test_the_fixtures_dry_run_is_clean(self):
        # The precondition the digests.json check below rests on: on the
        # complete fixture the dry run passes and writes digests.json, so an
        # unchanged digests.json means the dry run did not run.
        repo = full_tier_repo(self.tmp / "precondition")
        digests = repo.store / "digests.json"
        if digests.exists():
            digests.unlink()
        r = repo.gates("tests", "handoff", repo.change, "--dry-run")
        self.assertEqual(r.returncode, 0, combined(r))
        self.assertTrue(digests.exists())

    def test_missing_yaml_mid_round_records_findings_without_the_dry_run(self):
        repo = self.open_round()
        remove(repo, ".openspec.yaml")
        _, doc = check_json(repo)
        (expected,) = [f for f in attest_absent(doc)
                       if f["path"] == f"{repo.rel_dir}/.openspec.yaml"]
        digests = repo.store / "digests.json"
        before = stamp(digests)

        r = self.record(repo)
        self.assertEqual(r.returncode, 1, combined(r))
        (row,) = dry_run_reviews(repo)
        self.assertEqual(row["verdict"], "findings")
        self.assertEqual(row.get("exit"), 1, row)
        self.assertIn(".openspec.yaml", self.report_text(repo, row))

        lines = r.stdout.splitlines()
        line = f"attest-absent: {expected['path']}: {expected['detail']}"
        self.assertIn(line, lines, r.stdout)
        recorded = [i for i, x in enumerate(lines) if "recorded dry-run: findings" in x]
        self.assertTrue(recorded, r.stdout)
        self.assertLess(lines.index(line), recorded[0])
        # The dry run itself did not run: a passing one would rewrite digests.json.
        self.assertEqual(stamp(digests), before)

    def test_a_given_verdict_is_still_refused_first(self):
        repo = self.open_round()
        today = self.record(repo, "--verdict", "clean")
        self.assertNotEqual(today.returncode, 0, combined(today))
        rows = repo.rows()

        remove(repo, ".openspec.yaml")
        r = self.record(repo, "--verdict", "clean")
        self.assertEqual((r.returncode, r.stdout, r.stderr),
                         (today.returncode, today.stdout, today.stderr))
        self.assertEqual(repo.rows(), rows)

    def test_no_open_round_is_still_refused_first(self):
        # Before any `gates plan round`: today's refusal on the complete plan.
        repo = full_tier_repo(self.tmp / "no-round")
        today = self.record(repo)
        self.assertNotEqual(today.returncode, 0, combined(today))
        rows = repo.rows()

        remove(repo, ".openspec.yaml")
        r = self.record(repo)
        self.assertEqual((r.returncode, r.stdout, r.stderr),
                         (today.returncode, today.stdout, today.stderr))
        self.assertNotIn("attest-absent", combined(r))
        self.assertEqual(repo.rows(), rows)

    def test_a_given_report_still_wins(self):
        repo = self.open_round()
        remove(repo, ".openspec.yaml")
        mine = write(self.tmp, "my-report.md", "the planner's own report\n")

        r = self.record(repo, "--report", str(mine))
        self.assertEqual(r.returncode, 1, combined(r))
        (row,) = dry_run_reviews(repo)
        self.assertEqual(row["verdict"], "findings")
        self.assertEqual(self.report_text(repo, row), "the planner's own report\n")

    def test_complete_plan_records_the_dry_runs_own_verdict(self):
        repo = self.open_round()

        r = self.record(repo)
        self.assertEqual(r.returncode, 0, combined(r))
        self.assertNotIn("attest-absent", r.stdout)
        (row,) = dry_run_reviews(repo)
        self.assertEqual(row["verdict"], "clean")
        self.assertEqual(row.get("exit"), 0, row)

    def test_handoff_dry_run_alone_is_unchanged_by_a_missing_yaml(self):
        present = full_tier_repo(self.tmp / "present")
        absent = full_tier_repo(self.tmp / "absent")
        remove(absent, ".openspec.yaml")
        a = present.gates("tests", "handoff", present.change, "--dry-run")
        b = absent.gates("tests", "handoff", absent.change, "--dry-run")
        self.assertEqual(a.returncode, 0, combined(a))
        self.assertEqual(b.returncode, a.returncode, combined(b))


if __name__ == "__main__":
    unittest.main()
