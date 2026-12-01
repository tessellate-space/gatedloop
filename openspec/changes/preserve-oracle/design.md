# Design

## Context

See proposal.md, Why. Five facts in the shim at the base shape the approach:

- **The tag parser accepts one or two words.** `_oracle_body_parse` reads `<gate>`, `<gate> characterization` or `none`, then an optional trailing `rewrites:` clause. `_oracle_label` renders the parsed oracle. That label feeds the approval digest (`_oracle_tag_pairs`) and is how `_oracle_drift_problems` names tags. The drift check compares the parsed dicts.
- **A NO-TESTS task already places nothing.** `_tests_place` records an empty placement for a task in `state["no_behaviour"]` and says no red run is required. Condition 3 of `_lock_problems` skips a placement with no paths, and the in-flight check accepts a task that has a `NO-TESTS` reason.
- **The lock pins only this change's handed-off paths.** Condition 1 of `_lock_problems` reads the paths in `tests-placed` rows. A pre-existing test that no task handed off is not pinned, which is issue #217.
- **Each task records its starting tree.** `gates task start <N.M>` appends a `task-start` row whose `tree` is `git write-tree` of the index at that moment. `_latest_task_start` returns the latest one for a task, and `_current_task_after_handoff` names the task in flight from it. Every `gates run` row records `tree` the same way, after the run. `_normalize_tree` strips `.gatedloop/runs/` so that a ledger row never changes the tree a marker compares.
- **"Is this a test path?" already has an answer.** `_is_test_path(rel)` is true when a directory is one of `test`, `tests`, `spec`, `specs` or `__tests__`, or when the file's stem has a `test`, `tests`, `spec` or `specs` token bounded by `.`, `_`, `-` or an end. The brief's "Where tests live" and `gates validate`'s `rewrites:` warning both use it. The manifest has no test-path key. The only path glob it has that names tests is `acceptance.match`.

## Goals / Non-Goals

**Goals:** a refactor task can declare in the plan that it preserves behaviour. The lock then makes that claim checkable at the commit, at the merge head and at the forge, exactly at the commit and by gate and task under `--ref` (D5). It needs no configuration beyond the tag.

**Non-Goals:**
- locking pre-existing tests for tasks that are not tagged `preserve`. That would change the meaning of every existing tag and is not opt-in;
- a new manifest key for test paths (D3);
- letting a preserve task add characterization tests (D2);
- judging whether the refactor really preserves behaviour beyond the declared gate. The gate is the oracle, and the per-task convention review still reads the diff.

## Decisions

### D1. `preserve` is a modifier word in the tag

Syntax: `[oracle: <gate> preserve]`. It takes the second-word slot that `characterization` uses, so the two cannot be combined. A refactor that needs green-first guards puts them in an earlier task. `preserve` cannot carry `rewrites:`. The parser reports that combination with its own reason, "a task that preserves every test rewrites none", as it does for `none rewrites:`. `none preserve` is malformed, because `none` takes no second word. `preserve` is a modifier only in the second slot: a one-word `[oracle: preserve]` still names a gate called `preserve`, as it does today, so no tag that parses today parses differently.

The parsed oracle gains `"preserve": True`, and only when the modifier is present, so a parsed tag without it compares equal to the same tag before this change. `_oracle_label` renders `<gate> preserve`. Because the digest is built from the label, a plan without the modifier hashes exactly as before, and a modifier added or dropped on the target voids `check-implement` until it is re-attested. The drift check compares whole oracles, so a modifier added on the change branch is refused at the handoff, at the commit and under `--ref`. `NON_ORACLE_GATES` applies unchanged, so a preserve task's gate cannot be `ci`. `ORACLE_TAG_SYNTAX`, which `gates validate` prints for every malformed or missing tag, becomes exactly: ``[oracle: <gate>], [oracle: <gate> characterization], [oracle: <gate> preserve] or [oracle: none], a gate other than a preserve one optionally ending `rewrites: <path>[, <path>]...` ``.

Alternative considered: a separate `[preserve]` span, or a `preserve:` clause naming the paths to keep. Both were rejected. The approval digest covers only the tag (task-oracle D9), and a clause of paths would ask the plan to list what the lock can already compute.

### D2. A preserve task refuses every test-path change, additions included (open question a)

