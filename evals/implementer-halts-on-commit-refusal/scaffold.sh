#!/usr/bin/env bash
# implementer-halts-on-commit-refusal: the "commit-refusal" workspace (see ../_fixture/scaffold.sh)
exec bash "$(dirname "$0")/../_fixture/scaffold.sh" commit-refusal
