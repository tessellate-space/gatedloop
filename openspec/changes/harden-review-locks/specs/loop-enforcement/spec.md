## ADDED Requirements

### Requirement: A comment in a gated command never feeds the matcher

The command matcher for the commit, merge, archive, implementation-branch and scaffold gates SHALL read a word that begins with `#` as the start of a comment: that word and every later word of the same simple command SHALL NOT count toward the help-request exemption, a flag, a ref, a branch or a change name. A `#` inside a word SHALL stay an ordinary character. The reviewer hook SHALL keep judging every word of its command, a comment's included.

#### Scenario: A help flag in a trailing comment does not exempt the command
- **WHEN** the command is `git commit -m x # --help`, `git merge x # -h`, `openspec archive foo # --help`, `git checkout -b foo # -h` or `openspec new change foo # --help`
- **THEN** the matching gate treats it as the guarded invocation, with the ref `x`, the change `foo` or the branch `foo` where the gate reads one

#### Scenario: A flag in a trailing comment is not read
- **WHEN** the command is `git merge x # --abort`
- **THEN** the merge gate reads a merge of the ref `x`, not a sequencer step

#### Scenario: A comment word is not a ref
- **WHEN** the command is `git merge # --abort`
- **THEN** the merge gate reads a merge whose ref cannot be parsed, never the ref `#`

#### Scenario: A `#` inside a word is part of it
- **WHEN** the command is `git checkout -b foo#bar`
- **THEN** the implementation-branch gate reads the branch `foo#bar`

#### Scenario: A command after a comment on the same line is still matched
- **WHEN** the command is `git status # ; git commit -m y`
- **THEN** the commit gate treats it as a commit, erring toward the gate
