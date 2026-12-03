# Design: plan-amendment-staleness

## Context

The plan loop uses two digests:

- `plan_sha` is `_approval_sha_worktree(root, change, preflight=False)`. It hashes `proposal.md`, `design.md`, `specs/**/*.md` and the oracle tags of `tasks.md`.
- `tasks_sha` is `_plan_tasks_sha`. It hashes each task line (`_TASK_LINE_RE`) without its checkbox.

`gates plan record` refuses when either digest moved since the round opened. `gates plan status` reports `green_round_moved` from them, and the stored classifier verdict is keyed on them.

The preflight store keeps per-task digests (`_preflight_task_digests`). Each one combines:

- the task's line with its tag;
- its declared rewrites at `HEAD`;
- `_preflight_change_wide`: design, spec deltas, test rules and runner.

`_preflight_stale` compares these with `digests.json` to split the brief into stale and kept tasks.

`gates plan check` (`_plan_check_findings`) reports each `rewrites:` path absent at `at`, which is `HEAD` or the `--against` ref. The handoff (`_tests_handoff`) checks the same path at `HEAD` of the branch it runs on, which in a lane is the change branch.

## Decisions

### D1. Sub-bullets and supporting files enter `tasks_sha` and the preflight digests, not the approval digest

**A task's block.** The block is the lines indented under the task line: the non-blank lines that follow the task line and are indented deeper than it. It ends at the first of:

- the next task line;
- a heading (a line starting with `#`);
- a non-blank line indented no deeper than the task line.

The block is not only sub-bullets: a wrapped continuation line or indented prose under a task belongs to it too, and rewording one moves that task's digest. Each block line is stripped of surrounding whitespace, then a ticked checkbox after a list marker is normalised:

```python
line = re.sub(r"^([-*+]|\d+[.)])\s+\[[ xX]\]", r"\1 [ ]", line.strip())
```

So `- [x] asserts A` and `-   [ ] asserts A` both hash as `- [ ] asserts A`, and neither ticking nor re-indenting moves the digest. A line with no list marker is hashed as stripped.

A new pure helper returns `{task id: [block lines]}` in file order:

```python
_task_blocks_text(text: str) -> dict[str, list[str]]
```

**The change's supporting files.** These are the files git's index lists under `openspec/changes/<change>/` (`git ls-files -z -- openspec/changes/<change>/`: tracked or staged), read from the working tree, that exist as regular files, except:

- `proposal.md`, `design.md` and `tasks.md`;
- `specs/**/*.md`;
- any path with a component that starts with `.` (this excludes `.openspec.yaml`).

Untracked and git-ignored files are excluded. They are not in the commit the approval binds, so `gates tests adopt` on the change branch, which computes the same digests, would see a different set and stale every task. A planner stages a new supporting file (`git add`) for it to count, which the issue's own case ("a staged feature file") already does.

Not only `features/`: whatever a schema stages in the change directory is plan content that checkers read. A new helper returns these files sorted by POSIX relative path:

```python
_change_supporting_files(root: Path, change: str) -> list[Path]
```

**`_plan_tasks_sha`.**
- After each task line's update, when the task's block is non-empty, it adds `block <id>\n` followed by each line plus `\n`.
- After all tasks, for each supporting file, it adds `file <rel>\n`, the file's bytes, then `\n`.
- A `tasks.md` with no line indented under a task line, in a change without supporting files, hashes byte-for-byte as before. Rows already in ledgers stay comparable.

**`_preflight_task_digests`.**
- Each task's hash adds its own block the same way, after its line and before its rewrites. Only that task goes stale when the lines under it change.
- `_preflight_change_wide` adds the supporting files after the spec deltas, in the same `rel` + bytes form it already uses. Every task goes stale when a feature file changes, because a supporting file is not attributable to one task.
- Both additions are skipped when empty, so existing `digests.json` files stay valid for plans without them.

**Not the approval digest.** `_approval_sha_worktree`, `_approval_sha_ref` and the batched reader are untouched. Adding sub-bullets or supporting files there would void every in-flight approval whose plan has them. The approval's coverage of task text is a separate question; this change does not reopen it.

`plan_sha` therefore still does not move on a sub-bullet edit. `tasks_sha` does, and `gates plan record`'s refusal reads both. Issue #226's third symptom (an edit after a round opens is not refused) is fixed by the same change.

### D2. `amendment-untested`: an added or retagged task needs a current store entry before a round opens

**When it applies.** Only under `loop.plan-preflight: run` (`_plan_preflight_mode`). Under `skip`, `_plan_check_findings` adds nothing new.

**The baseline.** `_plan_check_findings` gains a keyword parameter, `against: str | None = None`; its positional `at` stays as it is (the ref rewrites are looked up at). `_plan_check_doc` passes `against=against`, the `--against` value or `None`. `_plan_round` leaves it unset.
- When `against` is set, the baseline is `against`.
- Otherwise, it is `_resolve_merge_target(root)[0]`.

