"""Tests for schema dispatch (schema-declared-flow, issue #32).

The route `tdd-apply` takes for a change is decided from the schema's declared
flow (`gatedloop.flow`) and from whether its `apply` block tracks anything —
never from the schema's name (design D1/D2). Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

_loader = importlib.machinery.SourceFileLoader("gates_shim_schema_dispatch", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)


class TestSchemaFlow(unittest.TestCase):
    """Design D1: the flow is a declared property, closed list, fail loud."""

    def test_undeclared_flow_defaults_to_per_task(self):
        self.assertEqual(gates.schema_flow({"name": "spec-driven"}), "per-task")
        self.assertEqual(gates.schema_flow({"gatedloop": {}}), "per-task")

    def test_declared_regression_first_is_read(self):
        data = {"name": "acme-bugfix", "gatedloop": {"flow": "regression-first"}}
        self.assertEqual(gates.schema_flow(data), "regression-first")

    def test_unknown_flow_fails_loud_naming_value_and_known_flows(self):
        # The silent fall-through #32 reported must not come back as a
        # silent fallback to per-task on a typo.
        with self.assertRaises(gates.SchemaDispatchError) as cm:
            gates.schema_flow({"gatedloop": {"flow": "regresion-first"}})
        msg = str(cm.exception)
        self.assertIn("regresion-first", msg)
        for known in ("per-task", "regression-first"):
            self.assertIn(known, msg)

    def test_non_mapping_gatedloop_block_fails_loud(self):
        with self.assertRaises(gates.SchemaDispatchError):
            gates.schema_flow({"gatedloop": "regression-first"})


TRACKED_APPLY = {"requires": ["tasks"], "tracks": "tasks.md", "instruction": "go"}
# Issue #32's `epic`: an apply block with requires and prose, no tracks.
EPIC_APPLY = {"requires": ["epic"], "instruction": "An epic is never implemented.\n"}


class TestDispatchRoute(unittest.TestCase):
    """Design D2's table, and the name-blindness #32 asked for."""

    def test_no_apply_refuses(self):
        r = gates.dispatch_route({"name": "architecture"})
        self.assertEqual(r["route"], "refuse")
        self.assertFalse(r["has_apply"])
        self.assertFalse(r["implementable"])

    def test_apply_without_tracks_refuses_like_no_apply(self):
        r = gates.dispatch_route({"name": "epic", "apply": EPIC_APPLY})
        self.assertEqual(r["route"], "refuse")
        self.assertTrue(r["has_apply"])
        self.assertFalse(r["implementable"])
        self.assertIn("tracks", r["reason"])

    def test_tracked_apply_without_flow_runs_per_task(self):
        r = gates.dispatch_route({"name": "spec-driven", "apply": TRACKED_APPLY})
        self.assertEqual(r["route"], "per-task")
        self.assertEqual(r["flow"], "per-task")
        self.assertTrue(r["implementable"])

    def test_fork_under_another_name_keeps_regression_first(self):
        data = {"name": "acme-bugfix", "apply": TRACKED_APPLY,
                "gatedloop": {"flow": "regression-first"}}
        self.assertEqual(gates.dispatch_route(data)["route"], "regression-first")

    def test_schema_named_bugfix_without_flow_is_routed_by_structure(self):
        r = gates.dispatch_route({"name": "bugfix", "apply": TRACKED_APPLY})
        self.assertEqual(r["route"], "per-task")

    def test_flow_on_non_implementable_schema_refuses_naming_contradiction(self):
        data = {"name": "odd", "apply": EPIC_APPLY, "gatedloop": {"flow": "regression-first"}}
        r = gates.dispatch_route(data)
        self.assertEqual(r["route"], "refuse")
        self.assertIn("regression-first", r["reason"])

    def test_unknown_flow_raises_rather_than_routing(self):
        data = {"name": "x", "apply": TRACKED_APPLY, "gatedloop": {"flow": "yolo"}}
        with self.assertRaises(gates.SchemaDispatchError):
            gates.dispatch_route(data)


