# Bundled PyYAML

The shim reads every YAML file with this copy of PyYAML, loaded by path under a
private module name so a system `yaml` is neither used nor disturbed.

- Version: 6.0.4 (pure Python)
- Source: https://files.pythonhosted.org/packages/source/p/pyyaml/pyyaml-6.0.4.tar.gz
- sdist SHA-256: `e24bf71af8a432d7808fabff134d38dfe16d3cbb41f2873bb4b1e42422de0a1a`

## What is omitted

`yaml/cyaml.py` is omitted. It does `from yaml._yaml import CParser, CEmitter`,
an absolute import: under a private module name it would import the user's own
`yaml` package and bind `yaml` in `sys.modules`, the shadowing the loader exists
to avoid. Upstream `__init__.py` wraps `from .cyaml import *` in
`try/except ImportError` and sets `__with_libyaml__ = False`, so no other file
needs an edit.

Every other file is byte-identical to the sdist's `lib/yaml/` and `LICENSE`, and
is governed by `vendored-verbatim`: never edit one. `SHA256SUMS` lists their digests.

## Updating

1. Download the new sdist from the PyPI URL above (with the new version) into a scratch directory.
2. Check its SHA-256 against PyPI's published digest.
3. Copy `lib/yaml/*.py` except `cyaml.py` into `vendor/pyyaml/yaml/`, and `LICENSE` to `vendor/pyyaml/LICENSE`, unmodified.
4. In `vendor/pyyaml/`, run `shasum -a 256 LICENSE yaml/*.py > SHA256SUMS`.
5. Update `BUNDLED_YAML_VERSION` in `bin/gates`, the pinned digests in `tests/test_bundled_yaml.py`, and this file.
6. Regenerate the contract: `python3.15 tests/test_contract.py --write`.
7. Run `gates run ci`. The release then carries a `### Breaking` entry for the bump.