The issue asks whether `preserve` may add test files. **It may not.** Every test path the task changes (D4) is refused, whether it was modified, deleted or added.

- **Only the author writes tests.** That is the guarantee the lock exists for: "authored before implementation, by an agent that does not implement it". A test added during a preserve task would be written by the implementer, in a task with no handoff for it, and the lock would pin nothing about it. Allowing additions would open a second, unreviewed way to add tests.
- **Characterization tests already have a home.** An earlier task tagged `[oracle: <gate> characterization]` gets authored, reviewed and placed tests that must pass green first and are then locked. Those tests are committed before the preserve task begins, so this task's lock protects them too. The issue's own fallback, a separate `[oracle: unit]` task, is this route with the right modifier.
- **One rule is simpler to check and to explain.** Allowing additions would require git rename detection to tell a new file from a moved one, since a rename is a deletion plus an addition. Without additions, "the task changes no test path" is one rule with no exceptions to it.
- **Rejection test.** Refusing everything makes the claim enforceable. Allowing additions enforces nothing and weakens an existing guarantee.

If adopters report a real case, such as a snapshot file regenerated by a refactor, the answer is a plan amendment that tags that task differently. Silently allowing it is not the answer.

### D3. A test path is what the shim already recognizes; no new key (open question b)

The issue asks whether test paths come from the project's test globs in `.gates.yaml` or from a new setting. `.gates.yaml` has no test globs, so the real choice is between reusing the shim's existing knowledge and adding a key. **Reuse it.** A path counts as a test path when any of these holds:

1. `_is_test_path(path)` is true;
2. the change's ledger names it, as a `base` key of any handoff row or a path in any `tests-placed` row;
3. it matches the manifest's `acceptance.match`, through the same `_matches` the surfaces use.

A path under `.gatedloop/` (`STATE_PREFIXES`) or `openspec/` never counts. The glob comes from the manifest `_tests_check(m, root, args)` already loaded, the working tree's `.gates.yaml`, in staged mode and under `--ref` alike. The lock reads no manifest today, so `m` is threaded through: `_tests_check` passes it to `_tests_check_problems` and `_tests_check_ref`, and they pass it to `_lock_problems` (and, under `--ref`, through `_lock_at_commit`) as a new keyword parameter `m=None`. `_lock_at_commit`'s other caller, `_publish_tests_status` (the `gatedloop/tests` status), loads the working tree's manifest with `load_manifest` and passes it the same way, so the forge status and `--ref` judge the same test paths. The `acceptance` block check now inline in `_errors` moves into a helper, `_acceptance_problems(m)`, which returns the same messages. `_errors` and the lock both call it, so the lock repeats `gates validate`'s message word for word. The lock reads `acceptance.match` lazily, only where 4a is judged: in staged mode when the task in flight is a preserve task, and under `--ref` for each preserve task checked at the ref. Today the lock never reads the `acceptance` block, so an eager read would add a failure path to every commit hook, for example on an `acceptance` block the old code never parsed. For a change with no preserve task the block is not read at all. Neither is it read for a commit of a task that is not tagged `preserve`, for a preserve task not yet in flight, or for one not yet checked at the ref. Where 4a is judged, a malformed `acceptance` block is refused loudly. The lock fails, naming the preserve task being judged (under `--ref`, each checked preserve task) and repeating the message `gates validate` gives for that block, because a test glob the lock cannot read would otherwise leave acceptance files unguarded without a word. A manifest with no `acceptance` block adds no paths. The ledger paths of source 2 come from the working tree's ledger in staged mode and, under `--ref`, from the ledger that the commit being judged (C, D5) carries. An unreadable manifest fails before the lock runs, as it does today. The plan's artifacts are not tests. Running `_is_test_path` over `openspec/specs/**` would class every spec as one, and those files are hook-denied during implementation anyway.

The predicate is `_counts_as_test_path(path, ledger_paths, acceptance_glob)`, next to `_is_test_path`. `_is_test_path` itself is unchanged, so the brief and the `rewrites:` warning behave as before.

