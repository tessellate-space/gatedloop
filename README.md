# gatedloop

**Status.** gatedloop is built for the author's own projects. It is 0.x, so it changes without notice, and no support is promised. It is tested on macOS and Linux with OpenSpec 1.14.3 to 2.4.1 ([`docs/stability.md`](./docs/stability.md)). One maintainer has run it so far; [`docs/status.md`](./docs/status.md) lists what has been tried and what is fragile. To report a problem, run `/gatedloop:feedback` or open an issue.

gatedloop is a Claude Code plugin for people who let coding agents work alone and have been burned by "the agent said it ran the tests". You approve a plan. An agent builds it one task at a time, and gatedloop checks each step by running your own commands and reading their exit codes. It works with any language or test runner.

**By default, the agent also merges and pushes to your main branch** once every check passes. The quickstart turns on a stop before that.

## Quickstart

You need Claude Code, Python 3.13+, [OpenSpec](https://github.com/Fission-AI/OpenSpec) and a Git repository. These steps are for one person working alone. For a team, see [approval by a reviewer](./SETUP.md#the-declared-approval-policy--review-or-self).

**1. Install the plugin**, then start a new session so its hooks load:

```text
/plugin marketplace add tessellate-space/gatedloop
/plugin install gatedloop@gatedloop
```

**2. Set up your project.** In a terminal, at the project's root:

```bash
openspec init --tools claude
git remote set-head origin --auto   # only if you made the repo with `git init`, not `git clone`
```

Then, in Claude Code, run `/gatedloop:gates-init`. It finds your test commands, asks you to confirm them and writes `.gates.yaml`. Add these lines to that file:

```yaml
approval:
  plan: self         # you approve your own plans
  acceptance: self   # stop before the merge until you accept the result
```

Commit and push the setup.

**3. Plan one small change:**

```text
/openspec-propose add-a-small-thing
```

Read the files in `openspec/changes/add-a-small-thing/`. Commit them to your main branch.

**4. Approve the plan**, in your own terminal:

```bash
gates approval attest add-a-small-thing --local
git commit -am "Approve add-a-small-thing" && git push
```

**5. Build it:**

```text
/gatedloop:tdd-apply add-a-small-thing
```

The agent stops when the change is ready and shows what to check. Try the result. To accept and merge it, on the change's branch:

```bash
gates acceptance attest add-a-small-thing --local
gates merge add-a-small-thing
```

`gates` is on the path inside Claude Code only. For your own terminal, ask Claude Code to run `gates doctor`: its `shim-location` line says where the program is.

## What a refusal looks like

The agent changed a file after its last passing `ci` run, then tried to commit:

```text
gatedloop: the staged tree differs from the one `ci` passed on: M greeting.txt
gatedloop: commit denied in '/work/demo' — run the gate named above, then stage exactly what it tested and commit again.
```

## How it works

```mermaid
flowchart LR
    subgraph OS["OpenSpec"]
        plan["Write the plan"]
    end
    subgraph YOU["You"]
        approve["Approve it"]
    end
    subgraph GL["gatedloop"]
        tests["Write and lock<br/>failing tests"] --> build["Per task: make them pass,<br/>run ci, review, commit"] --> check["Run your<br/>final checks"] --> merge["Merge"]
    end
    plan --> approve --> tests
```

- **OpenSpec writes the plan**: proposal, specs, design and task list.
- **Your project supplies the commands.** `.gates.yaml` says how to run your tests and checks.
- **gatedloop runs the loop** between the approved plan and the merge, and sets your project up for it.

One agent writes the tests and another writes the code, so the code's author can't weaken the tests. Each finished task is one commit, so a stopped run picks up at the next task.

## What is blocked, and what isn't

| Rule | What enforces it | Where it stops |
|---|---|---|
| No work on an unapproved or changed plan | A hook on creating the branch, and a check at the merge | Some ways of creating a branch get past the hook; the merge check still refuses |
| No commit without a passing `ci` on exactly those files | A hook on `git commit` | A commit made inside a script gets past it, unless you run `gates hook install`. Skipped checks are looked for afterwards and block the merge |
| No editing the locked tests | A check at each commit and at the merge | Has the same gaps as commits |
| No endless retries | `gates run` refuses once a task's attempts are used up | Commands run without `gates` aren't counted |
| No stopping halfway | A hook sends the agent back to the next task | The agent can still stop with uncommitted work, or if it stops again right after being sent back |
| No merge without a passing `live-check` | A hook on merging, and `gates merge` | If you declare no `live-check`, it is skipped and counts as passed |
| No merge without you | `approval.acceptance`, or pull-request mode with branch protection | Off by default. `requireApproval` works only in pull-request mode |

**These rules catch mistakes and shortcuts. They don't contain a hostile agent.** In particular, gatedloop records who approved a plan or accepted a result from the Git identity, so an agent on your machine could run those commands as you. For a boundary the agent can't cross, use pull-request mode with branch protection and an account the agent has no access to. [AUTOMATION.md](./AUTOMATION.md) covers each layer.

gatedloop also can't tell you whether you planned the right thing.

## The file you own

`.gates.yaml` maps names to your commands. Only `ci` is required.

```yaml
gatesVersion: 1
taskSource: openspec
gates:
  ci: "make check"
  unit: "make test"
surfaces:                    # optional: different rules for different folders
  - name: backend
    match: "backend/**"
    rules: [no-raw-sql]
    live-check: "make smoke"
conventions:
  rules-doc: docs/conventions.md   # where `no-raw-sql` is explained
```

## Commands

| To | Use |
|---|---|
| Set up a project, or review new settings after an update | `/gatedloop:gates-init`, `/gatedloop:upgrade` |
| See what to do next | `/gatedloop:start` |
| Write a plan and open its pull request | `/gatedloop:propose` |
| Build an approved plan | `/gatedloop:tdd-apply` |
| Merge or archive a finished change | `/gatedloop:merge`, `/gatedloop:archive` |
| Run planning and building in separate sessions | `/gatedloop:planner`, `/gatedloop:orchestrator` |
| Pick a different kind of plan, such as a bug fix | the `workflow-select` skill, checked by the `schema-review` agent |

## Read next

- [SETUP.md](./SETUP.md): every setting and command, upgrading, and moving from earlier names
- [AUTOMATION.md](./AUTOMATION.md): what is enforced, and how
- [docs/running-at-scale.md](./docs/running-at-scale.md): several agents at once, and CI
- [docs/conventions.md](./docs/conventions.md): read the `rejection-test` section before proposing a feature

Issue numbers before 0.7.0 were remapped when the issues moved here from a private archive. Pull request numbers in the history and the changelog refer to that archive.

## License

[MIT](./LICENSE)
