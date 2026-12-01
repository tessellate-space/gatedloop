#!/usr/bin/env bash
# SubagentStop on the convention-review subagent: record that the host stopped
# it, as a `review-provenance` ledger row (review-provenance design D1). The
# host's payload goes to `gates review provenance` on stdin, which resolves the
# repository from the payload's `cwd` and refuses anything that is not a
# review subagent's record.
#
# It only records -- it never blocks the stop. It always exits 0: a recording
# failure is reported on stderr and swallowed, as `record-ask.sh` does.
set -uo pipefail

if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  GATES="${CLAUDE_PLUGIN_ROOT}/bin/gates"
else
  GATES="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/bin/gates"
fi

if ! out="$("${GATES}" review provenance 2>&1)"; then
  echo "gatedloop: could not record review provenance (the stop proceeds): ${out}" >&2
fi
exit 0
