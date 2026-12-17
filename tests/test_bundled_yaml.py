"""The bundled YAML parser (openspec change `bundle-pyyaml`, design D1-D7).

The shim reads every YAML file with one parser, PyYAML 6.0.4's pure-Python
package vendored under `vendor/pyyaml/`, loaded under a private module name so
a system `yaml` is neither used nor disturbed. What this module pins:
- the vendored files are exactly the pinned upstream release (the per-file
  digests are written here, independent of `SHA256SUMS`);
- what the shim reads from YAML text, as literal values, with no second parser
  to compare against;
- the shim never lets a system `yaml` decide a read, and fails loud with one
  line when its parser is missing;
- the parser is only ever reached through the safe loader.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _plugin_copy import copy_shim  # noqa: E402

VENDOR = REPO / "vendor" / "pyyaml"
SDIST_SHA256 = "e24bf71af8a432d7808fabff134d38dfe16d3cbb41f2873bb4b1e42422de0a1a"

# Design D1: the SHA-256 of each 6.0.4 upstream file, as PyPI's sdist holds it.
PINNED = {
    "LICENSE": "8d3928f9dc4490fd635707cb88eb26bd764102a7282954307d3e5167a577e8a4",
    "yaml/__init__.py": "c3033ab8f4197fd044ed55d20afc3f45773c18afbf66d85e1997386a5c911a86",
    "yaml/composer.py": "fcaa37d16afa783594794a5ab94193dcb720f503c19ce3d59539c8311189f453",
    "yaml/constructor.py": "aaad544d91634d2c1b8b7d89642184829994ff429a5ea539b0911fa03d95d4c5",
    "yaml/dumper.py": "3cb72d66563064ba7b5e679477046ebf89d8399d940670c8532f3e94a7cb17ea",
    "yaml/emitter.py": "8e086d694ede170837d5b1b407b45979aff6f40762f422a65eafd08e04290a44",
    "yaml/error.py": "021f73fada072546c4f63f8cf18a7181244ce4280b09cc15cc980b2d1176171a",
    "yaml/events.py": "e74fd392c810884e2ea7e94aa3f57e9c1cbeb402319083d0c58e6a0e1282787c",
    "yaml/loader.py": "5156becc8aa6905482218abf3e04869b835226db4763645fff3438fdbd5f1cdd",
    "yaml/nodes.py": "80f28d8fca4a09d87677882bde021820d9cf39a3b11a12405226211919cf13ce",
    "yaml/parser.py": "8a55a9e6fbe0a07146cef3990c8b45a068c3e83e369e1959ad9ca30306b4a09a",
    "yaml/reader.py": "d1d9b38ab3a20c6e17a38d519ee412ecaf6b918df18c78956ac7c330d4ea08dc",
    "yaml/representer.py": "22e58ff9c016f6c1ca1274b4802a926bcf78935060e1c813c5a0f021c6d143e6",
    "yaml/resolver.py": "f4bf9561f9b89961f1503d558385fbae30d12bfed565de9bf76c33abb63620a6",
    "yaml/scanner.py": "60433788b652690c17710460da5d91e0c753d3318fd85f5e1e42862a71f25906",
    "yaml/serializer.py": "0a1b85826854d35863e31808f0668abfabdf33606e8f06bd8bb7761401e3edc0",
    "yaml/tokens.py": "953408cd2570f0c83dc2fe39f7e4e388e41eeb05738aa69196a5f6ffcf6ba79e",
}
MODULES = sorted(Path(p).name for p in PINNED if p.startswith("yaml/"))


class TestVendoredFilesArePinned(unittest.TestCase):
    """The pin: a vendored file that drifts from the upstream release, a
    missing file or a stray one must fail `ci`, not pass review unread."""

    def test_there_are_sixteen_modules_and_a_license(self):
        self.assertEqual(len(PINNED), 17)
        self.assertEqual(len(MODULES), 16)

    def test_each_file_equals_its_pinned_digest(self):
        for rel, digest in PINNED.items():
            with self.subTest(file=rel):
                path = VENDOR / rel
                self.assertTrue(path.is_file(), f"{path} is missing")
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_sha256sums_names_exactly_the_pinned_paths_and_digests(self):
        path = VENDOR / "SHA256SUMS"
        self.assertTrue(path.is_file(), f"{path} is missing")
        listed = {}
        for raw in path.read_text().splitlines():
            m = re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", raw)
            self.assertIsNotNone(m, f"not `shasum -a 256` output: {raw!r}")
            self.assertNotIn(m.group(2), listed, f"{m.group(2)} is listed twice")
            listed[m.group(2)] = m.group(1)
        self.assertEqual(listed, PINNED)

    def test_the_yaml_directory_holds_exactly_the_sixteen_modules(self):
        directory = VENDOR / "yaml"
        self.assertTrue(directory.is_dir(), f"{directory} is missing")
        found = sorted(p.name for p in directory.iterdir() if p.name != "__pycache__")
        self.assertEqual(found, MODULES)
        self.assertNotIn("cyaml.py", found)

    def test_the_license_is_upstreams_mit_text(self):
        path = VENDOR / "LICENSE"
        self.assertTrue(path.is_file(), f"{path} is missing")
        first = path.read_text(encoding="utf-8").splitlines()[0]
        self.assertTrue(first.startswith("Copyright (c) 2017-2021 Ingy döt Net"), first)

    def test_the_readme_names_the_version_and_the_sdist_digest(self):
        path = VENDOR / "README.md"
        self.assertTrue(path.is_file(), f"{path} is missing")
        text = path.read_text(encoding="utf-8")
        self.assertIn("6.0.4", text)
        self.assertIn(SDIST_SHA256, text)


# ---------- the shim, and the helpers the cases share ---------------------------

GATES_SHIM = REPO / "bin" / "gates"

_loader = importlib.machinery.SourceFileLoader("gates_shim_bundled_yaml", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


def clean_env(**extra) -> dict:
    """The parent's environment minus what changes the shim's behaviour: no
    git variables, no `CLAUDECODE`, no inherited `PYTHONPATH`."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and k not in ("CLAUDECODE", "PYTHONPATH", "GATEDLOOP_PYTHON")}
    env.update(extra)
    return env


