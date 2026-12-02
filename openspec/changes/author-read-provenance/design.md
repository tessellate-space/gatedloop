# Design

## Context

See proposal.md for the motivation. The relevant current state:

- `agents/test-author.md` §1 and §2 set the boundary: read the brief's artifacts, its listed rules and fixtures, and the public interfaces of the code the tasks name; never a function body of the code under change; never an existing test, except a declared `rewrites:` file, and that only through the brief's printed copy. The agent has `Read, Grep, Glob, Write, Edit, Bash`.
- `gates tests brief` (`_render_tests_brief`) prints the artifacts, the declared rewrites with their content, the rules, the runner, the paths each task names (in "Surface rules per task"), test locations (paths only) and the shared fixtures and helpers. It prints no interface text, so the author reads a named source file to see its signatures. A `Read` cannot tell a signature from a body.
- `review-provenance` (archived 2026-12-01) established that tool hooks fired inside a subagent carry `agent_type` and `agent_id`, and that `SubagentStop` carries `agent_type`, `agent_id` and `agent_transcript_path`. It added `hooks/record-review-provenance.sh`, which never blocks, and a `PreToolUse` `Bash` hook, `hooks/gate-reviewer-bash.sh`, that acts only for one agent type. It declined to parse the transcript because its format is not a documented contract.
- In preflight, the author runs on `plan/<change>`, where `_resolve_change_name` returns `None`.

## Goals / Non-Goals

**Goals:**

- Record, per author dispatch, every path the author touched, as far as the host's payloads let us see.
- Classify each against the brief, and show the reads outside it where the human already looks (`gates tests show`, merge step 1).
- Cost nothing measurable when the key is off.

**Non-Goals:**

