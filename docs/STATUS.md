# Ruthenium Status

Last updated: 2027-01-01

Latest fully successful tooling validation: [Run #31](https://github.com/IamFILINT/Ruthenium/actions/runs/53129683006). Run [#46](https://github.com/IamFILINT/Ruthenium/actions/runs/53129967088) still failed because the test-infrastructure fixture contains three path/name candidates, not two; the corrected assertion is now committed and a fresh run is pending.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Ruthenium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] First-pass filesystem inventory scanner added
- [x] GN evaluated target graph exporter and generator-action extraction added
- [x] gclient-based DEPS audit exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Test-infrastructure inventory tool added; fixture expectation corrected
- [x] License/provenance signal inventory tool added
- [x] Documentation for inventory, GN, DEPS, platform matrix, tests, license/provenance, and dependency disposition added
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
| Test infrastructure | Tool implemented, CI rerun pending | Run #46 exposed the fixture's actual count of three path/name candidates; assertion corrected in a follow-up commit; no Chromium tests executed |
| License and provenance | Signal scanner implemented, CI pending | SPDX text, license candidates, manifest hashes; no legal review or approval |
| Native dependency dispositions | Register validator implemented; real decisions pending | Validates human-authored keep/replace/rewrite/exclude/pending records; no Chromium dependency has been dispositioned yet |

## Test infrastructure inventory

`tools/test_infrastructure.py` combines filesystem path/name candidates with optional GN graph exports. It records likely test files, harness configuration files, test-data paths, and GN targets marked `testonly = true` or matching test-related labels. It writes `test_infrastructure.json` and `test_infrastructure.md`.

## License and provenance inventory

`tools/license_provenance.py` records candidate license/notice files, dependency manifest candidates, SHA-256 hashes, SPDX-License-Identifier text, basic copyright-notice signals, and URLs in candidate license files. It writes `license_provenance.json` and `license_provenance.md`.

This is evidence collection only. SPDX text is not validated, license compatibility is not decided, hashes do not establish origin, and no legal conclusion is inferred. Vendored sources, generated files, CIPD packages, and transitive dependencies still require separate provenance tracing.

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.

## Native dependency disposition

`tools/dependency_disposition.py` validates a human-authored register and emits JSON/Markdown reports. It enforces decision-specific evidence fields and requires a named reviewer plus timestamp for accepted decisions. It does not discover dependencies or make decisions. See [NATIVE_DEPENDENCY_DISPOSITION.md](NATIVE_DEPENDENCY_DISPOSITION.md).