def make_repo(tmp: str, manifest: str = BASE) -> Path:
    root = Path(tmp) / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True,
                   capture_output=True, env=clean_env())
    (root / ".gates.yaml").write_text(manifest)
    return root


def run_shim(shim: Path, cwd: Path, *args: str, env: dict | None = None):
    return subprocess.run([sys.executable, str(shim), *args], cwd=cwd, capture_output=True,
                          text=True, env=env or clean_env(), timeout=120)


def surface(match_line: str) -> str:
    return BASE + f"surfaces:\n  - name: a\n    {match_line}\n"


def gate(ci_line: str) -> str:
    return f"gatesVersion: 1\ngates:\n  {ci_line}\n"


# ---------- what the bundled parser reads (design D5, D7) ------------------------

class TestMisparseCorpus(unittest.TestCase):
    """Each construct `_mini_yaml` mis-read (proposal, D5) now reads as YAML
    defines it. The expected values are PyYAML 6.0.4's, written literally."""

    def parse(self, text):
        return gates._parse_yaml_text(text)

    def test_a_multi_line_flow_list_is_the_list(self):
        # #369: it used to read as a string plus a stray key.
        text = "surfaces:\n  - name: a\n    match: [a/**,\n      b/**,\n      c/**]\n"
        self.assertEqual(self.parse(text),
                         {"surfaces": [{"name": "a", "match": ["a/**", "b/**", "c/**"]}]})

    def test_surfaces_items_at_column_zero_are_every_surface(self):
        text = "surfaces:\n- name: a\n  match: x\n- name: b\n  match: y\n"
        self.assertEqual(self.parse(text), {"surfaces": [{"name": "a", "match": "x"},
                                                         {"name": "b", "match": "y"}]})

    def test_a_literal_block_does_not_swallow_what_follows(self):
        self.assertEqual(self.parse("context: |\n  line1\n  line2\nrules: r\n"),
                         {"context": "line1\nline2\n", "rules": "r"})

    def test_a_folded_block(self):
        self.assertEqual(self.parse("d: >\n  a\n  b\n"), {"d": "a b\n"})

    def test_a_plain_multi_line_value_is_one_line(self):
        self.assertEqual(self.parse("a: one\n  two\n"), {"a": "one two"})

    def test_a_hash_inside_a_word_is_not_a_comment(self):
        self.assertEqual(self.parse("cmd: make test#1\n"), {"cmd": "make test#1"})
        self.assertEqual(self.parse("a: b#c\n"), {"a": "b#c"})

    def test_a_double_quoted_escape_is_decoded(self):
        self.assertEqual(self.parse('a: "x\\ty"\n'), {"a": "x\ty"})

    def test_a_doubled_single_quote_is_one_quote(self):
        self.assertEqual(self.parse("a: 'it''s'\n"), {"a": "it's"})

    def test_an_alias_reads_the_anchored_value(self):
        got = self.parse("a: &A [1, 2]\nb: *A\n")
        self.assertEqual(got, {"a": [1, 2], "b": [1, 2]})

    def test_a_document_start_marker_is_ignored(self):
        self.assertEqual(self.parse("---\na: 1\n"), {"a": 1})

    def test_an_empty_document_is_an_empty_mapping(self):
        self.assertEqual(self.parse(""), {})

    def test_a_merge_key_with_an_explicit_override(self):
        text = "base: &b {ci: make, unit: u}\ngates: {<<: *b, ci: other}\n"
        self.assertEqual(self.parse(text)["gates"], {"ci": "other", "unit": "u"})


