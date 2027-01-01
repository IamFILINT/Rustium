# Rustium

**A fully Rust-native reimplementation of the Chromium browser architecture.**

Rustium is an independent browser-engineering project investigating a complete Rust-native reconstruction of Chromium's browser architecture and web-platform capabilities.

It is not a Rust wrapper around Chromium, a C++ port with Rust bindings, or a compatibility layer around the existing native implementation.

## Non-negotiable constraints

- Native implementation code is Rust.
- No C++ fallback, C++ FFI bridge, or permanent C++ compatibility layer.
- Preserve multi-process architecture, renderer isolation, sandboxing, and site isolation.
- HTML, CSS, JavaScript, and WebAssembly remain web-content languages and standards.
- Audit the complete transitive dependency closure; native dependencies must be Rust-native, replaced, reimplemented, or explicitly excluded.
- Treat compatibility and security as measurable requirements.

## Current status

**M0 — source and dependency inventory tooling.** The project now has first-pass filesystem inventory, evaluated GN graph export, gclient-based dependency revision export, GN generator-action extraction, cross-configuration platform comparison, test-infrastructure candidate inventory, license/provenance signal inventory, a human-reviewed native dependency disposition register validator, a unified GN/gclient dependency graph exporter, a dependency evidence coverage auditor, and a non-Git checkout input inventory for hooks, CIPD, submodules, and third-party metadata, plus a candidate-only evidence correlator for revisions, licenses, manifests, hooks, CIPD, and GN path overlaps.

A complete Chromium checkout has not yet been scanned, and real per-platform GN/DEPS exports have not yet been produced. The tools are fixture-tested; they are not evidence that Chromium has been fully audited. No source migration is claimed.

## Documentation

- [Project charter](docs/PROJECT_CHARTER.md)
- [Architecture direction](docs/ARCHITECTURE.md)
- [M0 source audit](docs/M0_SOURCE_AUDIT.md)
- [GN target graph export](docs/GN_GRAPH_EXPORT.md)
- [Recursive DEPS audit](docs/DEPS_AUDIT.md)
- [Platform matrix analyzer](docs/PLATFORM_MATRIX.md)
- [Test infrastructure inventory](docs/TEST_INFRASTRUCTURE.md)
- [License and provenance inventory](docs/LICENSE_PROVENANCE.md)
- [Native dependency disposition](docs/NATIVE_DEPENDENCY_DISPOSITION.md)
- [Unified dependency graph](docs/UNIFIED_DEPENDENCY_GRAPH.md)
- [Non-Git checkout input inventory](docs/CHECKOUT_INPUTS.md)
- [M0 evidence correlation](docs/EVIDENCE_CORRELATION.md)
- [Build and CI strategy](docs/BUILD_AND_CI.md)
- [Roadmap](docs/ROADMAP.md)
- [Current status](docs/STATUS.md)

## Inventory and export tools

```bash
python3 tools/inventory.py --root /path/to/chromium/src --out /audit/filesystem
python3 tools/gn_graph.py --out-dir /path/to/chromium/src/out/Default --output /audit/linux-x64
python3 tools/deps_audit.py --root /path/to/chromium-checkout --output /audit/linux-x64 --include-all-os
```

Compare two or more configuration exports:

```bash
python3 tools/platform_matrix.py \
  --config linux-x64=/audit/linux-x64 \
  --config mac-arm64=/audit/mac-arm64 \
  --output /audit/platform-matrix
```

Inventory test infrastructure:

```bash
python3 tools/test_infrastructure.py \
  --root /path/to/chromium/src \
  --gn-export linux-x64=/audit/linux-x64 \
  --output /audit/test-infrastructure
```

Inventory license and provenance signals:

```bash
python3 tools/license_provenance.py \
  --root /path/to/chromium/src \
  --output /audit/license-provenance
```

Validate a human-authored native dependency disposition register:

```bash
python3 tools/dependency_disposition.py \\
  --input /audit/native-dependency-dispositions.json \\
  --output /audit/dependency-disposition

python3 tools/dependency_graph.py \\
  --config linux-x64=/audit/linux-x64 \\
  --config mac-arm64=/audit/mac-arm64 \\
  --output /audit/unified-dependency-graph

python3 tools/checkout_inputs.py \\
  --root /path/to/chromium/src \\
  --output /audit/checkout-inputs

python3 tools/evidence_correlator.py \\
  --checkout-inputs /audit/checkout-inputs/checkout_inputs.json \\
  --license-provenance /audit/license-provenance/license_provenance.json \\
  --export linux-x64=/audit/linux-x64 \\
  --output /audit/evidence-correlation
```

Each tool has a fixture-based self-test using `--self-test`. The dependency-disposition validator checks a human-authored decision register; it does not automatically decide whether a dependency should be retained, replaced, rewritten, or excluded. These tools produce evidence and candidate lists, not claims of complete coverage, successful builds, or legal approval.

## CI

- `.github/workflows/validate.yml` compiles the audit tools and runs deterministic fixture self-tests on GitHub-hosted runners.
- `.github/workflows/full-audit.yml` is a manual full-checkout workflow requiring a user-managed self-hosted Linux x64 runner labelled `large-disk`.

The full checkout is intentionally not run on a standard hosted runner: Chromium's checkout/build footprint may exceed its disk, time, or network limits.

## Upstream references

- Chromium source: https://chromium.googlesource.com/chromium/src/
- Chromium GitHub mirror: https://github.com/chromium/chromium
- Official checkout guide: https://www.chromium.org/developers/how-tos/get-the-code/

## Naming

Rustium is named after ruthenium (Ru), chemical element 44.