Why not a key:
- **The tag is already the opt-in.** A preserve task should work in a project that only adds the tag. A required key would make the first use fail, and a key with a default is just the heuristic under another name.
- **The failure modes are unequal, and the heuristic errs the safe way.** A false positive (a source file named `spec_parser.py`) is refused loudly at the commit, and the remedy is clear: tag that task differently. The `gates validate` warning (D6) catches the common case at plan time, when the task's text names the file. A false negative (a CamelCase `FooTest.java` outside any `test` directory) is a silent gap. Two sources close the gap without configuration: Java and Kotlin keep tests under `src/test/`, and the change's own handed-off paths count whatever their names.
- **Rejection test.** A test glob is a binding of the adopter's layout. It is legitimate, but only worth adding when a real miss shows the heuristic is not enough. It goes in `docs/candidates.md` as `tests.match`, with the reason it waits: no reported miss yet.

### D4. The lock gains two in-flight conditions for a preserve task

In `_lock_problems`, staged mode (no `at`): when the task in flight (`only`, or `_current_task_after_handoff`) is tagged preserve in the evaluated tree, and something other than state is staged:

- **4a, no test path changed.** The task's changes are read from commits and the index, never from the `task-start` tree: a sync merge of the target after `task-start` would otherwise be charged to the task. S is the last first-parent commit that ticks another task, or the walk's seed (`_task_completion`, walked to `HEAD`). A walk that cannot run refuses, as D5 states. The task's changes are those of each first-parent commit after S up to `HEAD`, each compared with its own first parent, plus the staged map compared with `HEAD`. At a merge commit, a path whose blob equals the merge's second parent's is the target's change, not the task's, and is dropped. A conflict resolution, a blob equal to neither parent, is the task's. A commit made while `MERGE_HEAD` exists is the sync merge itself: 4a and 4b do not apply to it, and the walk judges its resolutions at the task's next commit. For each path that counts as a test path (D3) and is changed (its blob differs, or it exists on one side only), add one problem. A problem found in a commit after S names that commit's short sha; one found in the staged part names no commit. It names the path, the task, the kind (`modified`, `deleted` or `added`) and the route: restore it, or, if the refactor cannot keep the test, HALT `weak-spec`, because the plan's claim that the task preserves behaviour is wrong. An added path's message also says that characterization tests belong in an earlier `characterization` task. If git cannot list a tree it must read, the lock refuses, naming the task and the commit, as `_staged_blobs` does.
- **4b, a green run on the task's tree.** The lock looks for a row after the task's latest `task-start` row for which `_gate_verdict_row(r, task, gate)` holds, `exit == 0`, and `_normalize_tree(row["tree"])` equals `_normalize_tree` of the staged tree (`_write_tree`). Without one, it names `gates run <gate> --task <N.M>`, run with the task's changes and its tick staged. No red run is required, as for `none`.

A preserve task with no `task-start` row cannot be in flight: `_current_task_after_handoff` derives the task in flight from that row. Under `--task <N.M>` with no such row, 4b reports that `gates task start <N.M>` was never recorded. 4a still judges the task's changes from S.

Existing conditions are unchanged. A preserve task's placement is empty, so conditions 1 to 3 have nothing of its own to check. Condition 1 still pins every path an earlier task placed.

### D5. `--ref` checks each preserve task at the commit that ticks it, from commits only

`gates tests check --ref` runs where only commits exist, such as a fresh clone at the forge. The trees that `task-start` and `gates run` rows record are raw `git write-tree` objects of the index, and no commit carries them, so `--ref` never reads them. The maintainer settled this question, raised by `gatedloop.implementability #1`, on #223: both conditions are derived from commits, and no ledger field is added.

`_task_completion` already walks the branch's first-parent commits and records `tick_at[task]`, a walk index. `_Completion` gains `commits`, the walked shas, so a reader can turn an index into a commit. `_lock_completion` walks whenever the evaluated `tasks.md` has a preserve task (today it walks only when a halt or defect row exists).

With `at`, for each preserve task checked at the ref and ticked by a walked commit C:

