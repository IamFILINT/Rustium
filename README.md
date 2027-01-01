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

**M0 — source and dependency inventory.** Project charter, architecture direction, roadmap, CI scaffolding, and a first-pass filesystem inventory tool are committed.

A complete Chromium checkout has not yet been scanned. The current scanner does not evaluate GN or resolve the full recursive DEPS closure. No source migration is claimed.

## Documentation

- [Project charter](docs/PROJECT_CHARTER.md)
- [Architecture direction](docs/ARCHITECTURE.md)
- [M0 source audit](docs/M0_SOURCE_AUDIT.md)
- [GN target graph export](docs/GN_GRAPH_EXPORT.md)
- [Recursive DEPS audit](docs/DEPS_AUDIT.md)
- [Build and CI strategy](docs/BUILD_AND_CI.md)
- [Roadmap](docs/ROADMAP.md)

## Inventory tool

Run against the root of a completed Chromium checkout:

```bash
python3 tools/inventory.py \
  --root /path/to/chromium/src \
  --out /path/to/ruthenium-audit
```

Run its fixture-based self-test:

```bash
python3 tools/inventory.py --self-test
```

The tool emits JSON inventories and a Markdown summary. It is a first-pass filesystem and metadata inventory, not a semantic dependency resolver or license certification.

Export an evaluated GN graph from an already-generated Chromium output directory:

```bash
python3 tools/gn_graph.py \
  --out-dir /path/to/chromium/src/out/Default \
  --output /path/to/ruthenium-audit/linux-x64
```

See [GN graph export instructions](docs/GN_GRAPH_EXPORT.md). Run once per platform/configuration.

Resolve the effective gclient dependency closure and record actual revisions:

```bash
python3 tools/deps_audit.py \
  --root /path/to/chromium-checkout \
  --output /path/to/ruthenium-audit/deps \
  --include-all-os
```

See [DEPS audit instructions](docs/DEPS_AUDIT.md).

## CI

- `.github/workflows/validate.yml` validates the inventory tooling on GitHub-hosted runners.
- `.github/workflows/full-audit.yml` is a manual full-checkout workflow requiring a user-managed self-hosted Linux x64 runner labelled `large-disk`.

The full checkout is intentionally not run on a standard hosted runner: Chromium's checkout/build footprint may exceed its disk, time, or network limits.

## Upstream references

- Chromium source: https://chromium.googlesource.com/chromium/src/
- Chromium GitHub mirror: https://github.com/chromium/chromium
- Official checkout guide: https://www.chromium.org/developers/how-tos/get-the-code/

## Naming

Ruthenium is named after ruthenium (Ru), chemical element 44.
