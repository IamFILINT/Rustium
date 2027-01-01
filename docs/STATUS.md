# Ruthenium Status

Last updated: 2027-01-01

Latest completed tooling CI: [Run #31 — success](https://github.com/IamFILINT/Ruthenium/actions/runs/53129683006). It validated the platform matrix analyzer alongside the existing inventory, GN graph, and DEPS tools. Test-infrastructure inventory has since been added and is awaiting its first CI run.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Ruthenium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] First-pass filesystem inventory scanner added
- [x] GN evaluated target graph exporter and generator-action extraction added
- [x] gclient-based DEPS audit exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Test-infrastructure inventory tool added
- [x] Documentation for inventory, GN, DEPS, platform matrix, and test infrastructure added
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
| Test infrastructure | Analyzer implemented, first CI run pending | Path/harness/data candidates and GN testonly targets; no tests executed |
| License and provenance review | Not complete | Filename candidates and hashes are not legal review |
| Native dependency dispositions | Not complete | Depends on the full recursive dependency closure |

## Test infrastructure inventory

`tools/test_infrastructure.py` combines filesystem path/name candidates with optional GN graph exports. It records likely test files, harness configuration files, test-data paths, and GN targets marked `testonly = true` or matching test-related labels. It writes `test_infrastructure.json` and `test_infrastructure.md`.

Example:

```bash
python3 tools/test_infrastructure.py \
  --root /path/to/chromium/src \
  --gn-export linux-x64=/audit/linux-x64 \
  --output /audit/test-infrastructure
```

These are inventory candidates, not test execution results. Harness files are not parsed, test data is not mapped to consumers, and GN target presence does not prove that a test runs or passes.

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.