`at` cannot serve: `_plan_check_doc` passes `against or "HEAD"`, so "no `--against`" and "`--against HEAD`" would be indistinguishable.
- The finding exists only for an **amendment**: the baseline ref holds `openspec/changes/<change>/tasks.md`.
- A fresh plan (absent at the baseline), or no resolvable target, raises none. With no approved plan to compare against, nothing is "added".

**Added or retagged.** The baseline's task tags are read with `_task_lines_text` on the blob at the baseline.
- A current task is **added** when its id is absent there.
- It is **retagged** when `_oracle_label` of its oracle differs from the baseline's. A changed `rewrites:` clause counts.
- A task removed by the amendment raises nothing.

**A current entry.** The task has an entry in the store's `authored/` (`_read_holding_area`: held tests, NO-TESTS or CHARACTERIZATION), and `_preflight_stale` over the store's `digests.json` counts it as kept. A retagged task whose entry was authored for the old tag is stale, so it is reported.

**The finding.**
- Kind: `amendment-untested`. Task: the id. Path: `None`.
- Detail, in one of two literal forms. An added task carries no parenthetical:

  > task <id> is added since the plan on <baseline>, and the preflight store holds no current entry for it — dispatch the test author in preflight mode for it, ending with `gates tests handoff <change> --dry-run --task <id>`, so the amendment carries its tests or its NO-TESTS reason

  A retagged task names both labels:

  > task <id> is retagged (<old> → <new>) since the plan on <baseline>, and the preflight store holds no current entry for it — dispatch the test author in preflight mode for it, ending with `gates tests handoff <change> --dry-run --task <id>`, so the amendment carries its tests or its NO-TESTS reason

  `<old>` and `<new>` are `_oracle_label` of each side, for example `unit`, `none` or `unit rewrites: tests/test_x.py`. An untagged side, for which `_oracle_label` returns `None`, prints as the word `untagged`. `<baseline>` is the ref as resolved above (`main`, `origin/main`, or the `--against` value as given). For example: `task 1.3 is added since the plan on main, …` and `task 1.2 is retagged (unit → none) since the plan on main, …`.

- It is a finding, not an advisory. `gates plan check` exits 1 on it, and `gates plan round` opens no round on it (it runs the same findings).

**Why at round open, and why it does not deadlock.** The test author in preflight mode already authors exactly the stale tasks, and `--dry-run --task` writes that task's digest. So the remedy needs no round. That holds for a task whose `rewrites:` path exists only on the change branch only because D3 extends the change-branch lookup to the dry run, the brief and the digest; without that, the dry run would refuse the task at `HEAD` of `plan/<change>`, no digest would be written, and no round could open.

- On a full-tier amendment, the planner authors the added tasks first, then opens round 1. The round's own test author re-reads the brief and finds those tasks kept unless a later amendment moves them.
- On a light-tier amendment, which runs no test author in its rounds, this is the only point at which the amendment's new tasks get an entry. That is the hole #262 reports.

This matches #262's first sketch (a named finding in the amendment's plan round). The second sketch (a real `gates tests handoff --task` at approval) would write a ledger row off a change branch, so it is not adopted.

**Not in scope: the lane reading it.** The entry travels in the snapshot the approval binds (`x-gatedloop-preflight-tree`). `gates tests adopt` refuses once a change has a `tests-handoff` row, which an in-flight change has. So the lane still authors the amended task through `skills/tdd-apply/SKILL.md`'s sync rule (re-dispatch the author for a task whose line changed). This change makes the amendment carry its entry and its reviewed NO-TESTS reason before approval. Adopting a single amended task after a handoff is a follow-up for `docs/candidates.md`.

### D3. A `rewrites:` path resolves on the change branch as well as the base (#212)

A `rewrites:` path is looked up first on the change's own branch, then at the base (`at`). The change branch is:

1. `refs/heads/<change>`, else
2. `refs/remotes/origin/<change>`.

This is the same order `_snapshot_commit_with_tree` uses, and the first that resolves (`_ref_commit`) is used. When the path exists on either the change branch or the base, there is no finding. Otherwise, the finding and its detail are exactly today's, including the "task <creator> creates the file" clause.

**The change branch comes first** because the lane's handoff reads its own tip: the copy the preflight author is shown, and the copy the digest hashes, must be the copy the lane will rewrite. When the base and the change branch both hold the path with different content, the change branch's copy is read. The base is the fallback for a path the change branch does not hold, which covers every fresh plan (no change branch) exactly as today.

The issue offered two options. The alternative was to exempt any path an earlier task of the same `tasks.md` names. D3 is the deterministic one of the two, for three reasons:

