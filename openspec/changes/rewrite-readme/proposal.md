# Rewrite the README and correct the first-run path

## Why

The README was about 6,500 words, and some of it was untrue. It said a person always
decides the merge, but `/gatedloop:tdd-apply` merges and pushes by default. It said
every rule blocks the action outright, but several can be got around. The setup steps
in SETUP.md left out merging and approving the plan, so they ended in a refusal.

## What Changes

- README.md is rewritten to about 1,100 words: status, a quickstart for one person, a real
  refusal, what is and isn't blocked, and links.
- SETUP.md's onboarding steps, and the ones `/gatedloop:gates-init` prints, include
  merging and approving the plan. SETUP.md takes the README's list of what the loop
  needs from OpenSpec, and its migration table.
- AUTOMATION.md says that `requireApproval` has no effect in `local-squash-merge` mode.
- The sample CI workflows use a release tag that exists.
- A LICENSE file is added.
- The README no longer has to score gatedloop on the adoption ladder.

## Impact

- Specs: `plugin-positioning`, `public-status`.
- No change to `bin/gates` or to any hook.
