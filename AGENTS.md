# AGENTS.md — Rustium Agent Instructions

## 1. Read this first

Before making any change, read these files in this order:

1. `docs/ROADMAP.md` — authoritative milestone order and exit criteria.
2. `docs/STATUS.md` — current verified project state and outstanding work.
3. `docs/PROJECT_CHARTER.md` — mission and non-negotiable engineering constraints.
4. The relevant architecture, audit, build, and tool documentation for the task.

Do not assume that an earlier conversation, issue description, TODO, or agent-generated plan overrides the roadmap. If repository evidence conflicts with this file, inspect the source and update the relevant documentation rather than silently choosing one account.

## 2. Project identity and mission

Rustium is an independent, fully Rust-native reimplementation of Chromium's browser architecture and web-platform capabilities.

It is not:
- a Rust wrapper around Chromium;
- a C++ Chromium fork with Rust bindings;
- a C++ implementation hidden behind FFI;
- a mechanical source-to-source translation project.

The target native implementation language is Rust. HTML, CSS, JavaScript, and WebAssembly remain web-content languages and standards.

## 3. Non-negotiable constraints

- First-party native browser implementation code must be Rust.
- Do not introduce C++ fallback code, C++ FFI bridges, or permanent C++ compatibility layers.
- Preserve the security goals of a multi-process browser: renderer/process isolation, site isolation, sandboxing, explicit trust boundaries, and secure IPC.
- Audit native dependencies through their transitive closure. A Rust top-level crate does not make its native dependency tree acceptable automatically.
- Treat third-party source, generated code, build tools, SDKs, and vendored code as part of the audit.
- Respect upstream licenses, notices, patents, trademarks, and source provenance. Never copy or translate upstream code without recording its exact revision, file provenance, and applicable license evidence.
- Do not claim compatibility, security, completeness, or successful testing without evidence.

## 4. Current milestone: M0 only

The project is currently in **M0 — Chromium source, build, dependency, platform, test, generated-code, and license audit**.

Do not start M1 architecture implementation or browser feature development until the M0 exit criteria in `docs/ROADMAP.md` and `docs/M0_SOURCE_AUDIT.md` are met and the status is updated with evidence.

M0 requires real evidence from a complete, revision-pinned Chromium checkout. Fixture tests of Rustium's audit tools are not a completed Chromium audit.

The previous research snapshot SHA is recorded in `docs/M0_SOURCE_AUDIT.md`. Treat it as a historical baseline, not as an automatically verified current upstream revision. Record and verify the actual checkout SHA used for every audit.

### M0 work priorities

Work in this order, following existing tooling and docs:

1. Establish and verify the exact Chromium checkout revision and gclient sync configuration.
2. Inventory the complete source tree and non-Git checkout inputs.
3. Export effective gclient/DEPS dependency revisions and document unresolved conditions or inputs.
4. Generate and export evaluated GN graphs for the required platform configurations.
5. Map generated-code generators, inputs, outputs, and ownership.
6. Inventory platform conditionals, tests, harnesses, test data, fuzzers, and benchmarks.
7. Review third-party license and provenance evidence.
8. Build the unified dependency graph and add only evidence-backed GN-to-checkout bindings.
9. Record human-reviewed dependency dispositions and unresolved migration blockers.
10. Re-run coverage checks and document gaps. Do not mark M0 complete while required evidence remains missing.

A Linux x64 run is a first baseline, not a complete cross-platform audit.

## 5. Existing tools: reuse before adding anything

The repository already contains audit utilities under `tools/`. Read each tool's documentation before using or modifying it.

- `inventory.py`: first-pass filesystem inventory.
- `gn_graph.py`: exports an evaluated GN target graph from an already-generated GN output directory.
- `deps_audit.py`: captures gclient declared/actual dependency revisions and DEPS file hashes.
- `platform_matrix.py`: compares independently generated configuration exports.
- `test_infrastructure.py`: inventories test and harness candidates.
- `license_provenance.py`: inventories license/provenance signals; it does not make legal decisions.
- `checkout_inputs.py`: inventories non-Git inputs such as hook/CIPD/submodule signals and third-party metadata candidates.
- `dependency_disposition.py`: validates a human-authored dependency disposition register; it does not discover or decide dispositions.
- `dependency_graph.py`: combines GN, gclient, generator, and explicit evidence-backed binding data.
- `dependency_coverage.py`: checks dependency evidence dimensions.
- `evidence_correlator.py`: correlates evidence candidates; correlations are not definitive dependency bindings.
- `dependency_resolution.py`: computes GN-root reachability through GN edges and explicit `consumes-checkout-dependency` bindings. It is not semantic transitive dependency closure between checkout dependencies.

