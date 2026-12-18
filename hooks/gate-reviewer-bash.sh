#!/usr/bin/env bash
# PreToolUse on Bash: hold the `convention-review` subagent to a read-only
# command set (review-provenance design D3). The reviewer's limits used to
# live only in its prompt; this makes them configuration the host enforces.
# Every other agent, and the main session, is untouched: exit 0.
#
# A denial is exit 2 with the reason on stderr, as the other gate hooks deny.
set -uo pipefail

if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  MATCHER="${CLAUDE_PLUGIN_ROOT}/hooks/_gate_match.py"
else
  MATCHER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_gate_match.py"
fi

input="$(cat)"

agent_type="$(printf '%s' "$input" | python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("agent_type") or "")
except Exception:
    print("")
' 2>/dev/null)"

case "${agent_type}" in
  convention-review|gatedloop:convention-review) ;;
  *) exit 0 ;;
esac

allowed="0"
eval "$(printf '%s' "$input" | python3 "${MATCHER}" reviewer-bash 2>/dev/null)"
[ "${allowed}" = "1" ] && exit 0

echo "gatedloop: the convention-review agent is read-only — this command is denied. Allowed: git diff, git show, git log, git status, gates rules, gates tests show (the shim as gates, ./bin/gates or \${CLAUDE_PLUGIN_ROOT}/bin/gates; to read another worktree of this repository, prefix the reads with cd <absolute worktree path> &&; any flags except --output, --ext-diff and --textconv; no redirection, no substitution, no \$ expansion except \${CLAUDE_PLUGIN_ROOT}/bin/gates, no {a,b} brace list, no . or .. component in the cd path, no global git option such as -C or -c)." >&2
exit 2
