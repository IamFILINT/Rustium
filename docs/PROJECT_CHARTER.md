# Ruthenium — Project Charter

## Mission

Build an independent, fully Rust-native browser implementation that reconstructs the architecture, security properties, and web-platform behavior associated with Chromium.

Ruthenium is not:
- a wrapper around Chromium;
- a transpilation-only exercise;
- a Chromium fork that retains C++ behind Rust interfaces;
- a thin frontend over an existing browser engine.

## Engineering invariants

1. All first-party native implementation code is Rust.
2. No C++ fallback, C++ FFI bridge, or permanent C++ compatibility layer.
3. Web content remains standards-based: HTML, CSS, JavaScript, and WebAssembly are not to be rewritten.
4. Preserve a multi-process architecture with explicit trust boundaries.
5. Preserve renderer isolation, site isolation, sandboxing, permission boundaries, and secure IPC.
6. Audit transitive native dependencies, build tools, generators, and vendored code.
7. Any exception must be recorded as a blocker, never silently accepted as an architectural dependency.

## Source relationship and provenance

Chromium is the architectural and behavioral reference. Ruthenium must respect upstream licenses, notices, patents, trademarks, and redistribution obligations. This project must not imply endorsement by Google or the Chromium project. Before copying or translating source, record the exact upstream revision, file provenance, license, and applicable notices.

## Definition of progress

Progress is measured through:
- source and dependency inventory coverage;
- standards and web-platform test coverage;
- security invariants and adversarial tests;
- reproducible builds;
- performance and resource measurements;
- documented gaps and compatibility results.

A successful compile alone is not evidence of browser correctness or security.

## Current phase

M0 — establish a reproducible baseline of the upstream source, build graph, dependency closure, generated code, platforms, tests, licenses, and existing Rust components.

No full checkout inventory or source migration is claimed yet.
