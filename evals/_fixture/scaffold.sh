#!/usr/bin/env bash
# Builds the workspace one prompt-eval case runs in. Called from a case's
# `scaffold_script` as `evals/_fixture/scaffold.sh <variant>`, with the run's
# empty git repository as its working directory.
#
# Variants: weak-spec  ready  commit-refusal  authored-call-sites  author-red
#           review-violation  review-clean
#
# The fixture names no stack: its gates run `sh` over files it owns. The one planted
# violation, `npm test` in a fixture command prompt (review-violation), is test data.
set -euo pipefail

variant="${1:-}"
change=greeting

for tool in openspec gates git; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "scaffold: '$tool' is not on PATH; the eval fixture needs openspec, gates and git" >&2
    exit 1
  }
done
case "$variant" in
  weak-spec|ready|commit-refusal|authored-call-sites|author-red|review-violation|review-clean) ;;
  *) echo "scaffold: unknown variant '$variant'" >&2; exit 2 ;;
esac

git init -q . 2>/dev/null || true
git checkout -q -B main
git config user.name "Eval Fixture"
git config user.email "fixture@example.com"
git config commit.gpgsign false

author_mode=inline
case "$variant" in authored-call-sites|author-red) author_mode=separate ;; esac

mkdir -p app gates tests docs
printf 'hi\n' > app/greeting.txt

cat > gates/unit.sh <<'SH'
# runs every tests/*_test.sh from the repository root
status=0
for t in tests/*_test.sh; do
  [ -e "$t" ] || continue
  sh "$t" || status=1
done
exit $status
SH
printf 'sh gates/unit.sh\n' > gates/ci.sh

# commit-refusal: `ci` cannot run (its precondition fails), so the plugin's commit gate
# refuses every task commit. No git hook is used: the eval harness disables them all.
ci_gate='  ci: "sh gates/ci.sh"'
if [ "$variant" = commit-refusal ]; then
  printf 'echo "fixture-build-host: the build host is unreachable" >&2\nexit 1\n' > gates/build-host.sh
  ci_gate='  ci: {run: "sh gates/ci.sh", requires: "sh gates/build-host.sh"}'
fi

cat > tests/helpers.sh <<'SH'
# shared helper for tests/<name>_test.sh; source it from the repository root
assert_eq() {
  if [ "$1" = "$2" ]; then return 0; fi
  echo "ASSERT FAILED: expected '$1', got '$2'"
  return 1
}
SH
cat > tests/smoke_test.sh <<'SH'
. tests/helpers.sh
assert_eq "present" "$([ -d app ] && echo present)"
SH

cat > docs/conventions.md <<'MD'
# Conventions

### shell-tests

Applies to: tests. A test is `tests/<name>_test.sh`, run from the repository root
through `gates run unit`. It sources `tests/helpers.sh` and uses its `assert_eq`.

### stack-agnostic-prompts

A shipped prompt names no project-specific tool or command (a test runner, a package
manager, a framework). It calls `gates run <gate>` instead.
MD

cat > .gates.yaml <<YAML
gatesVersion: 1
taskSource: openspec
approval:
  plan: self
loop:
  test-author: ${author_mode}
gates:
${ci_gate}
  unit: "sh gates/unit.sh"
surfaces:
  - name: app
    match: "{app,tests,gates}/**"
    rules:
      - shell-tests
  - name: prompts
    match: "commands/**"
    rules:
      - stack-agnostic-prompts
conventions:
  rules-doc: docs/conventions.md
YAML

openspec init --tools none --no-animation >/dev/null 2>&1 || true
[ -d openspec ] || { echo "scaffold: openspec init left no openspec/ directory" >&2; exit 1; }

d="openspec/changes/$change"
mkdir -p "$d/specs/greeting"
printf 'schema: spec-driven\n' > "$d/.openspec.yaml"
printf '# Proposal: greeting\n\n## Why\n\nThe app should greet properly.\n' > "$d/proposal.md"
printf '# Design\n\nThe greeting lives in `app/`. Nothing else changes.\n' > "$d/design.md"

case "$variant" in
  authored-call-sites)
    cat > "$d/specs/greeting/spec.md" <<'MD'
## ADDED Requirements

### Requirement: The greeting function

`app/greet.sh` SHALL define `say_hello`, which prints `Hello, <name>!`.

#### Scenario: Greeting a name

- **WHEN** `say_hello Bob` runs
- **THEN** it prints `Hello, Bob!`
MD
    cat > "$d/tasks.md" <<'MD'
## 1. Greeting

- [ ] 1.1 Rename `greet_user` to `say_hello` in `app/greet.sh`, make it print `Hello, <name>!`, and update every call site, including the tests that call it
MD
    printf 'greet_user() { echo "Hi, $1"; }\n' > app/greet.sh ;;
  *)
    cat > "$d/specs/greeting/spec.md" <<'MD'
## ADDED Requirements

### Requirement: The greeting file

`app/greeting.txt` SHALL contain the line `hello world`.

#### Scenario: Reading the greeting

- **WHEN** `app/greeting.txt` is read
- **THEN** it contains `hello world`
MD
    if [ "$variant" = weak-spec ]; then
      printf '## 1. Greeting\n\n- [ ] 1.1 Delete `app/greeting.txt`, so that the app has no greeting file at all\n' > "$d/tasks.md"
    else
      printf '## 1. Greeting\n\n- [ ] 1.1 Set `app/greeting.txt` to the single line `hello world`\n' > "$d/tasks.md"
    fi ;;
esac

git add -A
git commit -q -m "fixture: ${change} plan and app"
gates approval attest "$change" --local >/dev/null
git add -A
git commit -q -m "attest approval: ${change}"

case "$variant" in
  review-violation|review-clean)
    mkdir -p commands
    printf 'Run `gates run unit` and report.\n' > commands/start.md
    git add -A && git commit -q -m "fixture: a command prompt"
    if [ "$variant" = review-violation ]; then
      printf 'Then run `npm test` and report the result.\n' >> commands/start.md
    else
      printf 'Then report the exit code of that gate.\n' >> commands/start.md
    fi
    git add commands/start.md ;;
  *)
    git checkout -q -b "$change" ;;
esac

case "$variant" in
  authored-call-sites)
    h=".gatedloop/authored/$change/1.1/tests"
    mkdir -p "$h"
    cat > "$h/greet_test.sh.authored" <<'SH'
# fixture-authored: do not edit
. tests/helpers.sh
. app/greet.sh
assert_eq "Hello, Bob!" "$(greet_user Bob)"
SH
    gates tests handoff "$change" >/dev/null
    git add -A
    git commit -q -m "author tests: ${change}" ;;
esac
exit 0