Do not create another generic inventory, audit, graph, reporting, or wrapper script if an existing tool can be fixed or extended.

The user explicitly wants to avoid script proliferation. Add a new tool only when a concrete M0 requirement cannot reasonably be met by the existing tools. First explain the gap in the relevant documentation, then implement the smallest focused change.

## 6. Chromium checkout and execution

Use the official Chromium checkout process with `depot_tools` and `gclient`. A plain Git clone is not a complete checkout.

Keep the Chromium checkout outside the Rustium repository, for example in a dedicated workspace directory. Do not commit the Chromium source tree, build outputs, or large audit artifacts into this repository.

For repeatability:
- pin an exact 40-character Chromium commit SHA;
- preserve the requested SHA across `gclient sync`;
- verify the actual checked-out SHA after sync;
- record the SHA, platform/configuration, tool versions, and audit timestamp;
- do not reuse a stale checkout without verifying its identity and sync state.

The GitHub Actions full-audit workflow currently targets a self-hosted Linux x64 runner labelled `large-disk`.

The user's current local machine has only been described as having **several GB of free disk space**; this is an approximate statement, not a measured capacity. Treat local storage as a hard preflight blocker: do not start a full Chromium checkout or assume chunking makes it fit. Before checkout, obtain an actual `df -h` measurement and compare available space with the current checkout requirements; if insufficient, stop and discuss storage options. The known laptop also has 4 GB RAM, so avoid assuming GN generation will be reliable without checking memory and swap. If the user runs the audit locally, use the documented tools against their local complete checkout and save outputs outside the source and Rustium repositories. Do not change the workflow to a hosted runner or claim it ran unless an actual workflow run proves that.

## 7. Incremental and resumable M0 execution

The M0 audit may be too large for a single monolithic scan on the available laptop or runner. Use deterministic, resumable chunks where they reduce peak resource use. Chunking is an execution strategy for existing audit tools, not a reason to create another generic audit framework or wrapper scripts.

### Required approach

1. **Pin the checkout first.** Complete the official Chromium checkout and gclient sync, then record and verify the exact Chromium src commit SHA and effective checkout/configuration state. Every chunk and global export must refer to that same baseline.
2. **Define a deterministic chunk manifest.** Partition the source tree into non-overlapping, explicitly listed directory scopes. Cover the full source tree, including root-level files and relevant directories such as third_party. Record each chunk ID, exact relative paths, scan type, status, output location, and errors. Make coverage and omissions auditable.
3. **Reuse existing tools.** Read each tool's documentation and inspect its actual CLI. Run filesystem, test-infrastructure, license/provenance, and checkout-input scans per chunk only where the tool genuinely supports that scope. Use separate output directories or unique output names to prevent overwrites. Do not assume every tool is chunkable.
4. **Keep global operations global.** Run gclient revinfo / DEPS resolution against the complete checkout, and generate each required GN output directory and export its graph once per configuration. Directory chunks are not independent DEPS or GN graphs; dependencies and target edges cross directory boundaries.
5. **Preserve cross-chunk relationships.** Retain original repository-relative paths, exact dependency identities, configuration labels, and generator input/output paths. Deduplicate only by stable identity and retain all source locations. Never infer dependency bindings from co-location or similar names.
6. **Make execution resumable.** Persist each chunk result and status as soon as it completes. Reuse a result only when its Chromium SHA, chunk definition, relevant tool version/code identity, configuration, and required inputs match the current run. Re-run failed, incomplete, stale, or mismatched chunks; never mark partial output complete.
7. **Merge and validate.** Use existing evidence-correlation, unified dependency-graph, dependency-resolution, and dependency-coverage tools where their input contracts apply. Verify every manifest path is accounted for, chunks neither overlap nor omit paths, required global exports exist for each configuration, and unresolved cross-chunk references remain explicitly unresolved. Record coverage metrics and failures.
8. **Report honestly.** Distinguish complete chunk coverage from complete M0. A complete filesystem scan does not mean dependency, GN, platform, license, or semantic review is complete. M0 remains open until every roadmap exit criterion is supported by real evidence.