SPEC_DRIVEN_SHAPED = """\
name: spec-driven
version: 1
description: Default OpenSpec workflow - proposal → specs → design → tasks
artifacts:
  - id: proposal
    generates: proposal.md
    template: proposal.md
    instruction: |
      Create the proposal document.

      apply:
        tracks: not-a-real-block.md
    requires: []
  - id: tasks
    generates: tasks.md
    requires:
      - proposal

apply:
  requires: [tasks]
  tracks: tasks.md
  instruction: |
    Read context files, work through pending tasks, mark complete as you go.
    Pause if you hit blockers or need clarification.
"""

# Issue #32's `epic`: an apply block with requires and a multi-line
# instruction, but no tracks.
EPIC_SHAPED = """\
name: epic
version: 1
description: An epic groups changes; it is never implemented itself.
artifacts:
  - id: epic
    generates: epic.md
    requires: []
apply:
  requires:
    - epic
  instruction: >
    An epic is never implemented. Its children are.

    Archive it once every child change has shipped.
"""


class TestShippedAndShapedSchemasRoute(unittest.TestCase):
    """Design D3: one parser decides every route, on every shape we ship or
    were shown."""

    FIXTURES = {
        "packs/bugfix": (REPO / "packs" / "bugfix" / "schema.yaml").read_text(),
        "packs/architecture": (REPO / "packs" / "architecture" / "schema.yaml").read_text(),
        "spec-driven-shaped": SPEC_DRIVEN_SHAPED,
        "#32 epic": EPIC_SHAPED,
    }

    def test_known_routes(self):
        routes = {label: gates.dispatch_route(gates.dispatch_data_from_text(text))["route"]
                  for label, text in self.FIXTURES.items()}
        self.assertEqual(routes["packs/bugfix"], "regression-first")
        self.assertEqual(routes["packs/architecture"], "refuse")
        self.assertEqual(routes["spec-driven-shaped"], "per-task")
        self.assertEqual(routes["#32 epic"], "refuse")

    def test_dispatch_reads_what_the_manifest_parser_reads(self):
        for label, text in self.FIXTURES.items():
            with self.subTest(schema=label):
                self.assertEqual(gates.dispatch_data_from_text(text), gates._parse_yaml_text(text))

    def test_a_flow_mapping_with_an_anchor_routes_per_task(self):
        # The scoped reader refused this shape; the full parser reads it.
        data = gates.dispatch_data_from_text("name: x\napply: {tracks: &t tasks.md}\n")
        self.assertEqual(data["apply"]["tracks"], "tasks.md")
        self.assertEqual(gates.dispatch_route(data)["route"], "per-task")


