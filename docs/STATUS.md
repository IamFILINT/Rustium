# Rustium Status

Last updated: 2027-01-01

Latest confirmed tooling validation before dependency-resolution integration: [Run #94](https://github.com/IamFILINT/Rustium/actions/runs/53131843625) completed successfully; Python compilation and all ten self-tests in that workflow passed.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Rustium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] First-pass filesystem inventory scanner added
- [x] GN evaluated target graph exporter and generator-action extraction added
- [x] gclient-based DEPS audit exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Test-infrastructure inventory tool added
- [x] License/provenance signal inventory tool added
- [x] Unified GN/gclient dependency graph exporter added
- [x] Dependency evidence coverage auditor added
- [x] Non-Git checkout input inventory added for hook/CIPD/submodule and third-party metadata signals
- [x] Documentation for inventory, GN, DEPS, platform matrix, tests, license/provenance, disposition, dependency graph, and evidence coverage added
- [x] Hosted-runner validation workflow extended to cover the evidence coverage tool
- [x] Manual self-hosted full-checkout audit workflow added

## M0 execution status

- [x] M0 evidence correlation candidate generator added and included in hosted CI; it correlates exported revisions, third-party/license/manifest path candidates, hook/CIPD signals, and literal GN path-overlap candidates without asserting unverified relationships.
- [x] Evidence correlator extended to normalize GN absolute-style source paths and explicitly report declared-versus-actual revision mismatches; updated fixture coverage is pending CI.


| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Historical research snapshot must be revalidated during full checkout |
| Filesystem inventory | Tool ready, real run pending | Requires completed gclient checkout |
| Recursive DEPS closure | Exporter implemented, real run pending | Requires completed checkout; platform-specific conditions still need review |
| GN target graph | Exporter implemented, real exports pending | Requires generated GN output directories for intended configurations |
| Generated-code provenance | Partial | GN action-like targets expose scripts, inputs, outputs, and deps; imported generator modules and full output ownership remain open |
| Platform matrix | Analyzer implemented, fixture CI passed | Real comparison pending; no platform coverage is claimed yet |
| Test infrastructure | Tool implemented, fixture CI passed | Candidate inventory only; no Chromium tests executed |
| License and provenance | Signal scanner implemented, fixture CI passed | SPDX text, license candidates, manifest hashes; no legal review or approval |
| Native dependency dispositions | Register validator implemented; real decisions pending | No Chromium dependency has been dispositioned yet |
| Unified dependency graph | Exporter implemented, fixture CI passed | Real GN/gclient exports pending; GN-to-checkout bindings require explicit evidence |
| Dependency evidence coverage | Tool implemented, fixture CI passed | Six evidence dimensions; real dependency register and graph required |\n| Transitive dependency resolution | Tool implemented, CI integration pending | Computes GN root closures through explicit checkout bindings; real exports and binding evidence required |

## Test infrastructure inventory

`tools/test_infrastructure.py` combines filesystem path/name candidates with optional GN graph exports. It records likely test files, harness configuration files, test-data paths, and GN targets marked `testonly = true` or matching test-related labels. It does not execute Chromium tests.

## License and provenance inventory

`tools/license_provenance.py` records candidate license/notice files, dependency manifest candidates, SHA-256 hashes, SPDX-License-Identifier text, basic copyright-notice signals, and URLs in candidate license files.

This is evidence collection only. SPDX text is not validated, license compatibility is not decided, hashes do not establish origin, and no legal conclusion is inferred. Vendored sources, generated files, CIPD packages, and transitive dependencies still require separate provenance tracing.

## Non-Git checkout inputs

`tools/checkout_inputs.py` records DEPS/.gclient/.gitmodules hashes, hook and CIPD text signals, CIPD manifest candidates, Git submodule declarations, and first-level third-party metadata signals. It does not execute hooks or evaluate DEPS. See [CHECKOUT_INPUTS.md](CHECKOUT_INPUTS.md).

## Dependency evidence coverage

`tools/dependency_coverage.py` checks each checkout dependency in a supplied unified graph against six evidence dimensions: source provenance, revision, license, transitive closure, consumer mapping, and disposition. It distinguishes evidence merely provided from evidence marked verified by a named reviewer and timestamp. It does not independently validate the referenced material or make legal/technical approval decisions. See [DEPENDENCY_EVIDENCE_COVERAGE.md](DEPENDENCY_EVIDENCE_COVERAGE.md).

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.

## Native dependency disposition

`tools/dependency_disposition.py` validates a human-authored register and emits JSON/Markdown reports. It enforces decision-specific evidence fields and requires a named reviewer plus timestamp for accepted decisions. It does not discover dependencies or make decisions. See [NATIVE_DEPENDENCY_DISPOSITION.md](NATIVE_DEPENDENCY_DISPOSITION.md).

## Unified dependency graph

`tools/dependency_graph.py` merges evaluated GN target relationships, gclient declared/actual checkout records, and generator input/output relationships. It keeps GN targets and checkout dependencies in separate namespaces. A GN-to-checkout consumption edge is added only from an explicit evidence-backed bindings file; missing bindings are treated as unknown, not proof of non-use. See [UNIFIED_DEPENDENCY_GRAPH.md](UNIFIED_DEPENDENCY_GRAPH.md).
\n## Transitive dependency resolution\n\n`tools/dependency_resolution.py` traverses GN dependency edges separately for each exported configuration, then follows only explicitly evidenced GN-to-checkout bindings. It reports root-target closures, dependency consumer mappings, and shortest witness paths. Unbound checkout dependencies remain unresolved rather than being treated as unused. See [DEPENDENCY_RESOLUTION.md](DEPENDENCY_RESOLUTION.md).\n