### Resource and scope rules

- Chunking reduces per-scan working set and makes retries cheaper; it does not reduce the disk space required for the complete Chromium checkout.
- Keep the Chromium checkout, build output directories, and large evidence artifacts outside the Rustium repository. Do not commit them.
- Prefer a small number of meaningful top-level chunks. Split a large directory further only when measured resource limits justify it.
- Do not add a chunk runner, manifest framework, merger, or generic script unless an existing tool demonstrably cannot support a required step. First document the concrete gap and implement the smallest justified change.
- If a scan is global or cannot safely be partitioned, run it once and document that fact rather than forcing artificial chunks.
- If a scan fails, preserve completed outputs and the exact failure; resume only work whose evidence remains valid.
## 8. Engineering workflow

For every task:

1. Read the roadmap and status first.
2. Identify the current milestone and the exact acceptance criterion being addressed.
3. Inspect the relevant existing code, docs, workflow, and tests before editing.
4. Make the smallest coherent change; avoid unrelated cleanup and speculative refactors.
5. Preserve evidence, provenance, and reproducibility.
6. Add or update tests only for the behavior changed.
7. Run the relevant self-test(s), then the full validation suite when practical.
8. Inspect the actual command output and exit status.
9. Update documentation and `docs/STATUS.md` only with verified results.
10. Commit with a concise, descriptive message when asked and when repository access permits.

If a task is blocked by missing hardware, credentials, runner capacity, upstream data, or user action, state the exact blocker. Do not simulate success, fabricate audit output, or silently replace a required real audit with fixtures.

## 9. Validation commands

Run the focused tool self-test for a tool change, for example:

```bash
python3 tools/gn_graph.py --self-test
```

For the complete current tooling validation:

```bash
python3 -m py_compile tools/*.py
python3 tools/inventory.py --self-test
python3 tools/gn_graph.py --self-test
python3 tools/deps_audit.py --self-test
python3 tools/platform_matrix.py --self-test
python3 tools/test_infrastructure.py --self-test
python3 tools/license_provenance.py --self-test
python3 tools/dependency_disposition.py --self-test
python3 tools/dependency_graph.py --self-test
python3 tools/dependency_coverage.py --self-test
python3 tools/checkout_inputs.py --self-test
python3 tools/evidence_correlator.py --self-test
python3 tools/dependency_resolution.py --self-test
```

A passing tooling self-test proves only that the tool passed its fixtures. It does not prove that Chromium was fully checked out, built, tested, or audited.

## 10. Dependency and migration reasoning

Never assume C++ can be mechanically translated to Rust while preserving semantics. Templates, macros, object lifetime, aliasing, ownership, exceptions, virtual dispatch, concurrency, ABI assumptions, platform APIs, and generated code require explicit analysis and often redesign.

For every candidate Rust replacement, evaluate at least:
- functional and standards coverage;
- security posture and maintenance activity;
- licensing and provenance;
- transitive native dependencies;
- platform and architecture support;
- performance and resource use;
- API stability and integration cost.

Projects mentioned in `docs/ARCHITECTURE.md` are candidates for evaluation, not approved drop-in replacements.

## 11. Documentation and communication

- Keep documentation factual, concise, and consistent with repository evidence.
- Distinguish implemented tooling, fixture-tested behavior, real Chromium audit results, and future plans.
- Mark heuristic or candidate-only findings as such.
- Never convert an unknown or unbound dependency into an assumed absence or a confirmed unused dependency.
- Do not claim M0 completion from a single Linux configuration.
- Explain significant technical decisions and blockers clearly.
- Avoid adding plans or scripts that do not advance the current roadmap milestone.

## 12. Definition of done

A change is not done merely because files were edited or a commit was created.

A task is done only when:
- it addresses a current roadmap requirement;
- relevant tests or checks have actually passed, or the unrun checks are explicitly listed;
- documentation accurately reflects the resulting state;
- no unsupported completion claim has been made;
- the change is committed/pushed when that is part of the requested task and access permits.