class TestShippedBugfixPackDeclaresItsFlow(unittest.TestCase):
    """Task 4.1: the shipped bugfix pack opts into regression-first by
    declaration, so dispatch no longer needs its name -- and the namespaced
    key must not cost the pack its OpenSpec validity (design Risks)."""

    PACK = REPO / "packs" / "bugfix"

    def test_bugfix_pack_routes_regression_first(self):
        text = (self.PACK / "schema.yaml").read_text()
        self.assertEqual(gates.dispatch_route(gates.dispatch_data_from_text(text))["route"],
                         "regression-first")

    def test_bugfix_pack_still_passes_openspec_schema_validate(self):
        import shutil, subprocess, tempfile
        if shutil.which("openspec") is None:
            self.skipTest("OpenSpec CLI not on PATH; cannot run `openspec schema validate`")
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(self.PACK, Path(d) / "openspec" / "schemas" / "bugfix")
            r = subprocess.run(["openspec", "schema", "validate", "bugfix"],
                               cwd=d, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestResolveSchemaDir(unittest.TestCase):
    """Task 3.1: inspect and dispatch resolve a schema name the same way, so
    they can never disagree about which schema.yaml they read."""

    def test_relative_path_resolves_against_root(self):
        root = Path("/proj")
        self.assertEqual(gates.resolve_schema_dir(root, None, "packs/bugfix"), root / "packs" / "bugfix")

    def test_name_resolved_through_openspec_schema_which(self):
        fake = mock.Mock(stdout='{"name": "acme-bugfix", "path": "/proj/openspec/schemas/acme-bugfix"}')
        with mock.patch.object(gates.subprocess, "run", return_value=fake) as run:
            got = gates.resolve_schema_dir(Path("/proj"), "acme-bugfix", None)
        self.assertEqual(got, Path("/proj/openspec/schemas/acme-bugfix"))
        self.assertEqual(run.call_args.args[0], ["openspec", "schema", "which", "acme-bugfix", "--json"])

    def test_unresolvable_name_fails_loud(self):
        with mock.patch.object(gates.subprocess, "run", side_effect=OSError("no openspec")):
            with self.assertRaises(SystemExit) as cm:
                gates.resolve_schema_dir(Path("/proj"), "ghost", None)
        self.assertIn("ghost", str(cm.exception.code))

    def test_neither_name_nor_path_fails_loud(self):
        with self.assertRaises(SystemExit):
            gates.resolve_schema_dir(Path("/proj"), None, None)


class TestCmdSchemaDispatch(unittest.TestCase):
    """Task 3.2 / design D3: the route is data -- exit 0 for every decided
    route, `refuse` included; non-zero only when no route can be decided."""

    def _run(self, schema_text, as_json=True):
        import argparse, contextlib, io, tempfile
        with tempfile.TemporaryDirectory() as d:
            if schema_text is not None:
                (Path(d) / "schema.yaml").write_text(schema_text)
            args = argparse.Namespace(name="whatever", path=d, json=as_json)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = gates.cmd_schema_dispatch({}, Path(d), args)
            return rc, buf.getvalue()

    def test_json_object_for_regression_first_fork(self):
        import json
        text = "name: acme-bugfix\napply:\n  tracks: tasks.md\ngatedloop:\n  flow: regression-first\n"
        rc, out = self._run(text)
        self.assertEqual(rc, 0)
        obj = json.loads(out)
        self.assertEqual(obj["schema"], "whatever")
        self.assertEqual(obj["route"], "regression-first")
        self.assertEqual(set(obj), {"schema", "route", "reason", "has_apply", "implementable", "flow"})

    def test_refuse_is_a_decision_and_exits_zero(self):
        import json
        rc, out = self._run("name: architecture\nartifacts: []\n")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["route"], "refuse")

    def test_unknown_flow_exits_non_zero(self):
        with self.assertRaises(SystemExit) as cm:
            self._run("apply:\n  tracks: t.md\ngatedloop:\n  flow: yolo\n")
        self.assertNotIn(cm.exception.code, (0, None))
        self.assertIn("yolo", str(cm.exception.code))

    def test_a_repeated_apply_key_is_refused_in_one_line(self):
        # D11 keeps the refusal the scoped reader made.
        with self.assertRaises(SystemExit) as cm:
            self._run("apply:\n  tracks: a.md\nname: x\napply:\n  requires: [a]\n")
        message = str(cm.exception.code)
        self.assertTrue(message.startswith("gatedloop: cannot decide a route"), message)
        self.assertIn("found duplicate key 'apply'", message)
        self.assertEqual(len(message.splitlines()), 1, message)

    def test_a_flow_mapping_apply_routes_per_task(self):
        import json
        rc, out = self._run("name: odd\napply: {tracks: &t tasks.md}\n")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["route"], "per-task")

    def test_missing_schema_file_exits_non_zero(self):
        with self.assertRaises(SystemExit) as cm:
            self._run(None)
        self.assertNotIn(cm.exception.code, (0, None))

    def test_human_output_names_the_route(self):
        rc, out = self._run("apply:\n  tracks: t.md\n", as_json=False)
        self.assertEqual(rc, 0)
        self.assertIn("per-task", out)


if __name__ == "__main__":
    unittest.main()