class TestValuesYamlRetypes(unittest.TestCase):
    """The "silently changes" rows of D5: YAML 1.1 types, as PyYAML reads them."""

    def parse(self, text):
        return gates._parse_yaml_text(text)

    def test_colon_separated_digits_are_base_sixty(self):
        self.assertEqual(self.parse("a: 1:30\n"), {"a": 90})
        self.assertEqual(self.parse("a: 12:30:00\n"), {"a": 45000})

    def test_on_as_a_key_is_true(self):
        self.assertEqual(self.parse("on: x\n"), {True: "x"})

    def test_a_decimal_looking_key_is_a_float(self):
        self.assertEqual(self.parse("1.1: x\n"), {1.1: "x"})

    def test_a_leading_zero_is_octal(self):
        self.assertEqual(self.parse("a: 010\n"), {"a": 8})


class TestStopsParsing(unittest.TestCase):
    """The "stops parsing" rows of D5: the file is refused in one line naming
    the file, the position and the reason, never read leniently. The hint
    that follows is task 1.6's."""

    # label: (manifest, line, column, the parser's reason)
    ROWS = {
        "a glob starting with *": (surface("match: **/*.py"), 6, 13,
                                   "expected alphabetic or numeric character, but found '*'"),
        "a flow-list glob starting with *": (surface("match: [*.md, docs/**]"), 6, 14,
                                             "expected alphabetic or numeric character, but found '.'"),
        "a glob starting with !": (surface("match: !vendor/**"), 6, 12,
                                   "could not determine a constructor for the tag '!vendor/**'"),
        "a colon-space inside a value": (gate('ci: npm test && echo "status: ok"'), 3, 31,
                                         "mapping values are not allowed here"),
        "an anchor after a flow list": (gate("ci: [ -f Makefile ] && make test"), 3, 24,
                                        "expected alphabetic or numeric character, but found '&'"),
        "a quoted word, then more": (gate('ci: "make" test'), 3, 14,
                                     "expected <block end>, but found '<scalar>'"),
        "a value starting with @": (gate("ci: @foo"), 3, 7,
                                    "found character '@' that cannot start any token"),
        "a value starting with %": (gate("ci: %foo"), 3, 7,
                                    "found character '%' that cannot start any token"),
        "a value starting with a backtick": (gate("ci: `foo`"), 3, 7,
                                             "found character '`' that cannot start any token"),
        "a value starting with &&": (gate("ci: &&true"), 3, 8,
                                     "expected alphabetic or numeric character, but found '&'"),
        "an escape YAML does not define": (gate("ci: \"grep '\\d+'\""), 3, 15,
                                           "found unknown escape character 'd'"),
        "a tab in indentation": ("gatesVersion: 1\ngates:\n\tci: x\n", 3, 1,
                                 "found character '\\t' that cannot start any token"),
    }

    def test_each_row_is_refused_in_one_line_with_its_reason(self):
        for label, (text, line, col, reason) in self.ROWS.items():
            with self.subTest(row=label), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / ".gates.yaml"
                path.write_text(text)
                with self.assertRaises(gates.ManifestParseError) as cm:
                    gates._load(path)
                msg = str(cm.exception)
                self.assertEqual(len(msg.splitlines()), 1, msg)
                self.assertTrue(msg.startswith(
                    f"gatedloop: .gates.yaml could not be parsed at line {line}, column {col}: "
                    f"{reason}"), msg)


