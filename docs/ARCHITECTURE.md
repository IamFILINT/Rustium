# Ruthenium — Architecture Direction

## Target architecture

The target is a Rust-native browser with independently testable subsystems and explicit process boundaries.

Candidate subsystem map:

- Browser process: lifecycle, profiles, UI coordination, navigation, permissions.
- Renderer process: document lifecycle, DOM, style, layout, paint, script integration.
- Network service: URL loading, HTTP, cache, cookies, certificate validation, transport security.
- GPU process: graphics command scheduling, resource management, compositing.
- Utility processes: media, image, PDF, and other isolated workloads where appropriate.
- IPC: typed, versioned, capability-aware asynchronous message transport.
- Sandbox: per-platform process restrictions and brokered capabilities.
- Storage: origin-scoped persistent storage, quota, cache, and transactional metadata.

This is a target decomposition, not a claim that the subsystems have been implemented.

## Layering rules

1. Web-platform semantics must not depend on browser UI.
2. Renderer code must not gain ambient access to privileged browser services.
3. IPC interfaces must be explicit, typed, validated, and versioned.
4. Untrusted parsing and decoding should run in constrained processes.
5. Cross-process handles and capabilities must have explicit ownership and lifetime rules.
6. Platform-specific code belongs behind narrow Rust interfaces; platform bindings must not introduce a C++ bridge.

## Reference projects to evaluate

These are candidates for technical evaluation, not approved drop-in replacements:

- Servo / Stylo / WebRender: https://github.com/servo/servo
- html5ever: https://github.com/servo/html5ever
- cssparser: https://github.com/servo/rust-cssparser
- Boa JavaScript engine: https://github.com/boa-dev/boa
- wgpu: https://github.com/gfx-rs/wgpu
- Tokio: https://github.com/tokio-rs/tokio
- rustls: https://github.com/rustls/rustls
- Hyper: https://github.com/hyperium/hyper
- url: https://github.com/servo/rust-url

Evaluation must include standards coverage, maturity, security posture, licensing, performance, platform support, API stability, and integration cost. Do not assume any candidate can replace Blink, V8, Mojo, or Chromium media/PDF/GPU infrastructure without substantial work.

## Build-system direction

The long-term build should be Rust/Cargo-oriented, with explicit generation steps and reproducible toolchains. During M0, GN must be evaluated as the upstream source of target truth. Do not discard GN metadata before extracting the target graph and conditional build structure.

## Migration direction

The agreed migration strategy is a global source-tree migration followed by dependency-ordered compile/test repair cycles. "Global" describes the source migration scope; it does not mean all crates must compile in one linker invocation.

The project must not promise automated, semantics-preserving C++ to Rust translation. C++ templates, macros, object lifetimes, aliasing, exceptions, virtual dispatch, concurrency, generated code, platform APIs, and ABI assumptions often require manual redesign.

## Dependency policy

Every native dependency must be classified:
- Rust-native and acceptable after review;
- replace with an existing Rust project;
- reimplement in Rust;
- remove because it is unnecessary;
- unresolved blocker.

A dependency is not cleared merely because the top-level package is Rust. The full transitive native closure matters.
