# Ruthenium Roadmap

| Milestone | Scope | Exit condition |
|---|---|---|
| M0 | Upstream source, build, dependency, platform, test, generated-code, and license inventory | Reproducible complete audit with blockers |
| M1 | Architecture and subsystem specification | Reviewed Rust-native target architecture |
| M2 | Core primitives and toolchain | Reproducible workspace, diagnostics, common foundations |
| M3 | Process model, IPC, and sandbox foundations | Security-reviewed process isolation prototype |
| M4 | Networking and storage foundations | Protocol and storage tests pass |
| M5 | HTML/CSS/document pipeline | Initial conformance-backed document implementation |
| M6 | JavaScript and WebAssembly integration | Defined compatibility baseline and test results |
| M7 | Rendering, compositing, and GPU | Functional rendering pipeline with benchmarks |
| M8 | Browser integration and platform support | End-to-end browser flows across target platforms |
| M9 | Compatibility, security, performance, and release hardening | Explicit release criteria satisfied |

## Migration loop

After the global migration scope is mapped and the architecture is approved, implementation proceeds in dependency-ordered cycles:

1. migrate a coherent subsystem;
2. compile affected workspace targets;
3. repair compile and type errors;
4. run unit and integration tests;
5. repair behavioral failures;
6. run security and performance checks;
7. repeat until the subsystem's acceptance criteria pass.

The global migration strategy does not justify a single unreviewable mechanical rewrite. Every change must retain provenance and be testable.
