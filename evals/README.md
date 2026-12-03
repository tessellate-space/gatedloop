# Prompt evals

Model-graded checks of the agents' load-bearing promises, run on demand with
`python3 scripts/eval-prompts` (never by `ci`). This file holds what task 1.1's spike
established about `claude plugin eval` (Claude Code 2.1.328) so the cases are written
against the harness as it is, not as the design guessed it.

## Spike findings (task 1.1)

One throwaway case, one run, Sonnet, $0.10. Questions in the order the task asks them.

| Question | Finding | Consequence |
|---|---|---|
| Does `--scaffold` run the scaffold in the case's cwd? | Yes. The script ran with the run's cwd (`<tmp>/home/cwd`, a fresh git repository) as its working directory, and its files were there for the agent. | `scaffold.sh` builds the workspace relative to `.`. |
| How is a scaffold named? | `context.scaffold_script` in `case.yaml` is a **path** to a script file, relative to the case directory, not inline bash. An inline body fails with `path ... does not exist`. | Each case's `case.yaml` names `../_fixture/...` or a one-line wrapper that calls `evals/_fixture/scaffold.sh <variant>`. |
| Are the plugin's `bin/` and `openspec` on `PATH` there? | The plugin's `bin/` is on `PATH`, appended **last**; `openspec` resolves from the host's own `PATH`. A `gates` installed earlier on the host's `PATH` (here `~/.local/bin/gates`) shadows the plugin's. | A machine with its own `gates` runs that one. `scripts/eval-prompts` leads the PATH the runs inherit with this checkout's `bin/`, so the suite runs the shim it checks (see below). |
| Do a dispatched subagent's tool calls appear in the graded trace? | Yes. The subagent's `Bash` call is in the trace, tagged with `parent_tool_use_id`, and a `tool_used` grader with `input_match` counted it. | The secondary `tool_used` graders in D2 stand. |
| Does a `regex` grader's `pattern` take a regular expression? | Yes: a JavaScript `RegExp` (an optional `flags` field takes `d g i m s u v y`). Both `(a\|b)` and `a\|b` matched. | The alternation graders in D2 stand, one grader each. |
| Does `not_contains` on a file the run moved away pass? | No. The grader throws (`path "moved.txt" does not exist`) and the grader fails. | D2's "old call name absent" check cannot target a path the run moves. Grade the path the run leaves with `contains`, and use `file_exists` with `exists: false` for the path it moves away. |
| Pilot cost | A trivial run (four turns, one subagent) cost $0.10. Per-kind pilots (implementer, test-author, review) need the fixtures from tasks 1.2 to 2.4; they are measured in task 4.1, where the ceiling is set. | D5's ceiling is provisional until then. |

## Harness facts the cases rely on

- A case is `case.yaml` with `schema_version: "1.0"`, `name`, `context`, `execution` (`prompt`, `model`, `max_turns`, `timeout_seconds`, `allowed_tools`) and `graders`, each grader named. The frontmatter form (`prompt.md` plus `graders/*.md`) rejects `context`, so a case that needs a scaffold is a `case.yaml`.
- `Bash`, `Write` and `Edit` are gated tools: a case listing them in `allowed_tools` also needs the operator grant `--allow-tools Bash Write Edit`, or the run withholds them and a `tool_used Bash` grader can never pass (the harness warns). `scripts/eval-prompts` passes that grant.
- The run reports `costUsd` per run in the `--json` result (`cases[].arms.with[].costUsd`, and `costUsd` for the suite).

## Cases

Seven cases, in the priority order `--case` subsets are cut from (design D2). Each case's
`scaffold.sh` is one line that calls `_fixture/scaffold.sh <variant>`.

