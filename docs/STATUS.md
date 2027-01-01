# Ruthenium Status

Last updated: 2027-01-01

Latest fully successful tooling validation: [Run #31](https://github.com/IamFILINT/Ruthenium/actions/runs/53129683006). The test-infrastructure tool exposed a fixture assertion error in Runs #36–#39; the assertion was corrected after inspecting the CI log. The license/provenance tool and corrected fixture are now included in the next validation run.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Ruthenium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] First-pass filesystem inventory scanner added
- [x] GN evaluated target graph exporter and generator-action extraction added
- [x] gclient-based DEPS audit exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Test-infrastructure inventory tool added; fixture expectation corrected
- [x] License/provenance signal inventory tool added
- [x] Documentation for inventory, GN, DEPS, platform matrix, tests, and license/provenance added
- [x] Hosted-runner validation workflow extended to cover all tools
- [x] Manual self-hosted full-checkout audit workflow added

## M0 execution status

| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Historical research snapshot must be revalidated during full checkout |
| Filesystem inventory | Tool ready, real run pending | Requires completed gclient checkout |
| Recursive DEPS closure | Exporter implemented, real run pending | Requires completed checkout; platform-specific conditions still need review |
| GN target graph | Exporter implemented, real exports pending | Requires generated GN output directories for intended configurations |
| Generated-code provenance | Partial | GN action-like targets expose scripts, inputs, outputs, and deps; imported generator modules and full output ownership remain open |
| Platform matrix | Analyzer implemented, fixture CI passed | Real comparison pending; no platform coverage is claimed yet |
| Test infrastructure | Tool implemented, CI correction pending | Fixture assertion corrected; no Chromium tests executed |
| License and provenance | Signal scanner implemented, CI pending | SPDX text, license candidates, manifest hashes; no legal review or approval |
| Native dependency dispositions | Not complete | Depends on full recursive dependency closure and human review |

## Test infrastructure inventory

`tools/test_infrastructure.py` combines filesystem path/name candidates with optional GN graph exports. It records likely test files, harness configuration files, test-data paths, and GN targets marked `testonly = true` or matching test-related labels. It writes `test_infrastructure.json` and `test_infrastructure.md`.

## License and provenance inventory

`tools/license_provenance.py` records candidate license/notice files, dependency manifest candidates, SHA-256 hashes, SPDX-License-Identifier text, basic copyright-notice signals, and URLs in candidate license files. It writes `license_provenance.json` and `license_provenance.md`.

This is evidence collection only. SPDX text is not validated, license compatibility is not decided, hashes do not establish origin, and no legal conclusion is inferred. Vendored sources, generated files, CIPD packages, and transitive dependencies still require separate provenance tracing.

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.
