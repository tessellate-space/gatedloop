## MODIFIED Requirements

### Requirement: The README states the project's status before anything else

The README SHALL open, under its title, by saying that the plugin is built for the
author's own projects, is 0.x and promises no support, which OpenSpec versions it is
tested with, how to report a problem, and who it is for. A
quickstart SHALL follow before any section that introduces the plugin's vocabulary.
The README SHALL say, before the quickstart, that the agent merges and pushes by default.

#### Scenario: A first-time reader

- **WHEN** someone opens the README
- **THEN** the opening paragraphs tell them the status and the audience, and the
  quickstart comes before the sections on how gatedloop works

#### Scenario: A reader checks who decides the merge

- **WHEN** someone reads as far as the quickstart
- **THEN** they know that the agent merges by default, and the quickstart shows the
  setting that stops it

## ADDED Requirements

### Requirement: The README states where each rule stops

The README SHALL list, beside each rule it says gatedloop enforces, what enforces it
and the known way it doesn't apply. It SHALL NOT claim that a rule can't be got around
when a known way exists.

#### Scenario: A reader checks a rule before relying on it

- **WHEN** someone reads the README's list of what is blocked
- **THEN** each rule has its limit beside it
