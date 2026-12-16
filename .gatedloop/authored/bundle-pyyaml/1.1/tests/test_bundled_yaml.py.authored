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
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent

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