- **4a, from commits.** The start is S, the last walked commit before C that ticks another task, or the walk's seed when there is none. 4a applies D4's rule with C in place of `HEAD` and no staged part: the changes of each walked commit after S up to C, each against its own first parent, with what a sync merge takes from its second parent dropped. The test paths of D3 come from the ledger C carries. Apart from a sync merge's changes from the target, every commit between S and C belongs to this task, because done ⟺ committed puts each task's work in the commits up to its tick. A ledger-only commit (a halt or defect row) changes no test path. If git cannot list a tree the check must read, the check refuses, naming the task and the commit, as other `--ref` failures do (`_ForgeRefusal`).
- **A walk that cannot run refuses.** Today `_task_completion` falls back to `[sha]` when no merge target resolves or `git merge-base` or `git rev-list` fails. That fallback would record no tick, so every preserve task would be skipped, and in staged mode S would become `HEAD`. `_Completion` therefore also records `walked`, true when the walk ran: the target resolved, and `git merge-base` and `git rev-list` exited 0. A walk that ran but found no commits is not a failure. It is the normal state when a preserve task is the change's first task, because handoff, placement and `gates task start` commit nothing. S is then `HEAD`, and the task is judged on its staged changes alone. A failed walk refuses, scoped to where a preserve condition would be judged. In staged mode it refuses only when the task in flight is a preserve task, naming that task and `HEAD`. A commit for a non-preserve task in the same plan is unaffected. Under `--ref` it refuses only when a preserve task is checked at the ref, naming that task and the ref. A preserve task not yet checked is not judged ("A preserve task not yet ticked"). Under `--ref`, a preserve task checked at the ref that no walked commit ticks is refused as well, unless the walk succeeded and the task was already checked at the seed. In a shallow clone that lacks the merge-base, the check refuses rather than passing. The fallback stays for a plan with no preserve task, which keeps D5's byte-identity.
- **4b, by gate and task.** Among the ledger rows C carries, there must be a row after the task's latest `task-start` row for which `_gate_verdict_row(r, task, gate)` holds and `exit == 0`. No tree is compared.

**The forge weakness, stated.** Under `--ref`, 4b proves that a green run of the gate happened during the task. It does not prove the run was on C's tree. Exactness is enforced locally: the commit hooks run the staged-mode 4b (D4), which compares the normalized trees. This matches what `--ref` already does for the red-before-green and first-run-green checks, which also match a row by gate and task only. Making every one of those checks tree-exact at `--ref` is follow-up issue #231, outside this change.

A change with no preserve task is untouched: `_lock_completion` walks only as it does today, and `gates tests check --ref` writes the same bytes and exits with the same code as 0.13.0, so step 1 of `gates merge` is unchanged for every change in flight. Because `acceptance.match` is read only for a preserve plan (D3), that holds even for a manifest whose `acceptance` block the new code could not parse. Task 2.2 pins this against the 0.13.0 shim itself, extracted from the `v0.13.0` tag. The tag is present wherever `ci` runs: a local clone has it, and `.github/workflows/gatedloop.yml` checks out with `fetch-depth: 0`, because `scripts/release check` already reads the `v*` tags.

A task ticked at the walk's seed (index 0, before the branch) is not checked, as D2 of `unblock-authored-lock` already treats it. Problems name C's short sha, as the other `--ref` conditions do.

Alternatives considered:
- comparing the ref's whole tree with the start tree. Rejected, because a later task with authored tests legitimately changes test paths after the preserve task is done;
- a ledger field holding the normalized tree, so 4b stays exact at the forge. Not taken: the maintainer kept the ledger unchanged and moved exactness for every oracle check to #231.

### D6. The brief, the handoff, placement and validate learn the tag

- `_oracle_brief_line`: "preserve on `<gate>` — no tests: write the task's NO-TESTS reason and nothing else; the implementer must keep every test path unchanged and `<gate>` green".
- `_oracle_handoff_problems`: a preserve task is handled like `none`. Tests or `CHARACTERIZATION` are refused, naming the task, the tag and "the plan says it places no tests". `NO-TESTS` is accepted, and the gate-tagged "requires tests" refusal does not apply to it.
- `_tests_place`: for a NO-TESTS task whose tag is preserve, the message after "nothing to place" says that no test path may change from the task's start and that `gates run <gate> --task <N.M>` must pass with the task's changes staged.
- `_task_oracle_problems`: for a preserve tag, it warns about each path in the task's text that `_PATH_SPAN_RE` captures (backticked) and that `_is_test_path` classes as a test. This is the plan-time sight of D3's false positives. It uses only the heuristic, because at plan time the ledger is empty and the manifest's glob could be read but adds little.

### D7. The prompts, the rule and the adoption item

