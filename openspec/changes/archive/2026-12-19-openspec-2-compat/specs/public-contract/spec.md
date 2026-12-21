## MODIFIED Requirements

### Requirement: ci runs on the declared environment, and a scheduled run watches OpenSpec's latest

The pull-request ci SHALL run `gates run ci` on each supported OS, with the Python floor and the newest stable Python, as one leg when they are the same minor, and with the OpenSpec minimum and highest tested version. The OpenSpec minimum SHALL run on every OS and Python leg. The highest tested version, when it differs from the minimum, SHALL run on at least one leg. Only one leg, on the OpenSpec minimum, SHALL publish the `gatedloop/ci` and `gatedloop/tests` statuses. Every workflow job that runs the shim SHALL set up a Python at or above the floor. A scheduled job SHALL run the same `ci` against OpenSpec's latest release. It SHALL NOT be a required status. When the scheduled job fails, it SHALL open one GitHub issue labelled `openspec-canary`, or comment on the open one, naming the run and the OpenSpec version; when it passes, it SHALL close the open one.

#### Scenario: A construct the minimum Python lacks

- **WHEN** a change uses syntax the declared minimum Python cannot parse
- **THEN** the minimum-Python leg of the pull-request ci fails

#### Scenario: OpenSpec ships a breaking release

- **WHEN** a new OpenSpec release changes a JSON shape the shim reads
- **THEN** the scheduled job fails within a week, while pull-request ci on the declared range stays green

#### Scenario: The highest tested OpenSpec breaks the suite

- **WHEN** a change passes on the OpenSpec minimum but fails `gates run ci` on the highest tested version
- **THEN** the highest-tested leg fails the workflow run, and it publishes no `gatedloop/ci` or `gatedloop/tests` status

#### Scenario: The record job on push to main

- **WHEN** the push-to-main job runs `gates record-merged` on a runner whose default `python3` is below the floor
- **THEN** it runs under the Python the job set up, not the runner's default

#### Scenario: The scheduled job fails for the first time

- **WHEN** the scheduled job fails and no open issue carries the `openspec-canary` label
- **THEN** it opens one, labelled `openspec-canary`, naming the run and the OpenSpec version

#### Scenario: The scheduled job keeps failing

- **WHEN** the scheduled job fails and an open issue carries the `openspec-canary` label
- **THEN** it comments on that issue and opens no other

#### Scenario: The scheduled job passes again

- **WHEN** the scheduled job passes and an open issue carries the `openspec-canary` label
- **THEN** it closes that issue, naming the passing run

## ADDED Requirements

### Requirement: Tests that run OpenSpec never write outside a temporary home

Every test that starts the real `openspec init` or `openspec update` SHALL run it with
`HOME`, `XDG_CONFIG_HOME` and `XDG_DATA_HOME` pointed into a temporary directory, and
SHALL run whatever it then checks under the same environment. A test SHALL fail when
any test module starts either command without that environment.

#### Scenario: A 2.x global install during the suite

- **WHEN** the suite runs with OpenSpec 2.4.1 on `PATH`, whose `init --tools claude` installs skills into the home directory
- **THEN** the skills land in the temporary home, and the developer's `~/.agents` and `~/.claude` are untouched

#### Scenario: A new test forgets the isolation

- **WHEN** a test module starts `openspec init` without the temporary-home environment
- **THEN** `gates run ci` fails, naming the module
