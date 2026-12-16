"""The vendored parser is gated like code that every command runs (openspec
change `bundle-pyyaml`, design D8).

The regressions:
- a change under `vendor/` reaching no review rule, so a parser bump is judged
  by nothing (the `vendor` surface carries `vendored-verbatim`);
- a plan naming `vendor/` getting a light preflight when a bump reaches every
  command (`blast-radius: high`);
- `scripts/test-parallel --affected` matching vendored file names (`parser`,
  `error`, `nodes`) against unrelated modules, instead of running everything
  when `vendor/` changes.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import fnmatch
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
TEST_PARALLEL = REPO / "scripts" / "test-parallel"

_loader = importlib.machinery.SourceFileLoader("gates_shim_vendor_gating", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)


def manifest() -> dict:
    return gates._parse_yaml_text((REPO / ".gates.yaml").read_text())


class TestTheVendorSurface(unittest.TestCase):
    def surface(self) -> dict:
        found = [s for s in manifest()["surfaces"] if s.get("name") == "vendor"]
        self.assertEqual(len(found), 1, "expected one `vendor` surface in .gates.yaml")
        return found[0]

    def test_it_matches_everything_under_vendor(self):
        self.assertEqual(self.surface()["match"], "vendor/**")

    def test_it_carries_the_vendoring_rule_and_the_shim_rule(self):
        rules = self.surface()["rules"]
        self.assertIn("vendored-verbatim", rules)
        self.assertIn("zero-dep-shim", rules)

    def test_its_blast_radius_is_high(self):
        self.assertEqual(self.surface()["blast-radius"], "high")

    def test_it_scopes_its_ci_like_the_shim_surface(self):
        by_name = {s["name"]: s for s in manifest()["surfaces"]}
        self.assertEqual(by_name["vendor"]["gates"]["ci"], by_name["shim"]["gates"]["ci"])

    def test_the_manifest_still_validates(self):
        self.assertEqual(gates._errors(manifest(), REPO), [])


class TestAVendorChangeRunsEveryModule(unittest.TestCase):
    def test_a_vendored_file_matches_a_glob_in_everything(self):
        loader = importlib.machinery.SourceFileLoader("test_parallel_vendor_gating",
                                                      str(TEST_PARALLEL))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        path = "vendor/pyyaml/yaml/parser.py"
        self.assertTrue(any(fnmatch.fnmatch(path, glob) for glob in module.EVERYTHING),
                        f"no glob in EVERYTHING matches {path}: {module.EVERYTHING}")
