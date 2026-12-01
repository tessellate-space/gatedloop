"""`loop.plan-returns` (openspec change `plan-send-backs`, task 4.1): validated,
reported by `gates plan check --json`, described in the schema and offered by the
adoption catalogue. Stdlib only; real repositories, shim as subprocess."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _send_backs_fixture import CHANGE, GATES_SHIM, REPO, make_repo, run  # noqa: E402


def check(root):
    r = run(root, "plan", "check", CHANGE, "--json")
    return r.returncode, json.loads(r.stdout)


class TestValidation(unittest.TestCase):
    def validate(self, value):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=(f"plan-returns: {value}",))
            return run(root, "validate")

    def test_record_and_skip_pass(self):
        for value in ("record", "skip"):
            with self.subTest(value=value):
                r = self.validate(value)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_on_and_true_fail_naming_the_key_and_both_values(self):
        # `on` is a boolean to PyYAML and a string to the zero-dependency parser;
        # both must be refused.
        for value in ("on", "true", "off", "yes", "maybe"):
            with self.subTest(value=value):
                r = self.validate(value)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                err = r.stdout + r.stderr
                self.assertIn("loop.plan-returns", err)
                self.assertIn("record", err)
                self.assertIn("skip", err)


class TestPlanCheckReportsReturns(unittest.TestCase):
    def test_unset_reports_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=())
            code, doc = check(root)
            self.assertEqual((code, doc["returns"]), (0, "skip"))

    def test_declared_record_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=("plan-returns: record",))
            self.assertEqual(check(root)[1]["returns"], "record")

    def test_declared_skip_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=("plan-returns: skip",))
            self.assertEqual(check(root)[1]["returns"], "skip")

    def test_it_is_independent_of_plan_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=("plan-preflight: run", "plan-returns: record"))
            doc = check(root)[1]
            self.assertEqual((doc["preflight"], doc["returns"]), ("run", "record"))


class TestSchema(unittest.TestCase):
    def test_the_manifest_schema_describes_the_key(self):
        schema = json.loads((REPO / "schema" / "gates.schema.json").read_text())
        loop = schema["properties"]["loop"]["properties"]
        self.assertIn("plan-returns", loop)
        text = json.dumps(loop["plan-returns"])
        self.assertIn("record", text)
        self.assertIn("skip", text)


class TestAdoptionCatalogue(unittest.TestCase):
    """The shim finds the catalogue and the installed version relative to
    itself, so each case runs a copy of the plugin whose version is set here."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.plugin = Path(self._tmp.name) / "plugin"
        self.plugin.mkdir()
        for name in ("bin", "adoption", ".claude-plugin", "schema", "rules"):
            shutil.copytree(REPO / name, self.plugin / name)

    def status(self, version, loop_lines):
        pj = self.plugin / ".claude-plugin" / "plugin.json"
        data = json.loads(pj.read_text())
        data["version"] = version
        pj.write_text(json.dumps(data))
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, loop_lines=loop_lines)
            r = run(root, "adoption", "status", "--json", shim=self.plugin / "bin" / "gates")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return {x["id"]: x for x in json.loads(r.stdout)["undecided"]}

    def test_listed_on_0_14_0_with_the_key_unset(self):
        item = self.status("0.14.0", ())["plan-returns"]
        self.assertEqual(item["since"], "0.14.0")

    def test_not_listed_on_0_13_0(self):
        self.assertNotIn("plan-returns", self.status("0.13.0", ()))

    def test_not_listed_once_the_key_is_declared(self):
        self.assertNotIn("plan-returns", self.status("0.14.0", ("plan-returns: skip",)))
        self.assertNotIn("plan-returns", self.status("0.14.0", ("plan-returns: record",)))

    def test_the_catalogue_item_has_the_decided_shape(self):
        items = {x["id"]: x for x in
                 json.loads((REPO / "adoption" / "catalog.json").read_text())["items"]}
        item = items["plan-returns"]
        self.assertEqual(item["since"], "0.14.0")
        self.assertIsNone(item["applies_when"])
        self.assertEqual(item["detector"], {"kind": "manifest-key", "key": "loop.plan-returns"})
        self.assertEqual(item["action"], {"kind": "manifest-key", "key": "loop.plan-returns"})
        self.assertEqual({o.get("value") for o in item["options"]}, {None, "record", "skip"})
        self.assertEqual([o["answer"] for o in item["options"]
                          if o.get("value") is None], ["declined"])
        self.assertIn("ledger", item["question"])
        self.assertIn("committed", item["question"])


if __name__ == "__main__":
    unittest.main()
