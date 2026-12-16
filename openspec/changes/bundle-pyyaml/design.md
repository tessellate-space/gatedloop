# Design

## Context

The problem is in proposal.md, under Why. This section covers where the YAML reads happen in `bin/gates` on `origin/main` (dbeeb342):

- **`_parse_yaml_text(text)`.** It tries `import yaml` and calls `yaml.safe_load(text) or {}`. On `ImportError` it calls `_mini_yaml(text)`. Every on-disk YAML read goes through `_load(path)`, which:
  - scans for conflict markers first;
  - sends any parser exception through `_yaml_parse_error` (`loop-hardening` D6), which produces a one-line `ManifestParseError` (a `ValueError`) built from PyYAML's `problem_mark` and `problem`.

  `_openspec_yaml_at_ref` and the batch reader call `_parse_yaml_text` on `git show` output.
- **`_mini_yaml` and its helpers.** These are `_strip_comment`, `_scalar`, `_flow_mapping`, `_split_quote_aware`, `_partition_quote_aware`, `_has_bare_char`, `_DECIMAL_RE` and whatever else exists only for them. The parser itself starts at `def _mini_yaml`.
- **`dispatch_data_from_text`.** It uses PyYAML when importable, and otherwise `read_dispatch_blocks`. That is a scoped reader (`_DISPATCH_READ_KEY`, `_DISPATCH_BLOCK_OPEN_RE`, `_TOP_KEY_RE`, `_CHILD_KEY_RE`, `_YAML_NULLS`, `_YAML_NON_STRING_RE`, `_dispatch_fail`, `_dispatch_scalar`, `read_dispatch_blocks`) that refuses any shape it does not know (schema-declared-flow D4).
- **`cmd_schema_inspect`.** It refuses when `_pyyaml_importable()` is false.
- **`gates doctor`.** `doctor_checks(..., yaml_importable=...)` emits a `pyyaml` row, ok when PyYAML imports and a warning otherwise. The warning text is `PYYAML_ABSENT_HINT`.
- **Hooks.** No `hooks/*.py` and no `scripts/*` file imports `yaml`. The hooks call the shim.

Two facts were checked during planning:

- **The bundled copy loads and parses correctly.** PyYAML 6.0.5's pure-Python package, loaded under a private name with `importlib`, imports and parses every mis-parse case in proposal.md on Python 3.13.12, 3.14.4 and 3.15.2. A foreign `yaml` package already imported stays untouched. Loading it takes about 9 ms and parsing this repo's `.gates.yaml` about 2 ms.
- **What breaks in the suite when the bundled copy replaces both fallbacks.** A scratch copy of the tree, with `_parse_yaml_text` and `dispatch_data_from_text` switched to the bundled copy and `_mini_yaml` still present, failed 21 of 334 modules. The causes were:
  - the fixtures that copy `bin/gates` alone into a scratch plugin directory, since the bundled package is then absent (the error surfaced as a misleading "could not be parsed" line);
  - the scoped-reader tests;
  - tests that needed a `.git` directory the scratch copy lacked.

  No test failed on a semantic difference.

## Goals / Non-Goals

**Goals:**

- one YAML parser, identical on every machine and every supported Python (3.13 and up, see D9);
- nothing to install;
- the pin can be verified in `ci`;
- a missing bundled parser fails loud with a useful line;
- every adopter-visible difference is listed for the release notes.

**Non-Goals:**

- **Writing YAML.** The shim keeps editing `.openspec.yaml` line by line (`_write_approval_keys`, `_plan_bind_tree`), and the dumper is not used.
- **Changing what any manifest key means.**
- **Exposing YAML's full type system as manifest features.** Anchors parse because PyYAML parses them, but no doc advertises them.
- **The libyaml speed-up.** Manifests are small.
- **`gates schema dispatch`'s help string.** "(needs no PyYAML)" stays: it is still true, since nothing has to be installed, and changing it would only churn `tests/parser-structure.json`.

## Decisions

### D1. Where it lives: `vendor/pyyaml/`, byte-identical to PyYAML 6.0.5, without `cyaml.py`

Layout:

```
vendor/pyyaml/
  README.md      version, source URL, sdist sha256, what is omitted and why, update procedure
  LICENSE        upstream LICENSE, verbatim (MIT)
  SHA256SUMS     `shasum -a 256` format, paths relative to vendor/pyyaml/: LICENSE and each yaml/*.py
  yaml/          upstream lib/yaml/*.py except cyaml.py (16 files)
```

- **Source.** `https://files.pythonhosted.org/packages/source/p/pyyaml/pyyaml-6.0.5.tar.gz`, sdist sha256 `0a4ff1cc504d5eb9d6b29df2b701379809d9a98a6d30c09a0ae135feb9b3b5f4` (PyPI's published digest, checked during planning).
- **Version.** 6.0.5 is the latest 6.0.x. Its `requires_python` is `>=3.10`. It was released 2026-12-14, and it fixes merge-key regressions and limits base-60 int construction. 6.0.4 (2026-11-20) is the fallback if the reviewer wants a release that has been out longer (see the PR body). Swapping versions changes only the README, SHA256SUMS, `BUNDLED_YAML_VERSION` and the test's pinned hashes.
- **Why `cyaml.py` is omitted.** It does `from yaml._yaml import CParser, CEmitter`, an **absolute** import. Under a private module name, that would import the user's own `yaml` package and bind `yaml` in `sys.modules`, which is exactly the shadowing D2 forbids. Upstream `__init__.py` already wraps `from .cyaml import *` in `try/except ImportError` and sets `__with_libyaml__ = False`, so leaving the file out needs no edit to any other file. Every remaining module imports its siblings relatively (`from .error import *`) or from the stdlib.
- **The pinned hashes.** These are the SHA-256 digests of the upstream files, which the test pins (D7):

```
8d3928f9dc4490fd635707cb88eb26bd764102a7282954307d3e5167a577e8a4  LICENSE
e10e69ae910866e2fc82d2a2ee1f421a8ac41a570f69a1f3bee6a63f0538ca06  yaml/__init__.py
fcaa37d16afa783594794a5ab94193dcb720f503c19ce3d59539c8311189f453  yaml/composer.py
20cf75ab5706fb4e4b81b0a06c3ba919ef9a8ecc5dfc1adc64bf562d127e2786  yaml/constructor.py
3cb72d66563064ba7b5e679477046ebf89d8399d940670c8532f3e94a7cb17ea  yaml/dumper.py
8e086d694ede170837d5b1b407b45979aff6f40762f422a65eafd08e04290a44  yaml/emitter.py
021f73fada072546c4f63f8cf18a7181244ce4280b09cc15cc980b2d1176171a  yaml/error.py
e74fd392c810884e2ea7e94aa3f57e9c1cbeb402319083d0c58e6a0e1282787c  yaml/events.py
5156becc8aa6905482218abf3e04869b835226db4763645fff3438fdbd5f1cdd  yaml/loader.py
fa376a112df9aa885aaae228fd47ca5c0aac5075e7bfb61b1ee7300e53fe2df7  yaml/nodes.py
8a55a9e6fbe0a07146cef3990c8b45a068c3e83e369e1959ad9ca30306b4a09a  yaml/parser.py
d1d9b38ab3a20c6e17a38d519ee412ecaf6b918df18c78956ac7c330d4ea08dc  yaml/reader.py
22e58ff9c016f6c1ca1274b4802a926bcf78935060e1c813c5a0f021c6d143e6  yaml/representer.py
f4bf9561f9b89961f1503d558385fbae30d12bfed565de9bf76c33abb63620a6  yaml/resolver.py
60433788b652690c17710460da5d91e0c753d3318fd85f5e1e42862a71f25906  yaml/scanner.py
0a1b85826854d35863e31808f0668abfabdf33606e8f06bd8bb7761401e3edc0  yaml/serializer.py
953408cd2570f0c83dc2fe39f7e4e388e41eeb05738aa69196a5f6ffcf6ba79e  yaml/tokens.py
```

**Rejected alternatives:**

- *A single-file amalgamation.* It would no longer be byte-comparable with upstream.
- *Trimming the dumper, emitter, representer and serializer* (about 2,000 lines). `__init__.py` imports them unconditionally, so trimming means editing upstream files and losing the byte-identity check.
- *`bin/_yaml/`.* `bin/` is on adopters' PATH, and a package directory there is clutter.
- *A git submodule.* The plugin installer copies the directory, and submodules are not guaranteed to be populated.

### D2. How it loads: by path, under a private name, cached

All of the following lives in `bin/gates` near `_parse_yaml_text`:

- `BUNDLED_YAML_VERSION = "6.0.5"`.
- `_BUNDLED_YAML_MODULE = "_gatedloop_yaml"`.
- `_bundled_yaml_dir()` returns `Path(__file__).resolve().parent.parent / "vendor" / "pyyaml" / "yaml"`. This is the same idiom `cmd_init` uses to find `templates/`, so it satisfies `plugin-relative-paths` and `self-contained-plugin`: no absolute path and no `CLAUDE_PLUGIN_ROOT` lookup. It works in the repo, in the plugin cache and in a copied plugin.
- `class BundledYamlMissing(ManifestParseError)`. Its message is `gatedloop: the bundled YAML parser is missing or damaged (looked in <dir>): reinstall the plugin` and it carries `.detail`. Because it subclasses `ManifestParseError`, every existing `except ManifestParseError` (`load_manifest`, the author-reads hook) prints it as one line, and callers that treat a `ValueError` as "cannot decide" still fail closed.
- `_bundled_yaml()` returns the module, built once per process:
  1. If `sys.modules.get(_BUNDLED_YAML_MODULE)` exists and its `__file__` resolves to `_bundled_yaml_dir() / "__init__.py"`, return it. This lets several in-process loads of the shim, as the tests do, share one copy.
  2. If `__init__.py` is not a file there, raise `BundledYamlMissing`.
  3. Otherwise:
     - build `importlib.util.spec_from_file_location(_BUNDLED_YAML_MODULE, init, submodule_search_locations=[str(dir)])`;
     - create the module with `module_from_spec`;
     - register `sys.modules[_BUNDLED_YAML_MODULE]` **before** `exec_module`, since the relative imports need it;
     - call `exec_module`.

     On any exception during exec, pop the `sys.modules` entry and raise `BundledYamlMissing` with the exception's one-line text.
  4. If the module's `__version__ != BUNDLED_YAML_VERSION`, raise `BundledYamlMissing`, with the message naming both versions.

  It never touches `sys.path` and never binds `yaml`.
- `_parse_yaml_text(text)` becomes `return _bundled_yaml().safe_load(text) or {}`. Only the safe loader is ever used, and no other `load` entry point is called anywhere in `bin/gates`.
- `_load(path)` adds `except BundledYamlMissing: raise` ahead of its existing broad `except`, so a missing parser is never reported as "`.gates.yaml` could not be parsed".

**Always the bundled copy, even when a system PyYAML exists.** One parser is the point. A system PyYAML could be 5.x (different YAML 1.1 edge cases), or a different 6.0.x. "Use the system one if present" would bring back the original defect at a smaller size.

**Rejected alternatives:**

- *Prepending `vendor/pyyaml` to `sys.path` and doing `import yaml`.* It shadows the user's `yaml` for anything else in the process, and it is itself shadowed when `yaml` was imported first.
- *Lazy loading only inside `gates schema inspect`.* Every command reads the manifest.

### D3. What is removed

The following are deleted:

- **The fallback parser:** `_mini_yaml` and every helper used only by it. The implementer confirms each with `grep -n '<name>(' bin/gates` showing no other caller before deleting it. Helpers used elsewhere stay; `_split_quote_aware`, for one, is checked this way.
- **The import branches:** the `try: import yaml` / `except ImportError` branches in `_parse_yaml_text` and `dispatch_data_from_text`.
- **The scoped dispatch reader:** everything in the "scoped reader dispatch uses without PyYAML" section (D4 of schema-declared-flow) except `SchemaDispatchError`, which `dispatch_route` and `cmd_schema_dispatch` still raise for an unknown flow. `dispatch_data_from_text(text)` becomes `return _parse_yaml_text(text)`. **Why it goes:** its only reason to exist was that `_mini_yaml` under-read schemas and PyYAML might be missing, and neither is true now. Keeping it would be a second parser for two keys. A schema that is not valid YAML raises the bundled parser's error, and `cmd_schema_dispatch`'s existing `except Exception` already exits with one `gatedloop: cannot decide a route for schema at <dir>: <error>` line (the new `workflow-packs` scenario). Its docstring and the comment on that `except` lose "the scoped reader" and "PyYAML".
- **The inspect guard:** `_pyyaml_importable`, `PYYAML_ABSENT_HINT`, and the PyYAML guard and its comment in `cmd_schema_inspect`. `gates schema inspect` now always runs.

These are kept:

- **The conflict-marker scan in `_load`.** It still gives a better message than the scanner error. Its docstring loses the `_mini_yaml` sentence.
- **`_is_off`.** It keeps accepting `False` and `"off"`: a quoted `"off"` is still a string. Its comment and the `PLAN_PREFLIGHT_MODES` comment are reworded to describe one parser: `on` is refused because YAML 1.1 reads it as `True`.

**Rejected alternative:** keeping `read_dispatch_blocks` as defence in depth. It would be a second reader that can disagree with the first, which is the defect class this change removes.

### D4. `gates doctor`'s row

- `doctor_checks`'s `yaml_importable=None` parameter is replaced by `yaml_parser=_NOT_CHECKED`. Its value is the bundled version string, or `None` when `_bundled_yaml()` raised.
- The row title becomes `yaml`:
  - ok: `YAML is read by the bundled PyYAML <version> (pure Python, vendor/pyyaml); nothing to install.`
  - warn when `None`: `The bundled YAML parser is missing or damaged (looked in <dir>); reinstall the plugin. Every command that reads .gates.yaml will refuse until it is.`
- `cmd_doctor` passes the version from a guarded `_bundled_yaml()` call.
- The doctor stays advisory and exits 0.

Doctor lines are not in the public contract (`docs/stability.md`, "a human-readable line"), so renaming the row from `pyyaml` to `yaml` is not breaking.

### D5. Behaviour adopters will see, and the release notes

There are no differences for an adopter whose interpreter had PyYAML 6.x, and planning found none for one with PyYAML 5.4+ on the keys gatedloop reads. For an adopter without PyYAML (the 0.15 default), every manifest, `openspec/config.yaml`, `.openspec.yaml` and `schema.yaml` is now read as PyYAML reads it. The differences, each checked against `_mini_yaml` during planning:

| Written | `_mini_yaml` read | Now |
|---|---|---|
| multi-line `[...]` flow list | a string plus a stray key (#369) | the list |
| `surfaces:` with `- ` items at column 0 | `surfaces: None` (all dropped) | every surface |
| `context: \|` block, then `rules:` | `context: '\|'`, everything after it dropped | both read; the conventions drift check now runs |
| `cmd: make test#1` | `make test` | `make test#1` |
| `on` / `off` / `yes` / `no` | strings | booleans |
| `012`, `0x1F` | `12`, `'0x1F'` | `10`, `31` |
| `created: 2026-12-16`, an unquoted timestamp | strings | `date` / `datetime` |
| a tab in indentation | read leniently | a one-line parse error |
| plain multi-line values, `\t`/`''` escapes, anchors, `---` | wrong or dropped | as YAML |

**Consequences** an adopter can hit:

- a surface, rule or gate that was silently ignored now applies, so a review or a gate that never ran now runs and can fail;
- `gates validate` can newly fail on `openspec/config.yaml` drift, or on a tab;
- a key the shim validates as a string now holds a boolean or an int, and fails validation naming the key. `loop.plan-preflight: on` was already refused under both parsers.

**Release notes.** The archived change's CHANGELOG entry goes under `### Breaking`. The migration step is "run `gates validate`; it names every line to fix". The table above goes in SETUP.md under a new "How the shim reads YAML" subsection, and the CHANGELOG links to it.

**Dates in approval metadata.** `_approval_meta` currently returns `str(value)`. For an unquoted `x-gatedloop-approved-at:` timestamp, which a hand edit can produce (the shim writes it quoted through `_yaml_quoted`), that would turn `2026-10-20T07:19:25+00:00` into `2026-10-20 07:19:25+00:00`. `_approval_meta` therefore renders a `datetime.date`/`datetime.datetime` value with `.isoformat()`, and the T separator is kept. A `Z` suffix reads back as `+00:00`. That is the same instant, recorded under Risks. Nothing else in the shim reads `created` or another date-valued key.

### D6. Conventions

- **`zero-dep-shim`.** The heading and id stay, since review findings cite the id. The `Rule:` line becomes: `Keep \`bin/gates\` to the Python standard library plus its pinned, bundled parser (\`vendor/pyyaml\`): never add a runtime install or an unbundled third-party dependency.` The body says why the parser is bundled and that it loads only through `_bundled_yaml()`.
- **New `### vendored-verbatim`** (`Applies to: code`). Rule: `Keep every file under \`vendor/\` byte-identical to its pinned upstream release; change it only by the update procedure in its README, which updates its SHA256SUMS and the version pin together.` The body says that `ci` checks the checksums and the pin, and that review checks that a diff under `vendor/` follows the procedure (new version, new sums, new pinned hashes in the test, README updated).
- **`openspec/config.yaml`.** Both rules are `Applies to: code`, so `gates conventions sync` leaves `rules:` unchanged. The task still runs it and `gates validate` to prove there is no drift. This is also the first time this repo's own drift check reads `rules:` on a PyYAML-less machine.
- **Other rules on vendored code.** `stack-agnostic-prompts`, `fail-loud-gates`, `plugin-relative-paths` and the others do not apply to `vendor/`. Rules are selected by surface, and no rule-bearing surface matches `vendor/**` except the new one (D8). Upstream code is judged at the pin, not line by line.

### D7. Tests

All tests are stdlib `unittest`.

**New: `tests/test_bundled_yaml.py`.**

- **The mis-parse corpus.** For each construct in proposal.md, `_parse_yaml_text` returns PyYAML 6.0.5's documented value, stated literally in the test. The values checked during planning:
  - multi-line flow → `['a/**','b/**','c/**']`;
  - zero-indented `surfaces` → list of mappings;
  - `|` → `'line1\nline2\n'`;
  - `>` over `a`/`b` → `'a b\n'`;
  - plain `one\n  two` → `'one two'`;
  - `b#c` → `'b#c'`;
  - `"x\ty"` → `'x<TAB>y'`;
  - `'it''s'` → `"it's"`;
  - `&A`/`*A` → equal values;
  - `---` then `a: 1` → `{'a': 1}`.

  It also reads this repo's `openspec/config.yaml` and asserts `rules` is a mapping holding `tasks`.
- **End to end for #369.** `gates surfaces --changed a/x` on that manifest lists the surface.
- **Isolation, in a subprocess** (`sys.executable -I`):
  - with `PYTHONPATH` naming a scratch dir holding a fake `yaml/__init__.py` (`__version__ = "0.0-fake"`, `safe_load` raises), running `bin/gates validate` on a valid repo exits 0;
  - an in-process load of the shim after `import yaml` of that fake package parses correctly, and `sys.modules["yaml"]` is still the fake;
  - a fresh load that parses leaves `"yaml" not in sys.modules` and `sys.path` unchanged;
  - `_bundled_yaml().__name__ == "_gatedloop_yaml"`.
- **The pin:**
  - `_bundled_yaml().__version__ == BUNDLED_YAML_VERSION == "6.0.5"`;
  - `__with_libyaml__ is False`;
  - `vendor/pyyaml/LICENSE` exists and starts with `Copyright (c) 2017-2021 Ingy döt Net`;
  - each file's SHA-256 equals the D1 digest (pinned in the test, independent of `SHA256SUMS`);
  - `SHA256SUMS` lists exactly those 17 paths with those digests;
  - the set of files under `vendor/pyyaml/yaml/`, ignoring `__pycache__`, is exactly the 16 listed;
  - `vendor/pyyaml/README.md` names `6.0.5` and the sdist sha256.
- **Missing parser.** A scratch plugin copy with `bin/gates` and no `vendor/` exits 1 on `gates validate` with one line containing `bundled YAML parser is missing` and no traceback. `gates doctor` there exits 0 with a `[WARN] yaml:` row.
- **Only the safe loader.** A structural check that `bin/gates` contains no `.load(`, `full_load`, `unsafe_load` or `FullLoader` call on the bundled module.

**Rewritten tests**, named in each task's `rewrites:` clause:

- **Direct `_mini_yaml` callers** switch to `gates._parse_yaml_text`: `test_concurrency_manifest`, `test_economics_manifest`, `test_gate_preconditions`, `test_lock_priority`, `test_lock_wait`, `test_manifest`, `test_merge_lock`, `test_merge_not_run`, `test_merge_prove_head`, `test_merge_wait_seconds`, `test_plan_preflight_key`, `test_plan_preflight_tier`, `test_propose_branches_declared`, `test_test_author_manifest`, `test_token_budget_cause`. Their "fallback agrees with PyYAML" tests become single-parser assertions. Each module's existing expected values are kept unless planning showed they differ (none do).
- **Scoped-reader tests.** `test_schema_dispatch`: the scoped-reader classes are deleted, and the routing tests run through `dispatch_data_from_text` with no `yaml` hiding. `test_schema_dispatch_e2e`: the "without PyYAML" framing goes, while each shipped schema still routes correctly end to end, and the unrecognised-shape case becomes "invalid YAML fails loud with one line".
- **`test_doctor`.** The `pyyaml` row tests become `yaml` row tests per D4.
- **`test_manifest_parse_error`.** The `_mini_yaml`-path and skip-unless-PyYAML split collapses to one path, run always.
- **`test_plan_returns_key`.** Its `on` comment and assertion hold under one parser.
- **`test_epic_links`, `_epic_fixture`.** `sys.modules['yaml'] = None` becomes harmless. The "with and without PyYAML" test keeps both runs: it now proves a hidden system `yaml` changes nothing.
- **Fixtures that copy the shim into a scratch plugin also copy `vendor/pyyaml/`.** This goes through one new helper, `tests/_plugin_copy.py: copy_shim(plugin_root)`, which copies `bin/gates` and `vendor/` with `shutil.copytree`. The modules are `test_adoption`, `test_adoption_approval_keys`, `test_adoption_ci_at`, `test_adoption_followup_items`, `test_adoption_plan_preflight`, `test_adoption_retry_budget`, `test_adoption_task_oracle`, `test_adoption_test_rewrites`, `test_adoption_token_budget`, `test_author_reads_hook`, `test_doctor_gates_on_path`, `test_loop_rules`, `test_plan_preflight_lenses`, `test_plan_preflight_verdict`, `test_plan_returns_key`, `test_session_brief_adoption`, `test_session_brief_env_file`. Planning saw the uncopied parser fail 12 of these, and the rest copy the shim the same way.

**Rejected alternative:** a differential test against a live PyYAML. There is no second parser to compare, so the literal expected values *are* the contract, and they run on every machine.

### D8. Gating

- **`.gates.yaml`** gains a surface:

  ```yaml
  - name: vendor
    match: "vendor/**"
    rules:
      - vendored-verbatim
      - zero-dep-shim
    blast-radius: high
    gates:
      ci: <the shim surface's scoped ci string, verbatim>
  ```

  `blast-radius: high` is there because a parser bump reaches every command, so a plan that names `vendor/` gets the full preflight tier. The `ci` string is copied from the `shim` surface as it reads on the target when the task runs: today that is `python3.15 …`, and after #377 it is `python3.13 …`.
- **`scripts/test-parallel`**'s `EVERYTHING` gains `"vendor/*"`. `fnmatch`'s `*` crosses `/`, so `vendor/*` matches `vendor/pyyaml/yaml/parser.py`. A vendor change therefore runs every module. Without that, `--affected` would match the vendored file names (`parser`, `error`, `nodes`) as substrings of unrelated modules, which is wrong in both directions.
- **`scripts/release check`** reads only version fields, so it is unchanged.
- **`claude plugin validate .`** accepts extra top-level directories (`adoption/`, `rules/`, `packs/` already exist). The task runs it.
- **The contract snapshot.** No subcommand, flag, exit code, manifest key or JSON key changes, so `tests/contract.json` and `docs/stability.md` stay as they are. The task confirms this by running `python3.15 tests/test_contract.py` with no `--write`.

### D9. Ordering against the open plan PRs

- **#377 (`python-floor-313`).** It lowers the floor to 3.13 and adds a 3.13 ci leg. The bundled 6.0.5 imports and parses on 3.13, 3.14 and 3.15 (checked), so either order works.
  - **If #377 lands first,** this change's tests also run on 3.13 in ci, which is the stronger check.
  - **If this lands first,** #377's ci matrix exercises the bundled copy on 3.13 when it lands.
  - **Textual overlap** is in the same lines of README.md (the requirements bullet), SETUP.md (prerequisite 3), CLAUDE.md (the `python3.15` commands and the `_mini_yaml` paragraphs) and `.gates.yaml` (`python3.15` → `python3.13` in each scoped `ci`, which the new `vendor` surface copies). Whichever lands second rebases. The docs tasks here say to keep whatever Python version the target states.
  - New code here uses nothing newer than 3.13: no 3.14 `annotationlib`, no 3.15-only stdlib.
- **#376 (`mini-yaml-fail-loud`).** This change supersedes it. Merging both would rewrite and then delete `_mini_yaml`. Close #376 when this plan is approved. Its research is cited in Context.
- **#375 (`sync-attempt-charging`).** It touches `_pure_sync_head`, `_qualifying_merge_head`, `_ready_gates` and `_sync_own_paths`, not the YAML code. Either order works.
- **#372, #373, #374.** These are merged. Their attest PRs (#378–#380) touch only `.openspec.yaml` approval lines in archived changes, and there is no overlap.

### D10. Docs

- **README.md.** The requirements bullet drops "PyYAML is optional…" and says the plugin bundles its YAML parser.
- **SETUP.md:**
  - prerequisite 3 is updated the same way;
  - the `loop.plan-preflight` paragraph's "PyYAML reads `on` as true while the zero-dependency…" becomes "YAML reads `on` as true";
  - "The shim reads the key without PyYAML" is deleted;
  - the new subsection "How the shim reads YAML" holds the D5 table.
- **AUTOMATION.md.** The conflict-marker sentence loses its "without PyYAML" clause.
- **CLAUDE.md:**
  - the `tests/` paragraph's `_mini_yaml` origin story becomes "It began with the manifest parser…";
  - the `zero-dep-shim` bullet is restated per D6;
  - the repo-layout paragraph mentions `vendor/pyyaml/`.
- **`docs/status.md`.** It gains a table row after the Python launcher row: "The bundled YAML parser (`vendor/pyyaml`, PyYAML 6.0.5) | yes | new in the next release; the `unittest` suite pins its files, its version and its isolation from a system `yaml`".
- **CHANGELOG.md** is written at release, by `scripts/release cut`, from D5.

## Risks / Trade-offs

- **[A gate that was silently skipped now runs and fails]** → This is the purpose of the change. The CHANGELOG puts it under `### Breaking` with "run `gates validate`", and SETUP.md's table names each construct.
- **[A hand-written unquoted timestamp's `Z` reads back as `+00:00`]** → It is the same instant. The shim writes these keys quoted. `_approval_meta` keeps the ISO `T`.
- **[The bundled copy is about 5,800 lines a reviewer will not read]** → The pinned per-file hashes tie it to PyPI's release, and `vendored-verbatim` limits changes to version bumps.
- **[A PyYAML security fix needs a plugin release]** → Only `safe_load` is used, on files in the adopter's own repo. The README's update procedure is a few commands, and the version check makes a partial update fail loud.
- **[A read-only plugin cache cannot hold `__pycache__`]** → Python then skips writing bytecode and imports from source (about 10 ms). The pin test ignores `__pycache__`.
- **[6.0.5 is days old]** → 6.0.4 is the fallback, a reviewer decision in the PR body.

## Migration Plan

Nothing to migrate in data. Adopters upgrade the plugin and run `gates validate`. To roll back, reinstall the previous version: nothing persistent changes format.