class TestRealFiles(unittest.TestCase):
    def test_this_repos_openspec_config_reads_rules_as_a_mapping_holding_tasks(self):
        # Under the old fallback `context: |` swallowed everything after it.
        config = gates._parse_yaml_text((REPO / "openspec" / "config.yaml").read_text())
        self.assertIsInstance(config.get("rules"), dict)
        self.assertIn("tasks", config["rules"])

    def test_369_a_multi_line_flow_list_lists_the_surface(self):
        manifest = (BASE + "surfaces:\n  - name: docs\n    match: [a/**,\n      b/**]\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, manifest)
            r = run_shim(GATES_SHIM, root, "surfaces", "--changed", "a/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("docs", r.stdout)


# ---------- the pin, as loaded ---------------------------------------------------

class TestTheLoadedParser(unittest.TestCase):
    def test_the_module_is_the_pinned_version_under_a_private_name(self):
        module = gates._bundled_yaml()
        self.assertEqual(module.__name__, "_gatedloop_yaml")
        self.assertEqual(module.__version__, "6.0.4")
        self.assertEqual(gates.BUNDLED_YAML_VERSION, "6.0.4")

    def test_it_is_the_pure_python_parser(self):
        self.assertIs(gates._bundled_yaml().__with_libyaml__, False)

    def test_the_module_comes_from_vendor_pyyaml(self):
        module = gates._bundled_yaml()
        self.assertEqual(Path(module.__file__).resolve(),
                         (VENDOR / "yaml" / "__init__.py").resolve())


# ---------- isolation from a system `yaml` (design D7) ------------------------------

FAKE_YAML = ('__version__ = "0.0-fake"\n'
             'def safe_load(*a, **k): raise RuntimeError("the fake yaml was used")\n'
             'def load(*a, **k): raise RuntimeError("the fake yaml was used")\n')


def fake_yaml_dir(tmp: str) -> Path:
    d = Path(tmp) / "fake"
    (d / "yaml").mkdir(parents=True)
    (d / "yaml" / "__init__.py").write_text(FAKE_YAML)
    return d


class TestIsolation(unittest.TestCase):
    def test_a_fake_yaml_on_pythonpath_is_never_used(self):
        # No `-I`: it ignores PYTHONPATH, so the case would prove nothing.
        with tempfile.TemporaryDirectory() as tmp:
            fake = fake_yaml_dir(tmp)
            env = clean_env(PYTHONPATH=str(fake), GATEDLOOP_PYTHON=sys.executable)
            control = subprocess.run([sys.executable, "-c", "import yaml; print(yaml.__version__)"],
                                     env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(control.stdout.strip(), "0.0-fake",
                             "the fake must be importable in this env: " + control.stderr)
            root = make_repo(tmp)
            r = subprocess.run([str(GATES_SHIM), "validate"], cwd=root, env=env,
                               capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("fake yaml", r.stdout + r.stderr)

    def _isolated(self, script: str, tmp: str):
        return subprocess.run([sys.executable, "-I", "-c", script], cwd=tmp, env=clean_env(),
                              capture_output=True, text=True, timeout=120)

    def test_a_fake_yaml_imported_first_stays_bound_and_unused(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = fake_yaml_dir(tmp)
            script = textwrap.dedent(f"""\
                import importlib.machinery, importlib.util, sys
                sys.path.insert(0, {str(fake)!r})
                import yaml
                assert yaml.__version__ == "0.0-fake", yaml.__version__
                fake = yaml
                loader = importlib.machinery.SourceFileLoader("gates_iso_first", {str(GATES_SHIM)!r})
                spec = importlib.util.spec_from_loader(loader.name, loader)
                shim = importlib.util.module_from_spec(spec)
                loader.exec_module(shim)
                got = shim._parse_yaml_text("a: [1,\\n  2]\\nb: 1:30\\n")
                assert got == {{"a": [1, 2], "b": 90}}, got
                assert sys.modules["yaml"] is fake, "the shim rebound yaml"
                print("ok")
                """)
            r = self._isolated(script, tmp)
        self.assertEqual(r.stdout.strip(), "ok", r.stdout + r.stderr)

    def test_with_no_yaml_bound_the_shim_binds_none_and_leaves_sys_path_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = textwrap.dedent(f"""\
                import importlib.machinery, importlib.util, sys
                before = list(sys.path)
                loader = importlib.machinery.SourceFileLoader("gates_iso_none", {str(GATES_SHIM)!r})
                spec = importlib.util.spec_from_loader(loader.name, loader)
                shim = importlib.util.module_from_spec(spec)
                loader.exec_module(shim)
                got = shim._parse_yaml_text("a: [1,\\n  2]\\n")
                assert got == {{"a": [1, 2]}}, got
                assert "yaml" not in sys.modules, "the shim bound `yaml`"
                assert sys.path == before, sys.path
                print("ok")
                """)
            r = self._isolated(script, tmp)
        self.assertEqual(r.stdout.strip(), "ok", r.stdout + r.stderr)


# ---------- a missing parser fails loud (design D2) ----------------------------------

class TestMissingParser(unittest.TestCase):
    def test_validate_in_a_plugin_without_vendor_refuses_in_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            (plugin / "bin").mkdir(parents=True)
            shutil.copy(GATES_SHIM, plugin / "bin" / "gates")
            self.assertFalse((plugin / "vendor").exists())
            root = make_repo(tmp)
            r = run_shim(plugin / "bin" / "gates", root, "validate")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("bundled YAML parser is missing", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertNotIn("could not be parsed", r.stderr)

    def test_a_copied_plugin_with_vendor_reads_the_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            copy_shim(plugin)
            root = make_repo(tmp)
            r = run_shim(plugin / "bin" / "gates", root, "validate")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


# ---------- only the safe loader (design D2, D7) ---------------------------------------

class TestOnlyTheSafeLoader(unittest.TestCase):
    def test_the_loader_is_a_safe_loader_subclass(self):
        self.assertTrue(issubclass(gates._yaml_loader(), gates._bundled_yaml().SafeLoader))

    def test_the_loader_is_built_once(self):
        self.assertIs(gates._yaml_loader(), gates._yaml_loader())

    def test_bin_gates_holds_one_load_call_and_it_passes_the_safe_loader(self):
        text = GATES_SHIM.read_text()
        self.assertEqual(len(re.findall(r"\.load\(", text)), 1)
        self.assertEqual(len(re.findall(r"Loader=", text)), 1)
        self.assertIn(".load(text, Loader=_yaml_loader())", text)

    def test_bin_gates_names_no_unsafe_loader(self):
        text = GATES_SHIM.read_text()
        for name in ("full_load", "unsafe_load", "FullLoader", "UnsafeLoader"):
            with self.subTest(name=name):
                self.assertNotIn(name, text)


class TestTheFallbackIsGone(unittest.TestCase):
    """Design D3: one parser. The fallback and every reader of it are deleted."""

    def test_the_shim_has_no_mini_yaml(self):
        self.assertFalse(hasattr(gates, "_mini_yaml"))


class TestDoctorAndInspectWithoutASystemYaml(unittest.TestCase):
    """Design D3/D4: nothing here depends on a `yaml` the machine may lack."""

    def test_doctor_in_a_plugin_without_vendor_warns_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            (plugin / "bin").mkdir(parents=True)
            shutil.copy(GATES_SHIM, plugin / "bin" / "gates")
            root = make_repo(tmp)
            r = run_shim(plugin / "bin" / "gates", root, "doctor")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"\[WARN\] yaml:")
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_schema_inspect_succeeds_with_yaml_hidden(self):
        runner = ("import runpy, sys; sys.modules['yaml'] = None; "
                  "sys.argv = ['gates'] + sys.argv[1:]; "
                  f"runpy.run_path({str(GATES_SHIM)!r}, run_name='__main__')")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            r = subprocess.run([sys.executable, "-c", runner, "schema", "inspect",
                                "--path", str(REPO / "packs" / "bugfix")],
                               cwd=root, env=clean_env(), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("PyYAML", r.stdout + r.stderr)
