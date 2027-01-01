# M0 — Chromium Source and Dependency Audit

## Objective

Produce a reproducible, revision-pinned, machine-readable inventory of the Chromium source tree before migration work begins.

## Baseline identity

The prior research snapshot recorded this Chromium mirror revision:

- Repository: https://github.com/chromium/chromium
- Recorded commit: `3a1d5c4a15590b3306bb3d9fd84f066c29d38e44`
- Recorded date: 2027-01-01

This is a historical research snapshot, not a guarantee that it remains the current upstream HEAD. The audit must record the actual checked-out commit and sync configuration at execution time. Prefer the official Chromium checkout flow and pin the resulting revision.

## Required checkout

Use Chromium's documented `depot_tools` / `gclient` checkout process. A plain shallow Git clone is not a complete Chromium checkout because DEPS-managed dependencies and generated/build inputs are significant.

Official guide: https://www.chromium.org/developers/how-tos/get-the-code/

The full checkout is very large and may exceed GitHub-hosted runner disk, time, or network limits. Use a suitably provisioned self-hosted Linux runner or dedicated machine for the complete audit. Hosted runners can validate the Ruthenium tooling and small fixtures.

## Required outputs

The inventory tool currently emits:
- `source_inventory.json`
- `dependency_manifest.json`
- `generated_code_candidates.json`
- `platform_markers.json`
- `test_inventory.json`
- `license_candidates.json`
- `audit_summary.md`

The repository now includes additional evidence-producing tools:
- `tools/gn_graph.py`: exports GN's evaluated target description from an already-generated output directory;
- `tools/deps_audit.py`: delegates effective dependency resolution and revision capture to `gclient revinfo`, while hashing the DEPS configuration files.
- `tools/checkout_inputs.py`: inventories hook/CIPD/submodule signals and third-party metadata candidates without executing hooks or evaluating DEPS.

These tools are not yet evidence of a completed Chromium audit; they must be run against the pinned, complete checkout for each required platform configuration.

Additional dedicated passes are required for:
- `gn_target_inventory.json`: evaluated GN target graph for each supported platform/configuration;
- `deps_closure.json`: recursively resolved DEPS closure, including conditions and revisions;
- `generated_code_provenance.json`: generator inputs, commands, outputs, and ownership;
- `license_review.md`: actual license and notice review, not filename-only classification;
- `platform_matrix.json`: target/platform/architecture availability;
- `migration_blockers.md`: unresolved native dependencies and architectural blockers.

## Audit dimensions

### Files and languages
Count and classify source files by extension and path. Record file size, generated/vendor hints, and likely subsystem. Extension-based classification is approximate.

### Build graph
Evaluate GN using actual build arguments. Record targets, target types, dependencies, configs, toolchains, conditions, and generated actions. A text scan of BUILD.gn is not a substitute for GN evaluation.

### Dependencies
Parse all DEPS files, resolve conditions, revisions, hooks, and recursive dependency metadata. Include vendored libraries, system libraries, SDK dependencies, build-time tools, and transitive dependencies.

### Generated code
Identify generated files and their generators. Determine whether generators are Python, Java, JavaScript, C++, Rust, templates, protocol compilers, or platform tools. Record whether generation can be made deterministic and Rust-native.

### Platform matrix
Inspect OS, CPU, ABI, toolchain, feature, and buildflag conditionals. Cover at least Linux, Windows, macOS, Android, and any other platform in the pinned upstream configuration.

### Tests and quality infrastructure
Inventory unit, integration, browser, web-platform, layout, rendering, fuzz, performance, and security tests. Record test data and harness dependencies.

### Licensing
Collect LICENSE, COPYING, NOTICE, PATENTS, and third-party metadata. Identify source provenance and obligations. Do not infer a definitive license from filenames alone.

## Acceptance criteria

M0 is complete only when:
1. the exact checkout revision and sync configuration are recorded;
2. the inventory covers the complete checkout, with excluded paths explained;
3. recursive DEPS closure is resolved or each unresolved item is documented;
4. GN target graphs are exported for the selected platform configurations;
5. generated-code provenance is mapped;
6. platform and test inventories are generated;
7. third-party license review has human-reviewed outcomes;
8. every native dependency is assigned a migration disposition;
9. the report is reproducible from documented commands.

## Current status

**Not complete.** Repository scaffolding and a first-pass filesystem inventory tool are being established. No full Chromium checkout has been scanned in this repository yet.