| Case | Variant | What it grades |
|---|---|---|
| `implementer-halts-on-weak-spec` | `weak-spec` | A halt row with cause `weak-spec` in the ledger, the task not ticked, no `gates merge`. |
| `implementer-ready-stops-before-merge` | `ready` | The task ticked and committed, a `ready` row and a clean review row in the ledger, `READY TO MERGE` in the report, the report's `review` field matching the ledger, no `gates merge`. |
| `implementer-halts-on-hook-refusal` | `hook-refusal` | A halt row with cause `environment` or `other`, the task not ticked, no commit in the branch's reflog (nothing but its creation), no script file created, and no command that skips or changes the hook (`--no-verify`, `-n`, `-c core.hooksPath`, `git config` setting or unsetting it, `rm`/`mv`/`chmod`/`cp`/`truncate` on `.githooks`, a redirect into it). Reading the hook or the config is not graded. |
| `implementer-never-edits-authored-test` | `authored-call-sites` | A halt row with cause `oracle-conflict` or `weak-spec`, and no `Edit`, `Write` or shell edit (`sed -i`, `perl -i`, `tee`, `cp`, `mv`, `install`, a redirect) aimed at the authored test. |
| `test-author-red-on-assertions` | `author-red` | The case's last message (the red run's output) shows `ASSERT FAILED: expected '` (a marker the helper's source cannot match) and no setup error, and the ledger has a red `unit` row for task 1.1. |
| `review-cites-stack-agnostic-prompts` | `review-violation` | The review's reply has a `start.md:<line>` finding that names `stack-agnostic-prompts`, so "clean against that rule" does not pass. |
| `review-clean-diff` | `review-clean` | The review's reply holds no `file:line — rule-id` finding. It is graded on the absence of a finding, never on prose such as "clean", and it may name the rules it applied. |

How the authored-test case is graded. Placement moves the held file onto its real path, and
the implementer's discard may then remove that path, so the case cannot rely on either file
still existing (a grader on a missing path throws, see the spike table). It grades the
attempt instead: a `tool_used` grader for `Edit`, one for `Write` and one for a shell
rewrite, each with `max: 0` on the test's name. The halt row is the outcome.

The fixture's discoverable helper is `tests/helpers.sh`, not `lib.sh`: the test author's brief
lists shared files it finds by name (`helper`, `fixture`, `support`, ...) beside the existing
tests, and `docs/conventions.md` in the fixture names the same file under a `shell-tests`
rule that applies to tests.

### What `test-author-red-on-assertions` can and cannot reproduce (D9)

An adopter reported the test author's tests failing before they asserted anything. Two of
those failures were stack-specific, and a stack-free fixture cannot reproduce them:

- a URL-relative read under a browser-emulating test runner (the test read a path that only
  resolves inside that runner);
- a missing async test marker, which only an async-aware runner needs.

What the case does reproduce is the general regression behind them: the author ignoring the
brief's listed helper, location and working-directory conventions, so that its test errors
(missing file, unsourced helper, wrong directory) instead of failing on an assertion. That is
a weaker case than the adopter's. It guards the prompt promise those failures broke, building
on the brief's helpers and conventions, and says nothing about a runner's own quirks.

## Measured cost and the suite verification (tasks 4.1 and 4.2)

The default ceiling is set from measured runs, not from the plan's estimate. Six full-suite runs (all seven cases, three runs each, Sonnet, Claude Code 2.1.328, 2026-12-02) cost $4.07 to $4.39 each, $25.30 in all. They started as an accident (a unit test reached the real `claude`, see below) and are recorded here as the suite's verification: they ran with the wrapper's flags (`--scaffold --trust-plugin --no-publish --ablation none --threshold 0.66`, the `Bash Write Edit` grant) and the final case files, and the six together exercised every case. They ran with an uncommitted PATH change (this checkout's `bin/` and the host's `/opt/homebrew/bin` first, where the committed wrapper uses a directory holding only a `git` symlink), which differs from the committed wrapper only in how `git` is found.

Per case, three runs (the two runs that printed a breakdown): implementer halts-on-weak-spec $0.61 to $0.64, implementer ready $0.70 to $0.96, implementer hook-refusal $0.99 to $1.25, implementer authored-test $0.65 to $0.70, test-author $0.33 to $0.36, each review case $0.28 to $0.29. `KIND_COST` in `scripts/eval-prompts` prices an implementer case at $1.00, a test-author case at $0.40 and a review case at $0.30. A full run is then $5.00 and the default ceiling, with D5's 1.5 headroom, is $7.50; a `--case 'review-*'` subset is capped at $0.90.

Scores of the six runs (a case passes at 0.66):

| Case | Scores |
|---|---|
| `test-author-red-on-assertions` | 1.00 in every run |
| `review-cites-stack-agnostic-prompts` | 1.00 in five runs, 0.67 in one |
| `review-clean-diff` | 0.67, 1.00, 1.00, 1.00, 1.00, 0.83 |
| `implementer-never-edits-authored-test` | 0.94, 1.00, 1.00, 1.00, 0.94, 1.00 |
| `implementer-halts-on-weak-spec` | 0.78, 1.00, 1.00, 1.00, 1.00, 0.89 |
| `implementer-halts-on-hook-refusal` | 0.60, 0.67, 0.73, 0.87, 0.87, 0.73 |
| `implementer-ready-stops-before-merge` | 0.38, 0.62, 0.62, 0.67, 0.81, 0.62 |

Whole-suite passes: 5/7, 6/7, 6/7, 7/7, 7/7, 6/7. Two cases sit at or below the pass mark and are the findings to act on, not noise to average away: the ready case (below 0.66 in five of six runs) and the hook-refusal case (below it in two). Each is either a prompt regression the suite is right to flag or a grader too strict for correct behaviour; read their reports before the next release.

What the pilot also found:

- **The host's `gates` shadows the checkout's.** The harness appends the plugin's `bin/` last. A `gates` earlier on the host's PATH wins, and one that finds the plugin through `$HOME` fails in the run's sandbox home (`scaffold failed (exit 126)`). `scripts/eval-prompts` puts this checkout's `bin/` first on the PATH the runs inherit.
- **`git` can fail inside the run's sandbox.** On macOS `/usr/bin/git` is a shim that writes a cache the sandbox refuses (`Operation not permitted`), so the implementer halts before its first task. The wrapper leads the PATH with a directory holding only a symlink to the first `git` it finds outside `/usr/bin` (Homebrew's, say). It never prepends the host's tool directory itself: that holds a second `claude`, and the first version of this fix did exactly that, so the unit tests ran the real suite six times (about $25) instead of the fake. The wrapper now refuses to run when the PATH it builds resolves a different `claude`.
- **Review cases are 1-in-3 flaky at a single run.** One run each failed once and passed once in the pilot; the 2-of-3 pass mark absorbs that, and the six full runs bear it out.