- It asks git the same question the handoff asks: the lane's handoff reads `HEAD` of the change branch, and `_rewrite_ref` reads that branch's tip first, so whenever the change branch exists the preflight and the lane see the same blob (up to the planner's copy of the ref being current). The answer is a function of refs, not of prose.
- `_named_paths` matches any backticked path on a line, so "an earlier task names it" reads "mentions" as "creates".
- The text exemption would also pass a fresh plan whose task 1.1 creates the file and whose task 2.1 rewrites it. The handoff refuses that plan, because both tasks are authored before anything is implemented. Today's finding for that case is correct, and D3 keeps it.

The lookup applies with or without `--against`. On a `plan/<change>` branch, plain `HEAD` lacks the file too.

**One helper, five readers in preflight.** Exempting the path in the plan check alone would deadlock D2: the plan check must not warn, the preflight author must see the file, the dry run must accept it, and the digest must hash it. A new helper names the ref a rewrite is read at:

```python
_change_branch_ref(root: Path, change: str) -> str | None
    # refs/heads/<change> if _ref_commit resolves it, else refs/remotes/origin/<change>, else None
_rewrite_ref(root: Path, change: str, path: str, at: str = "HEAD") -> str | None
    # _change_branch_ref(...), when it resolves and the path exists there; else at, when _exists_at(root, at, path); else None
```

These read it through `_rewrite_ref`:

1. `_plan_check_findings`: `rewrite-absent` only when `_rewrite_ref(root, change, path, at)` is `None`.
2. `_task_oracle_problems` (~2369): its warning "declares rewrites: <path>, which does not exist in the working tree" is skipped when `_rewrite_ref(root, d.name, path)` is not `None`. Plan check turns that warning into an `oracle-warning` finding (it does not end with `_PLAN_ADVISORY_SUFFIX`), so without this the plan check would still exit 1 on `plan/<change>`. The "does not look like a test path" advisory still applies to such a path. `gates validate` reads the same warnings and gains the same exemption.
3. `_oracle_handoff_problems` gains a keyword `rewrite_fallback: bool = False`. With it set, the "does not exist at HEAD" refusal fires only when `_rewrite_ref(root, change, path)` is `None`. `_tests_handoff` passes `rewrite_fallback=dry`, so only a dry run uses it. A real handoff, the per-task restore (~6915) and placement (~7205) keep `HEAD` alone: in a lane `HEAD` is the change branch.
4. `_render_tests_brief` gains a keyword `preflight: bool = False`, which `_tests_brief` passes from `--preflight`. With it set, its "Declared rewrites" section reads each path at `_rewrite_ref(root, change, p)` and prints `(content at <ref>)` with the ref it used. The "absent at HEAD" line is printed only when that is `None`. Without `--preflight`, the brief is unchanged.
5. `_preflight_task_digests` hashes each rewrite's content at `_rewrite_ref(root, change, path)` (`<absent>` when `None`). `_preflight_rewrite_pairs` (`gates tests show` from the store) gains a `change` parameter, reads the same ref, and returns it as a fourth element: `(path, content or None, held content, ref or None)`. `_preflight_show_doc` sets each rewrite's `base` to that ref (`None` when absent) in place of the literal `"HEAD"`, and `_preflight_show`'s `--diff` uses it in its labels: `a/<path>` headers name it, and `(absent at <ref>)` / `(identical to <ref>)` replace the `HEAD` wording. When the ref is `None`, the absent label keeps saying `HEAD`.

`_preflight_task_digests` also serves `gates tests adopt`, which runs on the change branch, where `_rewrite_ref` resolves to `refs/heads/<change>`, the same tip as `HEAD`. The two agree while the change branch has not moved the file since the snapshot. When a later commit there changed it, the digest moves and adopt reports the task stale, which is right: the rewrite was authored against an older copy.

### D4. Reusable for diff-scoped review

`_task_blocks_text` is a pure function of the text. `_change_supporting_files` and the per-task digest map read only the working tree and the index (and, for a rewrite, the change branch), with no ledger or store read. `plan-loop-convergence` (#236) can then compute "what moved since round N" per task.

## Interactions

- **plan-loop-convergence (#236, later).** It will build diff-scoped lens review on the per-task digests and the block helper (D4). This change keeps `_preflight_task_digests` returning `{task: digest}` in `tasks.md` order and adds no ledger field.
- **plan-rounds-five.** It changes `PLAN_PREFLIGHT_DEFAULTS["rounds"]`, near code this change does not edit. There is no overlap.
- **lock-parity (#251).** It touches per-task `_tests_handoff` voiding and `_lock_problems`. This change edits `_tests_handoff` in one place only, the `_oracle_handoff_problems` call (adding `rewrite_fallback=dry`), and adds that keyword to `_oracle_handoff_problems`. It does not edit `_tests_handoff_dry`'s digest write. Whichever lands second rebases a one-line call.
- **ledger-field-pins.** This change adds no ledger row field.

## Migration

- A plan with no line indented under a task line and no supporting file keeps its `tasks_sha` and its preflight digests.
- For a plan with either, the first round after upgrade records a new `tasks_sha`.
- A round opened before the upgrade on such a plan refuses `gates plan record` as amended. Open a new round.
- The store's tasks with lines indented under them are listed stale once, and so is every task of a change with a supporting file.
- A preflight rewrite read from the change branch moves that task's digest once: where its file was absent at `HEAD` before, and also where `HEAD` and the change branch both hold the file with different content, since the change branch is read first.
- No approval moves.
