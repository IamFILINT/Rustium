# Build and CI Strategy

## CI tiers

### Tier 1 — pull request, GitHub-hosted
- formatting and linting for Ruthenium's own tooling;
- Python unit tests and fixture-based inventory tests;
- schema validation for generated JSON;
- documentation and workflow validation;
- no full Chromium checkout.

### Tier 2 — scheduled / manually dispatched, self-hosted
- verify depot_tools and checkout prerequisites;
- synchronize the pinned Chromium checkout;
- run full filesystem inventory;
- export GN target graphs for configured platforms;
- resolve recursive dependency metadata;
- upload reports as workflow artifacts.

### Tier 3 — future Rust implementation CI
- cargo fmt / clippy / test;
- compile by dependency-ordered workspace or subsystem;
- integration and browser tests;
- fuzzing and sanitizer-equivalent checks where available;
- security regression suite;
- performance benchmarks;
- cross-platform build and test matrix.

## Runner requirements

A complete Chromium checkout and build can require substantial disk, RAM, CPU, network, and build time. Do not assume a standard GitHub-hosted runner can complete it. The full audit workflow must target a self-hosted runner labelled for the required OS and capacity.

## Reliability rules

- Pin tool versions and upstream revisions.
- Cache only immutable or revision-keyed inputs.
- Keep audit artifacts with commit and timestamp metadata.
- Fail clearly on partial checkout, missing DEPS dependencies, or truncated output.
- Never report an incomplete scan as a complete audit.
- Separate infrastructure failures from source-level failures.
- Avoid running multiple full checkouts concurrently on a constrained runner.

## Initial workflow

The initial GitHub Actions workflow tests the inventory script against a small synthetic fixture. Full Chromium synchronization is intentionally manual and self-hosted until runner capacity is confirmed.