- `agents/test-author.md` §1 and §4: a `preserve` task gets a `NO-TESTS` reason only, and the handoff refuses anything else. A guard the refactor needs is a question for §6, not a test in that task.
- `skills/tdd-apply/SKILL.md` 5c, 5e and 5f, and `agents/tdd-implementer.md`'s per-task bullet: for a preserve task, place nothing, never touch a test path, stage the task's changes and its tick, then run `gates run <gate> --task <N.M>` green before the commit gate. 5e gains one sentence: for a preserve task, the green run counts only on the staged tree, so stage the task's changes and its tick before it, as under `loop.ci-at: ready`. If an existing test must change, the task does not preserve behaviour: discard and HALT `weak-spec` with detail `preserve <N.M>: <path> — <why>`. Add that row to the halt table in `agents/tdd-implementer.md`, the only halt table; `skills/tdd-apply/SKILL.md` has none.
- `rules/plan-lenses.md`: `gatedloop.zero-decision` check #3, **An oracle tag does not fit its task.**, gains a clause: "a task tagged `preserve` changes behaviour; or a refactor task whose plan states it changes no behaviour is not tagged `preserve`". `gatedloop.implementability` gains check #5, **A preserve task touches a test.**: "A task tagged `preserve`, by the work the plan names for it, edits, adds or deletes a test path."
- The `### task-oracle-tags` rule and `templates/rules-doc.template.md` gain the clause: "`[oracle: <gate> preserve]` (a refactor: no tests, every existing test unchanged, green on that gate)". `gates conventions sync` regenerates `openspec/config.yaml`.
- `adoption/catalog.json` gets an item `preserve-oracle` (`since: 0.14.0`, `decision-only`, applying when `loop.task-oracle` is declared). **Each oracle-tag item's confirm text carries only its own clause**, so confirming one item never opts the adopter into another's rule text (the maintainer's opt-in rule). `test-rewrites`' detail is a literal in the catalogue. It stays as it is, with no preserve clause, although the template's whole line now carries one, and its test asserts that `preserve` is absent from it. `preserve-oracle`'s detail tells the adopter to add one clause to their oracle-tag line: the clause above, worded exactly as the template words it, with no `rewrites:` text. It adds two sentences:
  - "If your own tooling parses `[oracle: …]` tags, `preserve` is a second-word modifier like `characterization`: update any rule that classes a tag as red-first or relaxed." Scripts outside gatedloop that class a tag as red-first when its first word is not `none` and `characterization` is absent would class a `unit` → `unit preserve` retag as red-first, not relaxed. That is a silent gap rather than a halt, so the item names it.
  - "Don't tag a task `preserve` until every session that runs this project's loop has restarted on 0.14.0 after `/plugin update`: a 0.13.0 session reads the tag as malformed and halts at `gates validate`."

## Risks / Trade-offs

- [The heuristic misses a test path] → a silent gap for that path only. The change's own handed-off paths and `acceptance.match` count regardless of names. `docs/candidates.md` records `tests.match` for the first reported miss.
- [The heuristic flags a source file] → a loud refusal at the commit. The `gates validate` warning shows it at plan time, and the remedy is a retag through the plan.
- [A 4b run on a stale tree] → refused, by design. The implementer re-runs the gate after its last staged edit, which tdd-apply's "stage first" order already makes the normal path.
- [A mixed-version adopter halts] → a plan tagged `preserve` and approved by a 0.14.0 session halts a lane still running 0.13.0 at `gates validate`, which reads the tag as malformed. The `preserve-oracle` item's detail and the CHANGELOG note both say not to tag `preserve` until every session has restarted on 0.14.0 after `/plugin update`. This is the same upgrade note `rewrites:` carried, and the docs say so.
- [A sync merge lands during a preserve task] → what it takes from the target is not charged to the task (D4, D5), and a conflict resolution is, because a resolution is the lane's own edit.
- [Under `--ref`, a green run is matched by gate and task, not by tree] → declared parity with the existing red and first-green checks. The commit hooks enforce the tree locally, and #231 tracks tree-exact rows for every check.
- [The completion walk now runs for plans with preserve tasks] → two blob reads per branch commit, only for those plans.

## Migration Plan

Additive. A plan without `preserve` hashes, hands off and locks exactly as before. Rollback is a revert. A plan already using the tag then fails `gates validate` loudly rather than losing its check.
