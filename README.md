# Ruthenium

**A fully Rust-native reimplementation of the Chromium browser architecture.**

Ruthenium is an independent browser-engineering project investigating a complete Rust-native reconstruction of Chromium's browser architecture and web-platform capabilities.

It is not a Rust wrapper around Chromium, a C++ port with Rust bindings, or a compatibility layer around the existing native implementation.

## Non-negotiable constraints

- Native implementation code is Rust.
- No C++ fallback, C++ FFI bridge, or permanent C++ compatibility layer.
- Preserve multi-process architecture, renderer isolation, sandboxing, and site isolation.
- HTML, CSS, JavaScript, and WebAssembly remain web-content languages and standards.
- Audit the complete transitive dependency closure; native dependencies must be Rust-native, replaced, reimplemented, or explicitly excluded.
- Treat compatibility and security as measurable requirements.

## Current status

**M0 — source and dependency inventory tooling.** The project now has first-pass filesystem inventory, evaluated GN graph export, gclient-based dependency revision export, GN generator-action extraction, cross-configuration platform comparison, and test-infrastructure candidate inventory.

A complete Chromium checkout has not yet been scanned, and real per-platform GN/DEPS exports have not yet been produced. The tools are fixture-tested; they are not evidence that Chromium has been fully audited. No source migration is claimed.

## Documentation

- [Project charter](docs/PROJECT_CHARTER.md)
- [Architecture direction](docs/ARCHITECTURE.md)
- [M0 source audit](docs/M0_SOURCE_AUDIT.md)
- [GN target graph export](docs/GN_GRAPH_EXPORT.md)
- [Recursive DEPS audit](docs/DEPS_AUDIT.md)
- [Platform matrix analyzer](docs/PLATFORM_MATRIX.md)
- [Test infrastructure inventory](docs/TEST_INFRASTRUCTURE.md)
- [Build and CI strategy](docs/BUILD_AND_CI.md)
- [Roadmap](docs/ROADMAP.md)
- [Current status](docs/STATUS.md)

## Inventory and export tools

Run the filesystem inventory against a completed Chromium checkout:

```bash
python3 tools/inventory.py --root /path/to/chromium/src --out /path/to/ruthenium-audit
```

Export an evaluated GN graph from an already-generated output directory:

```bash
python3 tools/gn_graph.py --out-dir /path/to/chromium/src/out/Default --output /audit/linux-x64
```

Export the effective gclient dependency revisions:

```bash
python3 tools/deps_audit.py --root /path/to/chromium-checkout --output /audit/linux-x64 --include-all-os
```

Compare two or more configuration exports:

```bash
python3 tools/platform_matrix.py \
  --config linux-x64=/audit/linux-x64 \
  --config mac-arm64=/audit/mac-arm64 \
  --output /audit/platform-matrix
```

Inventory test paths, harness candidates, test-data paths, and GN test targets:

```bash
python3 tools/test_infrastructure.py \
  --root /path/to/chromium/src \
  --gn-export linux-x64=/audit/linux-x64 \
  --output /audit/test-infrastructure
```

Each tool has a fixture-based self-test using `--self-test`. See its documentation for input formats, limitations, and interpretation rules. Run GN and DEPS exports for each configuration before comparing them; do not label a matrix complete unless the intended configuration coverage has actually been exported.

## CI

- `.github/workflows/validate.yml` compiles the audit tools and runs deterministic fixture self-tests on GitHub-hosted runners.
- `.github/workflows/full-audit.yml` is a manual full-checkout workflow requiring a user-managed self-hosted Linux x64 runner labelled `large-disk`.

The full checkout is intentionally not run on a standard hosted runner: Chromium's checkout/build footprint may exceed its disk, time, or network limits.

## Upstream references

- Chromium source: https://chromium.googlesource.com/chromium/src/
- Chromium GitHub mirror: https://github.com/chromium/chromium
- Official checkout guide: https://www.chromium.org/developers/how-tos/get-the-code/

## Naming

Ruthenium is named after ruthenium (Ru), chemical element 44.
