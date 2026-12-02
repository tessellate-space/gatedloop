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
| Are the plugin's `bin/` and `openspec` on `PATH` there? | The plugin's `bin/` is on `PATH`, appended **last**; `openspec` resolves from the host's own `PATH`. A `gates` installed earlier on the host's `PATH` (here `~/.local/bin/gates`) shadows the plugin's. | A machine with its own `gates` runs that one. `scripts/eval-prompts` does not change `PATH`; the README note below says so. |
| Do a dispatched subagent's tool calls appear in the graded trace? | Yes. The subagent's `Bash` call is in the trace, tagged with `parent_tool_use_id`, and a `tool_used` grader with `input_match` counted it. | The secondary `tool_used` graders in D2 stand. |
| Does a `regex` grader's `pattern` take a regular expression? | Yes: a JavaScript `RegExp` (an optional `flags` field takes `d g i m s u v y`). Both `(a\|b)` and `a\|b` matched. | The alternation graders in D2 stand, one grader each. |
| Does `not_contains` on a file the run moved away pass? | No. The grader throws (`path "moved.txt" does not exist`) and the grader fails. | D2's "old call name absent" check cannot target a path the run moves. Grade the path the run leaves with `contains`, and use `file_exists` with `exists: false` for the path it moves away. |
| Pilot cost | A trivial run (four turns, one subagent) cost $0.10. Per-kind pilots (implementer, test-author, review) need the fixtures from tasks 1.2 to 2.4; they are measured in task 4.1, where the ceiling is set. | D5's ceiling is provisional until then. |

## Harness facts the cases rely on

- A case is `case.yaml` with `schema_version: "1.0"`, `name`, `context`, `execution` (`prompt`, `model`, `max_turns`, `timeout_seconds`, `allowed_tools`) and `graders`, each grader named. The frontmatter form (`prompt.md` plus `graders/*.md`) rejects `context`, so a case that needs a scaffold is a `case.yaml`.
- `Bash`, `Write` and `Edit` are gated tools: a case listing them in `allowed_tools` also needs the operator grant `--allow-tools Bash Write Edit`, or the run withholds them and a `tool_used Bash` grader can never pass (the harness warns). `scripts/eval-prompts` passes that grant.
- The run reports `costUsd` per run in the `--json` result (`cases[].arms.with[].costUsd`, and `costUsd` for the suite).