- Refusing a read. That is option 2 of #227, deferred until this data exists (D8).
- Telling a signature read from a body read inside one file. The record says which named file and which lines, and a human judges.
- Tamper-proofing. An agent with shell access can edit the scratch log, as with every other ledger row (`docs/candidates.md`, "A tamper-evident ledger").
- Running the author in an isolated workspace (option 3 of #227).

## Decisions

**D1. Per-call `PreToolUse` capture, not transcript parsing.** The only documented record of which paths a subagent touched is each tool call's `tool_input`. The transcript has them too, but its format is not a contract (review-provenance D3). `PreToolUse` rather than `PostToolUse`: it records what the author *tried* to read, including a call that then failed, and it sits where a future refusal would sit. So the data answers exactly "what would a refusal have refused?". The matcher is `Read|Grep|Glob|Bash`. `Write` and `Edit` are not reads, and the holding area already bounds them.

**D2. Fast exit in shell before Python.** Plugin hooks are static, so the hook runs for every `Read`/`Grep`/`Glob`/`Bash` call in every session. `hooks/record-author-reads.sh` reads stdin into a variable and exits 0 unless the payload contains the string `test-author`. That is a `case` match, so no Python process starts for any other call. It then makes a second shell check. It reads the payload's `cwd` with a shell pattern match that tolerates optional whitespace after the colon (`"cwd":` then any spaces, then the quoted value), and finds that repository's top level with `git -C <cwd> rev-parse --show-toplevel`. It then greps every manifest that exists there among `GATES_NAMES` (`.gates.yaml`, `.gates.yml`, `.gates.json`), the names the shim accepts. It exits 0 only when it positively found at least one manifest and none mentions `author-reads` at all (`grep -q 'author-reads'`). Any other outcome falls through to `gates tests reads`, whose own resolution then decides: no `cwd` in the payload, a value the pattern cannot extract (such as one with an escaped character), a directory that no longer exists, `rev-parse` failing, or no manifest found. It looks for the key name in any form, never its value, so a false negative is not possible: every manifest that sets the key, under any accepted name, in block or flow style or JSON, quoted or not, mentions it, and every case the shell cannot settle falls through. A false positive (the key set to `skip`, written in a flow mapping, or named in a comment) only falls through to the shim, whose exact check decides, at the cost of one shim start. Only then does it pipe the payload to `gates tests reads`, which parses it, checks `agent_type` exactly (`test-author` or `gatedloop:test-author`), reads `loop.author-reads`, and does nothing under `skip`. The cost when off is therefore one `bash` start and one `cat` per call. A test-author call also costs one `git` and one `grep`, and no Python start unless the manifest mentions the key or the shell cannot tell. Alternative considered: accepting a shim start per test-author call under `skip` (about 40 per dispatch at 0.2–0.5 s each). Rejected because that is measurable, and the Goal is a cost that is not. Alternative considered: putting the check in `hooks/gate-reviewer-bash.sh`'s Python. Rejected because it would only cover `Bash`, and `hooks/_gate_match.py` is being edited by `reviewer-allowlist-hardening`.

**D3. A scratch log per agent, closed into one ledger row.** `gates tests reads` appends `{ts, tool, cwd, input}` (the payload's `cwd`, and only the tool-input keys D5 uses) to `.gatedloop/out/author-reads/<agent_id>.jsonl`, under the payload's `cwd` repository (as review-provenance D2 resolves it). Closing classifies the log, appends one `author-reads` row and truncates the log. Beside it, a sidecar `.gatedloop/out/author-reads/<agent_id>.meta.json` holds `{change, preflight}`. It is written when a logged `Bash` call runs `gates tests brief <change>` and is never truncated by a close. A close after the first therefore still knows its change and `preflight`, even though the segment it covers holds no brief call; a `plan/*` branch would otherwise resolve to no change and lose the second row. Two events close it: (a) a logged `Bash` call that runs `gates tests handoff` (with or without `--dry-run`), since the handoff is the author's last act; and (b) `SubagentStop` for the test-author type. Closing on (a) as well as (b) means a dispatch the host never reports stopping (review-provenance listed background and cancelled subagents as a risk) still leaves a row for everything up to its handoff. A close with nothing logged writes no row. A row per call was rejected: about 40 rows per dispatch would swamp the ledger that `gates stats` and the merge read.

**D4. The change comes from the author's own brief call.** A logged `Bash` call that runs `gates tests brief <change>` writes the sidecar (D3): the change, and `preflight: true` when the call has `--preflight`. A later brief call overwrites it. Every close reads the change and `preflight` from the sidecar. With no sidecar, `_resolve_change_name(root, None)` is used and `preflight` is false. On `SubagentStop`, the close removes the log and the sidecar after writing its row. With neither, the log is removed, stderr says why, and nothing is written (fail-loud on stderr, but never blocking: this is a hook). A `--task N.M` on the handoff call sets the row's `task`. The row is appended with an explicit `change`, so a preflight author's row lands in `.gatedloop/runs/<change>.jsonl` on the plan branch and is committed with the plan's other loop rows.

**D5. Classification is computed in the shim from the brief's own inputs.** At close, the shim builds the allowed set from the same sources `_render_tests_brief` prints. This becomes a shared helper, `_brief_paths(m, root, change)`, returning the task-named paths, the declared rewrites and the shared fixtures and helpers, which the brief then renders from, so the two cannot drift. Each path is made repository-relative (an absolute path outside the root is `other`):

| Class | Paths | Outside the brief? |
|---|---|---|
| `brief` | `openspec/changes/<change>/**`, the rules-doc, `rules/loop-rules.md` (the built-in rules file), listed fixtures and helpers, declared `rewrites:` paths, `.gatedloop/authored/<change>/**`, the preflight store | no |
| `interface` | a non-test path the brief names for a task | no; the line range is recorded |
| `test` | an `_is_test_path` path not declared under `rewrites:` | **yes** |
| `other` | anything else | **yes** |
| `list` | `Glob`; `Grep` not in `content` mode | no |

Per tool: `Read` uses `file_path`. Its `lines` is `"<offset>-<offset+limit-1>"` with both, `"<offset>-"` with `offset` only, `"1-<limit>"` with `limit` only, and `null` with neither, so `offset: 10, limit: 31` records `"10-40"`. Every relative path, from any tool, resolves against the logged call's `cwd`, and whether it exists is tested at close, not at call time. `Grep` in `content` mode uses `path` (the root when absent); in other modes it is `list`. `Glob` is `list`. For `Bash`, the command is split with `hooks/_gate_match.py`'s `_split_simple_commands` (loaded as `_load_gate_match` already does; no edit to that file). A simple command whose program's basename is `gates` is not a read. Any other command yields one entry per argument that, resolved against the call's `cwd`, names a path existing under the root at close, classified as above. With no such argument, it yields one `other` entry carrying the program name, because the prompt allows `Bash` for `gates` only. A redirection's target is dropped by the splitter, so `cat < f` reads as `other`: an over-report, never a miss. Declared rewrites are `brief` even though the prompt says to read them only from the brief: the content is the same file, so reading it gives the author nothing the brief did not.

The row's `reads` is a list of `{tool, path, class, lines, count}`, deduplicated on `(tool, path, class, lines)`.

**D6. Two ledger fields, appended before the pinned last three.** `reads` (the list above) and `preflight` (bool) go after `adopted` and before `v`, as the union rule and `tests/test_cited_defects.py`'s pin require. `agent_id` and `transcript` (from review-provenance) are reused: `transcript` is set only on a `SubagentStop` close. The row version stays 1. `author-reads` joins `NON_GATE_EVENTS`.

**D7. Advisory surfaces.** The reads summary prints whenever real-run `author-reads` rows exist, including after the "no handoff recorded" line. A row can exist without a handoff: the handoff close (D3a) happens before a handoff that may then refuse, and a stop close follows. Every count here, the per-class counts and the merge's N alike, is the number of `reads` entries (each a distinct `(tool, path, class, lines)` within its row, D5) summed over the rows shown. `count` is not summed, and a path that appears in two rows (a handoff close and a stop close) counts twice, once per row. `gates tests show <change>` prints, after the task list, `author reads: <n> dispatch(es) — <b> brief, <i> interface, <l> list, <o> outside`, then one indented line per outside read (`<class> <path> (<tool>)`), for rows with `preflight` false. `--preflight` prints the same for preflight rows. `--json` adds `author_reads: [rows]`. Under `record`, when a `tests-handoff` row exists and no real-run `author-reads` row does, it prints `author reads: not recorded` so absence is never read as clean. In `_merge_prove_head`, after the review-provenance block, when the change's real-run rows hold N > 0 outside reads, it prints `gatedloop: merge — the test author read N path(s) outside its brief (advisory; gates tests show <change>)`. It is never a problem, under any setting.

**D8. No refusal yet, deliberately.** A `PreToolUse` deny on `Read` would need an allowlist that admits interface reads (the brief prints no interface text) and still catches body reads within those same files. That can't be done by path. Deciding between a path-level refusal, an interface section in the brief, or an isolated workspace needs the `interface`/`outside` counts this change produces. The follow-up is recorded in `docs/candidates.md` with that reason.

**D9. `loop.author-reads: record | skip`, default `skip`.** `record`/`skip`, as plan-returns D8 chose, because PyYAML reads `on` as `True`. The default is off, per the maintainer's opt-in rule. `/gatedloop:upgrade` offers it through `adoption/catalog.json` with `since` `0.14.0`.

## Interactions

- **`reviewer-allowlist-hardening` (#244)** edits `hooks/_gate_match.py` (`reviewer_command_allowed`, `_reviewer_flag_writes`). This change only *loads* that module's `_split_simple_commands`, which #244 does not touch, and adds its own hook script rather than extending `gate-reviewer-bash.sh`. Both changes add nothing to the other's functions. A rebase conflict is possible only in `hooks/hooks.json` if #244 also edits the `Bash` `PreToolUse` list. This change adds a separate `Read|Grep|Glob|Bash` entry rather than touching that list.
- **`ledger-field-pins`** collapses the four ledger field-set pins into one canonical set. Task 1.1 rewrites the four current files. If `ledger-field-pins` merges first, the implementer edits only the canonical set, and the `rewrites:` paths that then no longer pin fields carry no change. Any other change appending `LEDGER_ROW_FIELDS` before `v` conflicts textually in the tuple: keep both, in merge order.
- **`lock-parity`** and **`confirm-scoping`** edit code that `_merge_prove_head` calls (`_lock_problems`, `_merge_confirm`). This change adds one advisory block inside `_merge_prove_head`, after the review-provenance block, and touches neither function.
- **`ledger-digest`** (#239) edits `cmd_stats`. This change only adds a name to `NON_GATE_EVENTS`.

## Risks / Trade-offs

- [The hook costs every session a process per read call] → The shell checks exit before Python for any payload without `test-author`, and for any repository whose manifest does not mention `author-reads` (D2). Task 2.1 proves it with a stub `python3` that writes a sentinel file.
- [`SubagentStop` does not fire for a background or cancelled author] → The handoff close (D3a) still records everything up to the handoff. Reads after it are lost, which is an under-report, and is the one gap left.
- [A false `other` from a shell idiom] → Over-reports only, and the record is advisory. The advisory names the program, so a human can see `cat` against `sed`.
- [The author reads a named source file's body] → Recorded as `interface` with its line range, not flagged. That is exactly what D8 needs to measure before choosing an enforcement.
- [Scratch logs linger for a dispatch never closed] → They are in the ignored `.gatedloop/out/`, a few KB each.

## Migration Plan

None. The key defaults to `skip`. Old ledgers have no `author-reads` rows; `tests show` prints its "not recorded" line only under `record`. Rollback is reverting the change. Task 1.1 checks that the previous release's shim tolerates the new row kind.
