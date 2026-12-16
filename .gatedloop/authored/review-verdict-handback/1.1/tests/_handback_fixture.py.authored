"""Recorded host transcript shapes for the review-verdict-handback tests
(change `review-verdict-handback`, design D6).

Two shapes of a subagent transcript as JSON Lines text: the host that hands
its reply back through a `SubagentHandback` tool call, and the host that
replies in plain text. No line is copied from a real session; each carries
the surrounding host keys so a reader keyed on anything but the keys the
shim reads would show it.

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
from pathlib import Path

NO_VERDICT_TEXT = "Reviewed the staged diff against the rules. No violations found."


def _base(kind: str, n: int) -> dict:
    return {
        "parentUuid": f"uuid-{n - 1}" if n else None,
        "isSidechain": True,
        "agentId": "agent-7",
        "uuid": f"uuid-{n}",
        "timestamp": f"2026-12-16T10:00:{n:02d}.000Z",
        "type": kind,
    }


def assistant(*blocks: dict, n: int = 1) -> dict:
    line = _base("assistant", n)
    line["message"] = {"role": "assistant", "content": list(blocks)}
    return line


def text(s) -> dict:
    return {"type": "text", "text": s}


def thinking(s="considering the diff") -> dict:
    return {"type": "thinking", "thinking": s, "signature": "sig"}


def tool_use(name: str, message, n: int = 1) -> dict:
    return {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": {"message": message}}


def tool_result(n: int = 1) -> dict:
    line = _base("user", n)
    line["message"] = {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": f"toolu_{n}",
         "content": "Report delivered to your caller."}]}
    line["toolUseResult"] = {"message": "Report delivered to your caller."}
    return line


def jsonl(*lines: dict) -> str:
    return "\n".join(json.dumps(x) for x in lines) + "\n"


def handback_host(message: str, pre_text: str = NO_VERDICT_TEXT) -> str:
    """Text without a verdict line, a thinking block, the hand-back call, its result."""
    return jsonl(
        assistant(thinking(), n=1),
        assistant(text(pre_text), n=2),
        assistant(tool_use("SubagentHandback", message, n=3), n=3),
        tool_result(n=4),
    )


def text_host(final_text: str) -> str:
    """The text host: assistant text, no hand-back."""
    return jsonl(
        assistant(thinking(), n=1),
        assistant(text(final_text), n=2),
    )


def write(path, content: str) -> Path:
    p = Path(path)
    p.write_text(content, encoding="utf-8")
    return p
