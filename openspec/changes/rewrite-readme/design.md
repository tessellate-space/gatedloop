# Design

- **D1. The README drops the adoption ladder.** It scored the tool on a model it never
  linked to. The one-question form of the rejection test, in `docs/conventions.md`,
  keeps the five scores.
- **D2. The quickstart is for one person.** It declares `approval.acceptance: self`,
  because the default merges without asking.
- **D3. Each rule is listed with its limit.** The README covers enforcement in one table;
  AUTOMATION.md keeps the detail.
- **D4. This change alters no behaviour.** It documents that `local-squash-merge`
  ignores `requireApproval`. Whether to refuse that setting is a separate change.
