"""The review-provenance verdict is read from the reply the caller received
(change `review-verdict-handback`, task 1.1): the last hand-back call's
message when nothing follows it, `last_assistant_message` otherwise.

Driven through `gates review provenance` and `hooks/record-review-provenance.sh`
with recorded host transcript shapes; no model runs.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

import _handback_fixture as hb  # noqa: E402
from _provenance_fixture import REPO, ProvRepo, env, payload  # noqa: E402

HOOK = REPO / "hooks" / "record-review-provenance.sh"
CLEAN = "Reviewed.\n\nverdict: clean"
FINDINGS = "Reviewed.\n\nverdict: findings"
NONE = "Reviewed, but the diff failed to load."


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = ProvRepo(self._tmp.name)
        self.repo.stage()

    def verdict_for(self, transcript_text, message=hb.NO_VERDICT_TEXT):
        path = hb.write(Path(self._tmp.name) / "t.jsonl", transcript_text)
        r = self.repo.provenance(transcript=path, message=message)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows = [x for x in self.repo.rows() if x["gate"] == "review-provenance"]
        self.assertEqual(len(rows), 1)
        return rows[0]["verdict"]


class TestHandBackIsTheReply(_Base):
    def test_handback_clean_with_verdictless_text(self):
        # Fails if the shim reads only last_assistant_message, so a hand-back host's clean review has no verdict.
        self.assertEqual(self.verdict_for(hb.handback_host(CLEAN)), "clean")

    def test_handback_findings(self):
        # Fails if the shim only ever reads `clean` from a hand-back.
        self.assertEqual(self.verdict_for(hb.handback_host(FINDINGS)), "findings")

    def test_handback_outranks_payload_text(self):
        # Fails if the payload's clean text is bound instead of the findings the caller received.
        self.assertEqual(self.verdict_for(hb.handback_host(FINDINGS), message=CLEAN), "findings")

    def test_handback_without_verdict_gives_none_despite_clean_payload(self):
        # Fails if the shim falls back to the payload's verdict the caller never saw.
        self.assertIsNone(self.verdict_for(hb.handback_host(NONE), message=CLEAN))

    def test_last_of_two_handbacks_wins(self):
        # Fails if the first hand-back is read instead of the one the caller saw last.
        t = hb.jsonl(
            hb.assistant(hb.tool_use("SubagentHandback", CLEAN, n=1), n=1),
            hb.assistant(hb.tool_use("SubagentHandback", FINDINGS, n=2), n=2),
        )
        self.assertEqual(self.verdict_for(t), "findings")

    def test_text_after_handback_is_the_reply(self):
        # Fails if a hand-back followed by newer assistant text still wins over last_assistant_message.
        t = hb.jsonl(
            hb.assistant(hb.tool_use("SubagentHandback", CLEAN, n=1), n=1),
            hb.assistant(hb.text(FINDINGS), n=2),
        )
        self.assertEqual(self.verdict_for(t, message=FINDINGS), "findings")

    def test_thinking_after_handback_does_not_displace_it(self):
        # Fails if any trailing block, not just text, ends the hand-back's hold.
        t = hb.jsonl(
            hb.assistant(hb.tool_use("SubagentHandback", CLEAN, n=1), n=1),
            hb.assistant(hb.thinking(), n=2),
        )
        self.assertEqual(self.verdict_for(t, message=NONE), "clean")

    def test_whitespace_only_text_after_handback_does_not_displace_it(self):
        # Fails if blank text counts as a newer reply.
        t = hb.jsonl(
            hb.assistant(hb.tool_use("SubagentHandback", CLEAN, n=1), n=1),
            hb.assistant(hb.text("  \n"), n=2),
        )
        self.assertEqual(self.verdict_for(t, message=NONE), "clean")


class TestFallsBackToPayload(_Base):
    def test_text_host_clean(self):
        # Fails if the transcript walk disturbs the text host's 0.15.0 reading.
        self.assertEqual(self.verdict_for(hb.text_host(CLEAN), message=CLEAN), "clean")

    def test_text_host_no_verdict(self):
        # Fails if a verdict is invented for a text host whose reply has none.
        self.assertIsNone(self.verdict_for(hb.text_host(NONE), message=NONE))

    def test_other_tool_message_is_ignored(self):
        # Fails if any tool call carrying input.message is taken as the reply.
        t = hb.jsonl(
            hb.assistant(hb.text(NONE), n=1),
            hb.assistant(hb.tool_use("Bash", CLEAN, n=2), n=2),
        )
        self.assertIsNone(self.verdict_for(t, message=NONE))

    def test_non_string_handback_message_is_ignored(self):
        # Fails if a hand-back with a non-string message crashes or is taken as the reply.
        t = hb.jsonl(
            hb.assistant(hb.text(NONE), n=1),
            hb.assistant(hb.tool_use("SubagentHandback", {"verdict": "clean"}, n=2), n=2),
        )
        self.assertEqual(self.verdict_for(t, message=FINDINGS), "findings")

    def test_non_utf8_transcript_falls_back(self):
        # Fails if an undecodable transcript refuses the row or loses the payload's verdict.
        path = Path(self._tmp.name) / "bad.jsonl"
        path.write_bytes(b"\xff\xfe\x00not utf8\xc3\x28\n")
        r = self.repo.provenance(transcript=path, message=FINDINGS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows = [x for x in self.repo.rows() if x["gate"] == "review-provenance"]
        self.assertEqual(rows[0]["verdict"], "findings")

    def test_transcript_with_no_json_falls_back(self):
        # Fails if a transcript with no JSON line refuses the row or loses the payload's verdict.
        self.assertEqual(self.verdict_for("not json\n\n{{{\n", message=FINDINGS), "findings")


class TestHookReadsBothShapes(_Base):
    def _hook(self, transcript_text, message):
        path = hb.write(Path(self._tmp.name) / "h.jsonl", transcript_text)
        body = payload(self.repo.root, "convention-review", "agent-9", path, message)
        return subprocess.run(
            ["bash", str(HOOK)], cwd=self.repo.root, input=json.dumps(body),
            capture_output=True, text=True, env=env(CLAUDE_PLUGIN_ROOT=str(REPO)))

    def test_hook_records_clean_for_both_hosts(self):
        # Fails if the hook path does not reach the transcript-aware shim for either host shape.
        shapes = {
            "handback": (hb.handback_host(CLEAN), hb.NO_VERDICT_TEXT),
            "text": (hb.text_host(CLEAN), CLEAN),
        }
        for name, (t, msg) in shapes.items():
            with self.subTest(host=name):
                r = self._hook(t, msg)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                rows = [x for x in self.repo.rows() if x["gate"] == "review-provenance"]
                self.assertEqual(rows[-1]["verdict"], "clean")


if __name__ == "__main__":
    unittest.main()
