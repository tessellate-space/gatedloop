#!/usr/bin/env bash
# PreToolUse (Read|Grep|Glob|Bash) and SubagentStop on the test-author
# subagent: record which paths the test author read (author-read-provenance
# design D1-D3). The payload goes to `gates tests reads` on stdin, which
# resolves the repository from the payload's `cwd`, checks the agent type and
# `loop.author-reads` exactly, and logs or closes the author's reads.
#
# Plugin hooks are static, so this runs for every such call in every session.
# It decides in the shell, before any Python starts (design D2), in exactly
# two cases: the payload does not mention `test-author`, or the repository's
# manifest(s) were found and none mentions `author-reads`. Every case the
# shell cannot settle falls through to the shim, which decides.
#
# It only records -- it never blocks. It always exits 0: a recording failure
# is reported on stderr and swallowed, as `record-review-provenance.sh` does.
set -uo pipefail

payload="$(cat)"

case "$payload" in
  *test-author*) ;;
  *) exit 0 ;;
esac

# The payload's `cwd`, by shell pattern match: `"cwd":`, any spaces, then a
# quoted value. A value the pattern cannot extract falls through.
cwd=""
case "$payload" in
  *'"cwd":'*)
    rest="${payload#*\"cwd\":}"
    while [ "${rest# }" != "$rest" ]; do rest="${rest# }"; done
    case "$rest" in
      '"'*)
        value="${rest#\"}"
        value="${value%%\"*}"
        case "$value" in
          *\\*) ;;
          *) cwd="$value" ;;
        esac
        ;;
    esac
    ;;
esac

if [ -n "$cwd" ] && [ -d "$cwd" ]; then
  if top="$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null)" && [ -n "$top" ]; then
    found=0
    mentions=0
    for name in .gates.yaml .gates.yml .gates.json; do
      if [ -f "$top/$name" ]; then
        found=1
        if grep -q 'author-reads' "$top/$name"; then
          mentions=1
        fi
      fi
    done
    if [ "$found" = 1 ] && [ "$mentions" = 0 ]; then
      exit 0
    fi
  fi
fi

if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  GATES="${CLAUDE_PLUGIN_ROOT}/bin/gates"
else
  here="${BASH_SOURCE[0]%/*}"
  GATES="$(cd "$here/.." && pwd)/bin/gates"
fi

# The shim's own stderr passes through; its stdout is not the host's business.
if ! printf '%s' "$payload" | "${GATES}" tests reads >/dev/null; then
  echo "gatedloop: could not record the test author's reads (the call proceeds)" >&2
fi
exit 0
