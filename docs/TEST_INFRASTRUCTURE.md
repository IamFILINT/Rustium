# Test Infrastructure Inventory

This tool builds a first-pass map of Chromium test infrastructure from source-tree paths and evaluated GN target exports. It does not run tests or claim that candidate targets are runnable.

## Inputs

Required: a Chromium source checkout root.

Optional: one or more GN export directories created by `tools/gn_graph.py`, each passed as `NAME=EXPORT_DIR`.

## Usage

```bash
python3 tools/test_infrastructure.py \
  --root /path/to/chromium/src \
  --gn-export linux-x64=/audit/linux-x64 \
  --gn-export mac-arm64=/audit/mac-arm64 \
  --output /audit/test-infrastructure
```

Run the fixture test:

```bash
python3 tools/test_infrastructure.py --self-test
```

## Outputs

- `test_infrastructure.json` — path candidates, harness configuration candidates, test-data candidates, and GN test-target records.
- `test_infrastructure.md` — human-readable summary.

## Classification

- Filesystem candidates are identified from test-related path and filename patterns.
- Harness candidates are identified by known configuration filenames such as `pytest.ini`, `Cargo.toml`, `package.json`, and `BUILD.gn`.
- Test-data candidates are identified from directory names such as `testdata`, `fixtures`, `golden`, and `baselines`.
- GN test targets include targets with `testonly = true` and labels matching common test/fuzzer/benchmark terms. Their selected sources and dependency fields are retained.

## Limitations

- Filename/path matching is heuristic and can produce false positives and false negatives.
- `testonly` is a GN classification, not proof that a target is executable or passes.
- Harness files are not parsed and test-data directories are not linked to their consumers.
- No test command is executed, and runtime dependencies, test sharding, platform skips, and test result history are not collected.
- Real Chromium inventory requires a complete checkout and GN exports for each intended configuration.

## Acceptance criteria

- Fixture test covers a path-based test, a harness file, test-data path, and GN `testonly` target.
- Tool is compiled and tested by the hosted validation workflow.
- Real checkout inventory remains pending until a complete Chromium source tree is available.
