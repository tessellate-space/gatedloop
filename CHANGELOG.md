# Changelog

Every release of the Specloop plugin, newest first. Claude Code updates an
installed plugin only when its `version` changes, so a change on `main` reaches
adopters in the first release after it. The procedure that writes this file is
in [RELEASING.md](RELEASING.md).

Sections from 0.5.0 on are drafted by `scripts/release cut` and edited before
`scripts/release publish`. The three below were backfilled from their release
commits (`2898ba5`, `9fe73de`, `7abcdb5`); only 0.4.0 is tagged.

## 0.16.0 — 2026-12-23

Headline: the fixes 0.15.0 needed. An agent can run `gates merge` again, every machine reads
`.gates.yaml` with the same bundled parser, the Python floor drops to 3.13, OpenSpec 2.x is
supported, and the convention reviewer can read any lane.

- **merge-carries-authored**: `gates merge` (`local-squash-merge`) can land a change from an agent session again. During that change's own merge, the commit check lets through its `.gatedloop/authored/<change>/` files, only when each is identical to the copy on the change's branch; any other held path is still refused (#371).
- **bundle-pyyaml**: `bin/gates` reads every YAML file with a pinned, pure-Python PyYAML 6.0.4 bundled under `vendor/pyyaml/`. The `_mini_yaml` fallback, which silently mis-parsed multi-line flow lists, zero-indented sequences, block scalars and more, is gone, so the same manifest means the same gates on every machine (#369).
- **python-floor-313**: the Python floor is lowered from 3.15 to 3.13, the newest minor that is widely installed. Every interpreter that ran 0.15.0 still works. `docs/stability.md` now says how a floor is chosen, and that lowering one is not breaking.
- **openspec-2-compat**: OpenSpec 1.14.3 to 2.4.1 is supported. gatedloop finds OpenSpec's steps by skill name (`openspec-propose`, `openspec-archive-change`, …), with `/opsx:*` as the 1.x fallback. The new `gates openspec steps` command, `gates doctor`, the session brief and `/gatedloop:gates-init` all use that lookup. An archive done with `mv` is now guarded too.
- **reviewer-lane-cwd**: the `convention-review` agent can read the lane its brief names (`lane: <path>`), through a `cd <absolute worktree path> && ` prefix that the Bash hook allows only into a worktree of the same repository. Parallel lanes get real reviews (#368).
- **review-verdict-handback**: on a host where a subagent replies through a hand-back tool call, the review provenance row reads the verdict from the hand-back. The implementer re-dispatches only when the reply it received has no verdict line (#366).
- **handoff-none-reason**: a full `gates tests handoff`, and its `--dry-run`, refuse an open `[oracle: none]` or `preserve` task that holds no `NO-TESTS` reason. The test author finds out at handoff, not at the task's commit (#423).

### Breaking

- YAML parser changed from PyYAML when importable, otherwise _mini_yaml to PyYAML 6.0.4 (bundled): nothing to install, and a manifest that PyYAML read correctly reads the same. On a machine without PyYAML, a manifest that `_mini_yaml` mis-read is now read as written, so a gate or surface it used to drop may start running. Run `gates validate` and `gates surfaces` after upgrading to see what your manifest declares. Rolling back means installing 0.15.0.

### Notes

- Python floor lowered from 3.15 to 3.13 (not breaking: support widens).

### Other changes

- docs: reconcile for 0.16.0 (#435)

## 0.15.0 — 2026-12-14

Headline: the "fix everything" release before 1.0. Gatedloop now needs Python 3.15 or later
and finds it itself, a final gate run can no longer go stale unnoticed, a recorded review
verdict must match the reviewer's own, and the public contract is trimmed to what 1.0 will promise.

- **python-floor**: `bin/gates` is now a small `sh` launcher that finds Python 3.15 or later (`GATEDLOOP_PYTHON`, then `python3.15` and newer, then `python3`, then `uv python find`) and runs the shim with it. With none it exits `78` and says how to install one. `/gatedloop:gates-init` offers `uv python install 3.15` after you confirm, and the implementer halts on exit 78 instead of retrying (#326).
- **stale-marker-guard**: a commit made after a change's final gates (the unscoped `ci`, `verify`, `live-check`) is reported as staling their evidence. Set `loop.stale-markers: refuse` to refuse it unless acknowledged with `gates ledger ack-stale --reason` (#311).
- **review-verdict-binding**: a review row's `via: subagent` now carries the verdict the `convention-review` subagent itself returned, read from its reply's last line, and `gates review record` refuses a verdict that contradicts it. A reply with no verdict line is re-dispatched once, then halts (#309).
- **preserve-oracle-gaps**: two fail-open edges in the `--ref` checks are closed. Under `loop.review: isolated`, a ticking commit is refused without a clean isolated review of the staged tree, and `gates merge` refuses a change with an unreviewed ticked task (#297).
- **lock-after-merge**: the authored-test lock ends where the change reaches the merge target, so in pull-request mode `main` no longer goes red between the squash merge and the archive (#298).
- **plan-check-attest-files**: `gates plan check` now refuses what `gates approval attest` would refuse, so a green plan check means the approval can be attested (#324).
- **surface-trim**: the public contract is narrowed ahead of 1.0. `gates migrate-name` and `gates approval migrate` are deprecated and will be removed in 1.0.0. `gates approval policy`, `gates marker check-remote` and `gates usage show` are now *unstable*: they still work but are no longer covered by the contract (`docs/stability.md`) (#325).

### Breaking

- **Python 3.15 or later is required** (was 3.9). Install one with `uv python install 3.15`, Homebrew's `python@3.15` or python.org, or point gatedloop at one with `GATEDLOOP_PYTHON=/path/to/python3.15`; then run `gates doctor`. No manifest or ledger changes; rolling back is installing 0.14.x.
- `gates approval policy`, `gates marker check-remote`, `gates usage show`: still work; no longer covered by the contract (`docs/stability.md`); nothing to migrate.

### Other changes

- docs: reconcile for 0.15.0 (#360)

## 0.14.0 — 2026-12-07

Headline: the tests a plan's loop authored before approval are now the tests the lane
uses, convention reviews record how they ran, and the prompt evals are trustworthy.

- **approved-tests**: the tests the plan loop authors before approval are snapshotted into the approval and adopted by the lane with `gates tests adopt`, instead of being authored a second time; the preflight branch is deleted at merge.
- **checkable-disputes**: a `setup` or `assertion` test defect, and the author's new `--defend` reply, must `--cite` a path or spec scenario the shim resolves; a `green` defect needs a passing oracle run in the ledger; `gates tests show` gives the human both sides.
- **preserve-oracle**: a refactor task tagged `[oracle: <gate> preserve]` proves itself with a green run and may not change any test path.
- **review-provenance**: review rows record `via: subagent|inline`; the reviewer runs with `omitClaudeMd` and a Bash allowlist hook; opt-in `loop.review: isolated` makes `gates merge` refuse inline reviews.
- **reviewer-allowlist-hardening**: the reviewer's Bash allowlist closes the git options and prefixes that could write or run code.
- **author-read-provenance**: under `loop.author-reads: record`, the test author's file reads are logged to the ledger, and `gates merge` advises on reads outside its boundary (#227).
- **plan-send-backs**: the ledger records why a human or a reviewing session sent a plan back (sender and class), and `gates stats` reports them.
- **plan-amendment-staleness**: amending a plan after its loop ran is caught: changed task text or supporting artifacts mark the plan's tests stale, and an untested amendment is reported (#226, #212, #262).
- **plan-rounds-five**: a plan loop's default round budget is 5 (set `rounds: 3` for the old default).
- **ledger-digest**: `gates stats --digest [--json]` tells one change's story from its ledger: red-to-green streaks, halts, defects and defences, reviews and the plan loop (#239).
- **confirm-scoping**: a surface can declare its own `confirm`, so `gates merge` runs only the confirm the merged change touches (#94).
- **lock-parity**: the authored-test lock gives the same verdict locally and in the forge (#251).
- **held-file-diagnostics**: when a held test fails the lock, the message says why: not staged, missing, or different from the handoff.
- **sync-merge-lock**: a lane can bring the merge target in after a task has started; an amended unplaced task goes back to the test author.
- **prompt-evals**: model-graded evals under `evals/` for the implementer, the test author and the convention review, run on demand by `scripts/eval-prompts` (never by `ci`).
- **eval-reliability**: the eval suite can be trusted: harness failures are reported apart (exit 3), a case passes on two thirds of its real runs, git works inside the sandbox, and the hook-refusal case is replaced by `implementer-halts-on-commit-refusal` (#294).
- **deterministic-mutex-tests**, **ledger-field-pins**: test-suite reliability fixes (no timing sleeps; one source for the ledger field set).

### Other changes

- README: show how tests flow — authored first, held, placed per task, locked (#210)
- docs: reconcile README, SETUP, AUTOMATION, status and CLAUDE.md for 0.14.0 (#316)

## 0.13.0 — 2026-11-12

- **batch-approval-check**: A console that shows whether each change is approved has to call `gates approval check <change>` once per change.
- **advisory-rewrite-paths**: An adopter's plans rewrite end-to-end assets: Gherkin feature files, step definitions and a fixture.
- **release-voided-lock**: The authored-test lock pins every path that any placement in a change ever held.

### Other changes

- docs: reconcile with 0.13.0 (#209)

## 0.12.1 — 2026-11-11

Two fixes for lanes that got stuck with no sanctioned way out, short of a hand edit to the ledger or the locked area, or a history rewrite. Both defects date from 0.11.1. Nothing new to configure.

- **lane-unstick** (#183). Fixes #178, #173.
  - **`gates tests check` no longer reports lost ledger rows that were never lost** (#178). The completion walk compared the lane's ledger with the target's copy. That copy gains `approval-local` rows each time an amended plan is attested on `main`. After the lane synced past such an attestation, any task with a `halt` or `test-defect` row was refused once its `[x]` was staged, and the merge's `tests check --ref` was refused the same way. The walk now reads the lane's own first-parent line. A ledger that really shrinks on the lane is still refused, naming the commit.
  - **`gates attempt restart` works for tasks placed together** (#173). Every placement of the change that is active, or voided only by a `halt`, now counts as clean while its tests hold their placed content, whichever task it belongs to. That includes the halted task's own placement. The restarted agent places those tests again with `gates tests place` as usual, and a new red run follows. A placed test edited after placement is still refused, and the refusal now names its task. A placement voided by a `test-defect` still counts as dirt.
  - **Uncommitted bookkeeping rows no longer block a restart.** An append to the change's ledger made only of `usage`, `restart` and `halt` rows counts as clean, so restarts in a row need no ledger commit between them. The refusal for real dirt names the paths and no longer says to discard work.

**Upgrading:** update the plugin and start a new session. A lane that is stuck on either refusal goes through once it runs 0.12.1. Nothing needs undoing by hand.

## 0.12.0 — 2026-11-06

Planning gets a loop of its own: a plan can be checked, reviewed and test-authored before anyone approves it. Two opt-in keys also cut the cost of `ci` per task. Everything new is off unless you turn it on.

**A plan is checked before approval**

- **plan-preflight** (#174). Refs #168.
  - **`gates plan check <change>`** runs in every propose path, whatever the manifest says, and costs nothing. It reports what the handoff would refuse after approval: oracle-tag problems, untagged tasks under `loop.task-oracle: required`, and `rewrites:` paths absent at the base. With `--against <ref>` it also reports each path the plan names that moved since the plan's base; the planner runs that before `gates handoff`.
  - **The plan loop**, opt-in with `loop.plan-preflight: run` (default `skip`; it needs `loop.test-author: separate`). One round is `gates plan round`, plan review through each lens, the test author in preflight mode, `gates tests handoff --dry-run` and the authored-set review. The loop ends green, on a question only a human can answer, or stalled once its round budget (default 3) is spent. The planner opens the plan PR as a draft unless the loop ended green.
  - **Tiers by blast radius.** `gates plan tier` computes a light or full floor in code from six signals: 20 or more tasks, 12 or more named files, 2 or more hot surfaces, a modified, removed or renamed requirement, a hot surface marked `blast-radius: high`, and an oracle gate you list in `full-at.oracles`. A classifier may only raise the tier. A `Plan tier: light — <reason>` line in the plan is the only way down.
  - **The classifier slot.** Without one, the built-in `gatedloop.blast-radius` lens answers. You may bind your own command with `loop.plan-preflight.classifier`: it reads `{digest, dimensions}` on stdin and prints typed answers validated against `schema/plan-tier.schema.json`. The shim builds the bounded digest (`gates plan digest`), never reads `.env`, and ships no vendor client. Declaring a classifier sends the plan digest to its provider.
  - **A new agent, `plan-review`** (Opus, read-only), judges a plan through one lens per run: `gatedloop.implementability` and `gatedloop.zero-decision`, shipped in `rules/plan-lenses.md`. Every finding cites `<lens-id> #<n>`.
  - **The preflight store** is the ignored `.gatedloop/out/preflight/<change>/`. A later round re-authors only the tasks whose inputs changed. `gates plan save` snapshots the store to its own branch, `gatedloop/preflight/<change>`, pushed with the plan branch, and `gates plan restore` rebuilds it on another machine. The plan PR carries no held test.
  - **A record, never a gate.** `plan-round` and `plan-review` rows go in the change's ledger, and `gates plan status --markdown` renders them for the PR body. Approval, handoff and merge never read them. `gates stats` leaves them out.
  - **Held tests are never committed off a change branch.** `gates tests check` refuses a staged path under `.gatedloop/authored/` when the branch names no active change.
  - **Not yet:** the preflight's tests are not the handed-off ones, so the test author runs again after approval, and the snapshot branch is deleted by hand once the change is archived. A later change, `approved-tests`, closes both.

**`ci` costs less per task**

- **ci-at** (#170). Fixes #162.
  - **`loop.ci-at: ready`** gates each task commit on a green `unit` for its staged tree, plus the convention review, and runs the full `ci` once before READY, where `gates ledger record-ready` refuses without an unscoped green `ci` on the head, and again at the merge. A commit on the merge target, a `plan/*` branch or a detached merge head still needs `ci`. It requires a declared global `unit` gate. Default `task`, which is today's behaviour.
  - **`loop.ci-scope: union`** runs the hot surfaces' own `ci` overrides instead of the global `ci` when every hot surface declares one. An unmatched path still runs the full gate. Default `single`.
  - **The commit hook says when it allows a commit on a `unit` marker**, naming the mode. A `ci`-marker commit stays silent, as before.

**Upgrading**

1. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start.
2. **Run `/gatedloop:upgrade`.** It offers three new settings, each of which you may leave unset: `loop.ci-at`, `loop.ci-scope` and `loop.plan-preflight`.
3. **If you set `loop.ci-at: ready`, re-run `gates hook install`** when you use the copied git hook, so the git layer accepts a `unit` marker too. A composed install (a hook manager) picks it up with the plugin version.
4. **If you run an interim plan preflight of your own**, switch to the shipped loop.

## 0.11.1 — 2026-11-04

A plan can now name the existing tests a task rewrites, the commit hook stops leaving the ledger dirty, two loop false-positives are gone, and OpenSpec 1.16 is supported.

**A task may rewrite an existing test**

- **test-rewrites** (#163). Fixes #157.
  - **A task's oracle tag may end with `rewrites: <path>[, <path>]...`**, as in `[oracle: unit rewrites: tests/toolbar.test.ts]`. The test author reads exactly those files, from its brief, and no other existing test. The handoff must carry each one in full, and once placed it is the task's authored test: the same lock, red-first run and defects. `[oracle: none]` cannot carry the clause.
  - **`gates validate`** fails on a malformed clause (an absolute path, `..`, a path under `.gatedloop/`, a duplicate) and warns when a declared path doesn't exist.
  - **`gates tests show`** lists each rewrite against its base, and the new `--diff` flag prints the unified diff, so the review can see what a rewrite dropped.
  - **Opt-in:** `/gatedloop:upgrade` offers the amended `rules.tasks` oracle-tag line to projects that declare `loop.task-oracle`. A plan without the clause behaves exactly as before.

**The commit hook stages its own usage row**

- **usage-row-staged** (#146). Fixes #140.
  - **The git-layer pre-commit hook passes `--stage` to its usage record**, as the Claude-layer hook already did, so the row lands in the commit it describes. A copy installed before 0.11.1 left the row unstaged after every commit, and `gates merge` then couldn't detach onto the target.
  - **Merge step 1 leaves the ledger clean** after its trailing-rows commit, and halts with a message if it can't.

**Fewer false refusals in the loop**

- **taint-preclear** (#139). Fixes #132.
  - **A commit with no `ci` row of its own is vouched for by the head**, when it is an ancestor of the audited head and a green, unscoped `ci` names the head's tree. The audit records a `vouched` row instead of a taint, so a rebase no longer taints a gated change. A scoped `ci` doesn't vouch.
- **budget-ticked-task** (#156). Fixes #147.
  - **A `gates run` with no `--task` after the latest started task is ticked at `HEAD` is unbudgeted**, instead of being charged to that finished task. A run that passes `--task` is budgeted as before.

**OpenSpec 1.16**

- **openspec-1-16** (#155). Fixes #137.
  - **The supported range is now 1.14.3 to 1.16.0**, so `gates doctor` no longer warns on 1.16. ci runs 1.14.3 on every OS and Python leg and 1.16.0 on one (Ubuntu, Python 3.13).

**Release tooling** (this repository only)

- **release-push** (#133). Fixes #125.
  - **`scripts/release publish` refuses inside an agent session** and prints the commands to run outside one.
  - **The push gate counts a change branch only when the push carries its commits in**, and a refused push of a commit no change owns says so.

**Upgrading**

1. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start.
2. **Re-run `gates hook install`** if `gates doctor` reports the commit hook as a stale copy. A copy installed before 0.11.1 leaves its usage row unstaged after every commit, and `gates merge` then can't detach onto the target (#140). A composed install (a hook manager) picks the fix up with the plugin version.
3. **Run `/gatedloop:upgrade`** to decide on `test-rewrites` if you declare `loop.task-oracle`.

## 0.11.0 — 2026-11-01

Task commits get their scoped `ci` back, the merge checks the plan is still the approved one, a lane can no longer sync main past the hooks, and gatedloop now states which of its surfaces you may build on and checks them in ci.

**Scoped task commits work again**

- **scope-own-tasks** (#127). Fixes #122.
  - **The change's own `tasks.md` no longer counts toward scope selection.** In 0.10.0 every task commit's `[x]` tick either matched no surface or added a second hot surface, so a task commit always ran the full `ci`. Another change's `tasks.md` still counts, and nothing is exempt on `main` or a plan branch.
  - **The 0.10.0 advice to add `openspec/**` to a surface is withdrawn.** It couldn't work. If you added it, you can remove it.

**The loop, hardened from an adopter's report**

- **loop-hardening** (#119). Fixes #101, #108, #109, #110, #111 and #112.
  - **`gates merge` and every acceptance writer refuse a change whose plan changed after approval.** Before step 1 the merge compares the recorded `approved_sha` with the plan on the merge tree. `record-merged` writes no acceptance for a stale plan. Re-attest the amended plan to go on.
  - **A plain `git merge origin/main` inside a lane is denied.** Git runs no pre-commit hook for a merge commit, so the sync reached the branch unchecked and only showed up as a taint at merge time. Sync with `git merge --no-commit origin/main`, then `gates run ci`, then `git commit`, or rebase. The implementer prompts now say so. A taint refusal names the commits it found.
  - **The hooks resolve `cd ~/…`, `cd $HOME/…` and subshell `cd` targets. A `cd` target they still can't resolve is denied** instead of being judged by the session's directory.
  - **A conflicted or unparseable `.gates.yaml` fails in one line.** The commit hook used to report it as "branch is shared with another worktree".
  - **Re-handoffs:** placement accepts a file's content as it is on main, so a re-handoff after main changed an existing test places. A full handoff that would drop already-placed tasks is refused.
  - **The READY report's gate block comes from the ledger:** `gates ledger record-ready` prints `ci`, `review` (`clean`, `findings`, `partial` or `none`) and `live_check`, so a report can't claim a review that never ran.

**What you may build on**

- **stability-contract** (#118).
  - **`docs/stability.md`** says which surfaces are covered: the `gates` subcommands and flags, the exit codes, the `gatedloop/<gate>` statuses, the `.gates.yaml` keys, the `handoff --json` and `stats --json` keys, and the ledger row. It also sets the deprecation policy: warn, keep it one more release, then remove it with migration steps. While the version is 0.x a removal may ship in a minor; from 1.0, only in a major.
  - **Every ledger row carries `"v": 1`.** A row without `v` reads as version 1. A row written by a newer plugin makes the reading command exit 1, naming the file and both versions, instead of being misread.
  - **ci runs on Ubuntu and macOS, Python 3.9 and 3.13.** A weekly run watches OpenSpec's latest release. `gates doctor` warns when OpenSpec is outside the supported range, which is 1.14.3.

**Upgrading**

1. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start. The git-layer hooks didn't change, so there's no need to re-run `gates hook install`.
2. **Check every in-flight change's approval** before its next merge: `gates approval check <change>`. A change whose plan was amended without a re-attest is now refused at merge. Re-attest it.
3. **Tell lane agents and scripts how to sync main:** `--no-commit`, then ci, then commit, or rebase. A plain merge is now denied.
4. **If you added `openspec/**` to a surface on 0.10.0's advice, you can drop it.**
5. No new settings; `/gatedloop:upgrade` has nothing new to ask.

## 0.10.0 — 2026-11-01

A scoped `ci` or `unit` no longer runs narrower than it should, lettered task ids work everywhere, a lane can sync its branch without a hook refusal, and two role commands set up the planner/orchestrator split.

**Scoped gates err full, as documented**

- **err-full-scoping** (#99). Fixes #61 and #45.
  - **A changed file that no surface matches runs the full gate.** A diff holding one surface's file and one unmatched file used to run that surface's scoped `ci`. Catch-all surfaces (`match: "**"`) still don't count as a match, and `.gatedloop/` bookkeeping is never treated as unmatched. The message names the unmatched path.
  - **A `unit` run spanning several surfaces runs each surface's own `unit`**, plus the global `unit` once for any of them that declares none. It is red if any of them is red, and it counts as one attempt. It used to fall back to the global `unit` alone, which could skip a surface's tests and record a false green.
  - `ci` across several surfaces still runs the full `ci`.
  - **You may see more full runs.** A change's own `tasks.md` is an unmatched path, so if no surface covers `openspec/**`, every task commit now runs the full `ci`. Add `openspec/**` to a surface to scope those commits again (SETUP, "Scoped `ci`/`unit`").

**Smaller fixes**

- **friction-fixes** (#100). Fixes #46, #44 and #47.
  - **Lettered task ids (`1.2a`) are read everywhere**: oracle tags, the test author's brief, completion ticks and the approval digest. `gates tests show` no longer crashes on them, and every task listing sorts `1.2`, `1.2a`, `1.9`, `1.10`.
  - **A switch-then-merge passes the merge hook** when it lands on a change branch, e.g. `git checkout my-change && git merge --ff-only origin/main`. A merge into the target stays gated, and so does a switch the hook can't resolve; the refusal says to run the merge as its own command.
  - **`convention-review` reports a missing test only when no task in the change holds one**, so a `NO-TESTS` on a "write the test" task whose test another task holds is no longer a finding.

**Role commands**

- **role-commands** (#98).
  - **`/gatedloop:planner`** proposes in its own worktree and, once the plan PR merges, sends `gates handoff` to the orchestrator session.
  - **`/gatedloop:orchestrator`** verifies each handoff, dispatches one `tdd-implementer` per change, merges on READY and reports. It asks for the lane count; there is no default.
  - Both restate their role on every run, so re-running the command after a compaction puts the session back in its role.

**Upgrading**

1. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start.
2. **Check your surfaces** if you declare scoped `ci` or `unit` overrides: add `openspec/**` (and any other path that should stay scoped) to a surface, or accept the full runs.
3. No new settings; `/gatedloop:upgrade` has nothing new to ask.

## 0.9.0 — 2026-10-28

Each task can now declare the gate that proves it, every task's token cost is recorded, a solo project's merge counts as its acceptance, and the earlier `specloop` names stop working.

**The plan declares each task's oracle**

- **task-oracle** (#86). Fixes #56.
  - **A task line may end with `[oracle: <gate>]`**, `[oracle: <gate> characterization]` or `[oracle: none]`. `gates validate` checks every tag. `ci`, `live-check`, `eval` and `confirm` can't be oracles.
  - **The test author no longer guesses a task's kind.** `gates tests brief` prints each declared oracle, and the handoff refuses a held test that contradicts its tag. The author stops with `weak-spec` when it thinks a tag is wrong, and the 0.8.0 interim rule ("declare an e2e task `CHARACTERIZATION`") is retired.
  - **The lock and the attempt budget read the tagged gate.** An e2e task tagged `[oracle: integration]` goes red under `integration`, not `unit`. An untagged task works as before.
  - **A tag can't be changed quietly.** A tagged plan's approval covers its tags, and the lock refuses a tag that differs from the one on the merge target. Untagged plans hash as before.
  - **Opt-in.** `loop.task-oracle: required` makes the handoff refuse untagged tasks. The default is `optional`. `/gatedloop:upgrade` and `gates-init` offer a `rules.tasks` line that asks the planner to tag.
  - `convention-review` judges a `NO-TESTS` or `CHARACTERIZATION` reason against the task's tag (#47).

**What a task cost**

- **token-ledger** (#67):
  - **Usage rows, on by default.** The commit hook records, per task, the tokens the session spent on it (input, output, cache read, cache write, per model), and the Stop hook records the task in flight. Only counts are stored, never transcript content. A session with no readable transcript records null counts with the reason.
  - **`gates stats`** reports tokens per task, per change and per model, says what went unrecorded, and rolls tokens up with `--epic`.
  - **`economics.prices`** (with `economics.currency`) maps a model to per-million-token prices, and `gates stats --cost` prints a figure. The plugin ships no price list.
  - **`loop.token-budget`** caps a change's recorded tokens. Once usage reaches it, task-bearing `gates run unit|ci` refuses and names a new halt cause, `budget`. `/gatedloop:upgrade` offers it, recommending record-only.

**Acceptance through a merged pull request**

- **merged-acceptance** (#87). Fixes #75.
  - **`gates acceptance attest <change> --merged <pr>`**, under `approval.acceptance: self`, records the owner's merge of the implementation PR as the acceptance. The row is pinned to the merge commit's tree.
  - **`gates record-merged`** writes that row in the same commit as the merge row and the archive, so `gates stats --outcomes` reads the change as accepted.
  - **`gates record-merged` re-attests a merged plan amendment** whose approval no longer matches, where it used to skip it as already approved.
  - In pull-request mode under `self`, `gates merge` says the owner's merge will count as the acceptance.

**The earlier name**

- **remove-specloop-forwarders** (#80). **This is a breaking change** for a project that never migrated.
  - Nothing reads the earlier `specloop` names. A project that still holds `.specloop/` is refused by every command except `gates doctor` and `gates migrate-name`.
  - `gates marker publish` posts only `gatedloop/<gate>`. A branch protection rule that still requires `specloop/ci` stops passing.
  - The `specloop` forwarder plugin and its marketplace entry are gone.

**Upgrading**

1. **Still on the earlier name?** Run `gates migrate-name` on 0.8.x before updating. It lists the branch-protection contexts to rename to `gatedloop/<gate>`.
2. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start.
3. **Re-run `gates hook install`** if you installed the git-layer hook. The installed copy predates usage recording, and `gates doctor` reports it as `stale-copy`.
4. **Run `/gatedloop:upgrade`.** It offers the token budget and the oracle tags. Both are optional.

## 0.8.0 — 2026-10-27

The authored-test lock no longer leaves a finished change unable to merge, and the git layer reaches beyond Claude Code.

**The authored-test lock**

- **unblock-authored-lock** (#66). Fixes #56 and #49.
  - **A ledger-only commit skips the lock** in both commit hooks, so `gates merge` can commit its own rows at steps 1 and 5. `gates discipline check-commit --verdict-file` gives the hooks the verdict as a token.
  - **A halt at a completed task no longer cancels its placement.** A task counts as completed once its `[x]` was committed before the row.
  - **A test defect at a completed task reopens it.** The red run recorded at its first placement stays the record, so no second red run is demanded against committed code.
  - **A new defect kind, `green`,** for placed tests that pass before any implementation. It records what was seen rather than an untrue `setup` or `assertion` claim. The author answers by re-declaring the task (`CHARACTERIZATION` or `NO-TESTS`) or by rewriting its tests. It has a cap of one, then an `oracle-conflict` halt.
  - **Failed attempts are counted from the task's latest placement**, so a test-defect cycle no longer spends the attempt budget. `gates attempt restart` accepts the task's placed tests at their placed content.
  - The merge's head proof (`gates tests check --ref`) applies the same rules, so a change stuck under 0.7.0 can merge. A completed task that never had its red run gets `gates tests defect <task> --kind green`. The author re-declares it, it is placed again, and `unit` runs green.

**Enforcement**

- **git-layer-enforcement** (#52):
  - **`discipline.agent-env`** names the variable your agent host sets (default `CLAUDECODE`). The git hooks enforce wherever it is set, so an agent on another host is gated too, and a human's own commits and pushes are left alone.
  - **An opt-in `pre-push` hook** denies a push that updates the merge target unless the pushed commit is proven. `gates hook install` offers it, `--commit-only` declines it until `--push`, and a decline sticks. `gates doctor` reports both hooks.
  - `AUTOMATION.md` now has a guarantee-by-layer table for each host.

**The earlier name**

- **defer-earlier-name-expiry** (#65): the earlier `specloop` names keep working, with the warning, through 0.8.x. They now stop working in **0.9.0**, not 0.8.0, so this fix could ship without waiting on their removal. Statuses are still posted under both names.

**Other changes**

- README: where gatedloop sits in the lifecycle and what the agent cannot do, and loop-diagram labels that GitHub no longer clips.
- Restored `#NN` references and fixture numbers that the export from the private archive had rewritten to `specloop PR N`.

**Upgrading**

1. **Update the plugin** (`/plugin update gatedloop@gatedloop`) and start a new session, because hooks load at session start.
2. **Re-run `gates hook install`** if you installed the git-layer hook. The installed copy predates both the lock fix and the agent-env change. `gates doctor` reports it as `stale-copy`. `/gatedloop:upgrade` offers the new push hook.
3. **Not using Claude Code?** Set `discipline.agent-env` in `.gates.yaml` to the variable your agent host sets.

## 0.7.0 — 2026-10-23

Specloop is now **gatedloop**, and this is its first public release.

**The rename**

- **rename-to-gatedloop**:
  - **What's renamed:** the plugin, the marketplace and the command namespace (`/gatedloop:*`), and every identifier gatedloop owns:
    - `.gatedloop/`;
    - `x-gatedloop-*` change metadata;
    - `gatedloop/<gate>` commit statuses;
    - `gatedloop.*` rule ids;
    - hook markers and message prefixes.

    `gates` and `.gates.yaml` keep their names.
  - **Earlier names still work, loudly, through 0.7.x.** Each command warns once and names the fix. Statuses are posted under both names, so branch protection doesn't break mid-migration.
  - **`gates migrate-name`** moves a project across. `gates doctor` and `/gatedloop:upgrade` say when one is due.
  - **Existing installs** get a `specloop` forwarder plugin that prints the switch-over steps and no longer runs the loop.
  - **Expiry:** the earlier names stop working in 0.8.0.

  Closes #31.

**Gates**

- **test-lock-remote-check** (specloop PR 146):
  - `gates tests check --ref <commit>` checks the authored-tests lock at a commit.
  - `gates merge` refuses a branch whose authored tests were changed.
  - `gates marker publish tests` posts a `gatedloop/tests` status for branch protection.

**Going public**

- **public-status** (specloop PR 147): the README opens with an honest status paragraph and a quickstart. `docs/status.md` replaces the field guide; the invite-only trial is over and the `field-trial` capability is retired. `docs/topology.md` shows the setup the maintainer runs, as an example to adapt.
- **go-public-migration** (specloop PR 148): the maintainer tooling that created this repository from a clean copy of the private one, with every issue moved and its references remapped.

**Upgrading from Specloop**

1. **Switch your plugin install.** In Claude Code:
   1. `/plugin update specloop@specloop`, which shows the forwarder's notice;
   2. `/plugin marketplace add tessellate-space/gatedloop`;
   3. `/plugin install gatedloop@gatedloop`;
   4. `/plugin uninstall specloop@specloop` and `/plugin marketplace remove specloop`.
2. **Migrate each project.** Run `gates migrate-name` in it, and commit the result.
3. **Update branch protection.** If it requires `specloop/ci`, change it to `gatedloop/ci`. Both are posted until 0.8.0.

## 0.6.0 — 2026-10-22

Planning and orchestrating at scale, a loop that stops for the right reasons, and
OpenSpec 1.14. Seven OpenSpec changes, driven mostly by field reports from an adopter
running a long-lived orchestrator over several implementer lanes.

**Planning and orchestration**

- **planner-handoff** (specloop PR 133): under `approval.plan: self`, merging the plan PR is the
  approval. `gates approval attest <change> --merged <pr>` takes the merger and time
  from the forge and the sha over the plan as merged. `gates record-merged` attests a
  merged `plan/<change>` PR in its one commit, so the manual attest step disappears in
  pull-request mode. `gates handoff <change>` refuses unless the plan is approved on
  the target, then prints a payload for a planner session to send to the
  orchestrator. `docs/running-at-scale.md` gains the planner/orchestrator contract and
  an example plan-check job. Approval values are now always quoted, so a value with
  ` #` survives YAML. Closes #41.
- **epic-linkage** (specloop PR 125): a story of several changes is a first-class epic.
  - **Linkage.** An epic is an ordinary change that its children name in
    `x-specloop-epic`, and the link is validated.
  - **Guarantees.** An epic is never implemented, and archives only after every
    child.
  - **Visibility.** `gates epics` and `gates stats --epic` show each child's state,
    and so does the session brief.
  - **Draining** an epic is a documented example, not a command. Closes #22.

**The loop**

- **retry-budget** (specloop PR 119): the attempt cap is enforced in code. Failed attempts are
  counted from the ledger, and each leaves a four-field note that a resumed or
  restarted agent reads. One fresh restart from a clean tree is allowed before a task
  escalates as `stalled`. Configure it with `loop.attempts` and `loop.fresh-restarts`;
  `gates stats --outcomes` counts restarts and recoveries. Closes #27.
- **authored-test-kinds** (specloop PR 134):
  - **Characterization tasks.** A task can be declared `characterization`, and its
    tests must then pass before implementation.
  - **Defect kinds.** Test defects are `setup` (cap 3) or `assertion` (cap 2), so
    fixture mistakes no longer spend the behaviour budget.
  - **Warm-up.** A cold-lane warm-up belongs in a gate's `requires`.
  
  Closes #42.
- **merge-lane-friction** (specloop PR 138):
  - **Not run, not red.** A merge step whose `ci` or `confirm` could not run (busy
    lock, failed precondition) is reported as not run and exits 75, never as a red
    merged tree.
  - **Lock priority.** A waiting merge takes the serialized lock before other
    waiters, bounded by `concurrency.merge-wait-seconds`.
  - **Permission scaffolding** now asks on `gates merge`, not on every `git merge`.
  
  Closes #43; addresses #44.

**Setup and compatibility**

- **openspec-1-14-compat** (specloop PR 123): OpenSpec 1.14 fails `validate --strict` on unknown
  `.openspec.yaml` keys.
  - **Approval keys** are now `x-specloop-approved-{by,at,sha}`. The old spelling is
    still read, and `gates approval migrate` renames it.
  - **Non-interactive runs.** Every `openspec` call runs with `OPEN_SPEC_INTERACTIVE=0`.
  - **Tested version:** OpenSpec 1.14.3.
  
  Closes #39.
- **gates-on-path** (specloop PR 132): the session brief adds the plugin's `bin/` to PATH through
  `CLAUDE_ENV_FILE` as a fallback. `gates doctor` gains `gates-on-path`, and the
  misleading `plugin-registered` row becomes `shim-location`. Closes #40.

**Upgrade notes**

- **Run `/specloop:upgrade` once after updating.** It offers:
  - migrating approval keys (`gates approval migrate`);
  - the retry budget;
  - replacing an old `ask: Bash(git merge *)` permission rule with `Bash(gates merge *)`.
- **Tested OpenSpec version:** 1.14.3. Older versions still work, and `gates doctor`
  warns.
- **Quoted approval values:** approvals written from now on have quoted values. Both
  spellings and both forms are read.

### Other changes

- 0.5 follow-ups (specloop PR 114):
  - the merge gate's audit now checks the incoming change, not the current branch, so
    an unaudited commit in a lane can't slip through;
  - the test suite no longer depends on the host's environment;
  - it passes on Python 3.9.
- Regenerated the repository's own OpenSpec commands and skills for 1.14.3 (specloop PR 120).
- Docs pass for 0.6.0 (specloop PR 140).

## 0.5.0 — 2026-10-19

Tests worth keeping, a merge Specloop performs, and upgrades that ask what's new.
Fourteen OpenSpec changes, most from field reports by an adopter running several
unattended lanes in parallel.

**Tests**

- **test-quality-rule** (specloop PR 97): a built-in `specloop.test-quality` rule that every
  convention review applies. The RED step asks its questions against your own
  `conventions.rules-doc`, and every behaviour task names its oracle.
- **split-test-author** (specloop PR 101): a Sonnet `test-author` agent writes every task's failing
  tests for the whole change before implementation starts. The tests are held and
  placed per task, and the commit hook locks them. A red run is enforced after
  placement, and the implementer can't weaken a test it didn't write.
  `loop.test-author: separate` is the default; `inline` keeps the same lock.

**Merging**

- **merge-step** (specloop PR 105): `gates merge <change>` merges in six steps in code: prove the
  head, squash, unscoped `ci`, an optional new `confirm` gate, record, archive. It
  pushes once, behind a merge lock. Each refusal exits with its step number and puts
  the checkout back. Adds `/specloop:merge` and the `merge-runner` agent.
- **merge-pull-request** (specloop PR 108): in `integration.mode: pull-request`, `gates merge`
  publishes `specloop/<gate>` commit statuses (`gates marker publish` /
  `check-remote`) and hands the PR to the forge. `gates record-merged <sha>` records
  a forge merge and archives the change. `docs/running-at-scale.md` gives an example
  CI setup to adapt.
- **acceptance-gate** (specloop PR 82): an opt-in `approval.acceptance` gate in which a human
  accepts the working behaviour, pinned to the exact tree that merges. Ships with a
  generated acceptance brief.
- **cross-worktree-evidence** (specloop PR 111): a merge run from the primary checkout counts
  the markers the lane recorded in its own worktree. Hook install and `doctor` find
  git's shared hooks directory from any worktree. `--git-dir` and `--work-tree` are
  resolved. Fixes #38.

**Enforcement and lanes**

- **hook-correctness** (specloop PR 100): hook matching ignores redirections, heredoc bodies and
  `--help`. Only integration merges are gated. Editing a file never clears gate
  evidence, a stale-marker denial names what changed, and a branch checked out in
  two worktrees can't be committed to.
- **lock-and-ledger-hygiene** (specloop PR 102): the gate lock waits on a bounded, rate-limited
  schedule, and `gates lock status` shows it. The git pre-commit hook runs the same
  `discipline check-commit` as the tool hook.
- **escalation-outcomes** (specloop PR 80): a closed set of halt causes, `intervention` ledger
  rows, a halt-aware Stop hook, and `gates stats --outcomes`.
- **schema-declared-flow** (specloop PR 99): a schema declares its loop with
  `specloop: { flow: regression-first }`. A schema is implementable when it has an
  `apply` block with `tracks`. Dispatch no longer needs PyYAML.

**Upgrading**

- **adoption-prompts** (specloop PR 104) and **adoption-followups** (specloop PR 107): after a plugin
  update, the session brief says when there are new settings to decide.
  `/specloop:upgrade` asks one question per setting and records each answer in
  `.specloop/adoption.json`, so nothing is asked twice. This release asks about
  acceptance, the test author, test conventions, runner strictness, schema flow, the
  `confirm` gate, and refreshing an outdated copy of the git hook.
- **release-procedure** (specloop PR 81) and **release-docs-sync** (specloop PR 98): this repo's own
  `scripts/release` and docs check, which keep README and SETUP in step with what
  ships.

**Upgrade notes**

- Run `/specloop:upgrade` once after updating. If you installed the git hook
  directly (no hook manager), let it refresh the hook: the copy installed by 0.4.0
  runs the older check.
- `hooks/clear-ci-marker.sh` is gone. Editing a file no longer clears gate evidence.

### Other changes

- Wrote the four placeholder spec purposes and pointed links at the moved repo (specloop PR 76).
- Drew the loop as a diagram in the README (specloop PR 79).
- Docs pass for 0.5.0 (specloop PR 113).

## 0.4.0 — 2026-09-29

Workflow packs and a checkout-independent marker key.

- **workflow-packs** (specloop PR 62): the apply flow dispatches on the change's schema;
  guided schema install available at any time; schema inspection before
  trust; the bugfix and architecture packs.
- **fix-normalize-tree-checkout-dependence** (specloop PR 61): the ledger-normalized
  marker key no longer depends on the current checkout, so squash-merges stop
  being denied with identical hashes (fixes #21).

Planned, not in this release: escalation-outcomes (specloop PR 72), acceptance-gate (specloop PR 73).

## 0.3.0 — 2026-09-18

The field-fix release. Eight OpenSpec changes, implemented test-first by
tdd-implementer agents and landed through one serialized merge lane (specloop PR 48,
specloop PR 51-specloop PR 57):

- **harden-hook-matching**: hooks match the subcommand token, archive moves
  commit at planning grade, every denial names its remedy.
- **fix-marker-mechanics**: ledger-blind marker trees, skip verdicts, recipe
  dedupe, incoming-ref merge check, ledger-grade commits.
- **scope-audit-to-branch-commits**: the reflog audit exempts merge-target
  ancestry.
- **gate-preconditions**: `requires` probes, exit 75 for a down environment.
- **scale-gate-cost**: surface-scoped ci/unit, full ci as the merge floor,
  quiet-on-green output, review delegation as a MUST.
- **worktree-native-loop**: N implementers in worktrees feeding one merge lane
  is first-class.
- **gates-stats**: `gates stats` gate-economics report and playbook.
- **remove-harness-compat**: `bin/harness` and the legacy manifest fallback are
  gone.

This repo now declares `approval.plan=self`.

## 0.2.0 — 2026-09-07

The enforcement layer is complete on `main` (specloop PR 36).

- **harden-unattended-loop** closure: `gates review record` writes the
  convention review's verdict to the ledger; `gates task start` / `gates task
  changed` record the tree each task starts from; plan-approval attestation
  verified end to end against real PRs.
- Also released: the already-merged unblock-parallel-planning,
  expand-brace-globs and solo-approval-mode.

Version-gated plugin updates mean every content-bearing merge needs a bump from
now on.
