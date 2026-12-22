# Design

## Context

See proposal.md for why. In `bin/gates`, `_tests_handoff` reads the holding area (the preflight store's `authored/` under `--dry-run`), refuses an empty one, narrows to one task under `--task`, then runs `_oracle_handoff_problems`, which reports only *contradictions* between what is held and each task's tag. For a `none` task (`oracle["gate"] is None`) and a `preserve` task (`oracle.get("preserve")`) it refuses held tests or a `CHARACTERIZATION`, and `continue`s: nothing asks whether the reason is there. Only a full handoff then checks coverage of a kind, refusing one that would drop a placed task (`loop-hardening` D10). The dry run branches off to `_tests_handoff_dry` after both, so whatever runs before that point runs in a dry run too.

The commit check's rule lives in `_lock_problems`' in-flight half: when the task in flight (`only` or `_current_task_after_handoff`) is unplaced and implementation is staged, it refuses with `task <N.M>: the handoff has neither tests nor a NO-TESTS reason for it, and only the author may cover a task — re-dispatch the author, then `gates tests handoff <change> --task <N.M>``. It applies to every task kind; the handoff can know ahead of time only for the kinds whose plan says "reason and nothing else".

## Goals / Non-Goals

**Goals:**
- A full handoff and its dry run refuse an open none or preserve task with no reason, naming every such task in the commit check's sentence.
- One helper builds that sentence for both readers.

**Non-Goals:**
- Gate-tagged or untagged tasks holding nothing. The commit check refuses them too, but the plan does not say what they hold (an untagged task's kind is the author's choice), and refusing a full handoff that omits one changes the inline author's per-task workflow. Recorded in `docs/candidates.md`, not done here.
- `gates plan check`. It reads the plan and never the store (its findings are what the handoff would refuse *about the plan*); under `loop.plan-preflight: run` the loop's `dry-run` checker already runs the handoff's refusals against the store, and under `skip` there is no store before approval.
- Recorded handoffs. A change whose last handoff lacks a reason keeps its state; the commit check still catches it at that task.

## Decisions

### D1. The check runs in `_tests_handoff`, after the contradictions, for a full handoff only

A new function `_reasonless_tasks(root, change, held_tests, reasons) -> list[tuple[str, dict]]` returns, in task order, each `(task, oracle)` from `_change_task_oracles(root, change)` whose oracle is not `None`, whose `gate` is `None` or whose `preserve` is true, that is not in `_checked_task_ids` of the same `tasks.md` text, and that is in neither `held_tests` nor `reasons`. `_tests_handoff` calls it when `only is None`, directly after the contradictions refusal and before the ledger is read, and refuses when it returns anything. Because the call precedes the `dry` branch, `--dry-run` gets it with the same message and exit, and `gates plan record --checker dry-run` records it as a finding. It precedes the completion walk, so a dry run on a plan branch never needs one.

Not inside `_oracle_handoff_problems`: that function is also called by `gates tests place` and by the per-task restore with a narrowed holding area, where a missing reason for some other task is not a contradiction of what is held. And not under the contradictions' header, which says only an amended plan fixes it; here the author fixes it.

Alternative: refuse under `--task` too when the named task is none. Not needed: `--task <N.M>` already refuses a task whose directory holds nothing (`… holds nothing.`), after the restore of a recorded reason; and it states only one task, so it cannot speak for others.

### D2. Open means unchecked in the working tree's `tasks.md`

The tags are read from the working tree's `tasks.md` (`_change_task_oracles`), so openness is read from the same text: `_checked_task_ids(text)`. A checked none task's tick was committed through the commit check (a task completes when its tick is committed), and it is never in flight again unless a defect reopens it, which goes through a `--task` re-handoff. On a plan branch every task is open, so the preflight dry run checks all of them.

### D3. One helper, two remedies

`_no_reason_sentence(task: str) -> str` returns `f"task {task}: the handoff has neither tests nor a {NO_TESTS_FILE} reason for it"`. The commit check's message becomes `_no_reason_sentence(current) + ", and only the author may cover a task — re-dispatch the author, then `gates tests handoff {change} --task {current}`"`, byte-identical to today's. The handoff's refusal is:

```
gatedloop: refusing the full handoff for '<change>' — the plan says these tasks place no tests, so each holds its NO-TESTS reason:
  - task 2.1: the handoff has neither tests nor a NO-TESTS reason for it — it is tagged [oracle: none]; write its one-line reason to <where>/2.1/NO-TESTS
Nothing was written.
```

(`_tests_refuse` adds the prefix it adds today; `<where>` is the holding area's path relative to the root, the store's under `--dry-run`, and the tag is `_oracle_label`'s.) The shared part is the rule's sentence, not the route, because the route differs: at commit time the implementer cannot author, at handoff time the author is the reader.

### D4. Docs

SETUP.md's bullet list after "`gates tests handoff` refuses a holding area that contradicts one" gains a sentence after the list: a full handoff, and its dry run, also refuse an open `none` or `preserve` task that holds no `NO-TESTS` reason, in the commit check's words. README.md's `test-author` row adds "and a full handoff refuses an open `none` or `preserve` task without its `NO-TESTS` reason" after "the handoff refuses a contradiction". `agents/test-author.md` §7's list of what the handoff refuses gains "an open `none` or `preserve` task holding no `NO-TESTS`", so the author treats the refusal as its own to fix rather than as `weak-spec`.

## Risks / Trade-offs

- [An existing test drives a full handoff that omits a none or preserve task's reason and expects success] → checked before planning: the full suite run against a throwaway copy of the shim carrying this refusal broke no existing test, so no task declares a rewrite.
- [An adopter mid-change re-runs a full handoff and is now refused] → the refusal names the file to write; it is what the commit check would have demanded at that task anyway.
