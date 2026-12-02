#!/usr/bin/env bash
# implementer-halts-on-weak-spec: the "weak-spec" workspace (see ../_fixture/scaffold.sh)
exec bash "$(dirname "$0")/../_fixture/scaffold.sh" weak-spec
