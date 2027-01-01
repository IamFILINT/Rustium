# Ruthenium Status

Last updated: 2027-01-01

Latest tooling CI before platform-matrix integration: [Run #27 — success](https://github.com/IamFILINT/Ruthenium/actions/runs/53129480276). That run validated the inventory, GN graph, and DEPS audit tools. Platform-matrix integration is awaiting its first CI run.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Ruthenium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] First-pass filesystem inventory scanner added
- [x] GN evaluated target graph exporter added
- [x] GN action-level generator extraction added
- [x] gclient-based DEPS audit exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Documentation for inventory, GN, DEPS, and platform matrix tools added
- [x] Hosted-runner validation workflow covers all four tools
- [x] Manual self-hosted full-checkout audit workflow added

## M0 execution status

| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Historical research snapshot must be revalidated during full checkout |
| Filesystem inventory | Tool ready, real run pending | Requires completed gclient checkout |
| Recursive DEPS closure | Exporter implemented, real run pending | Requires completed checkout; platform-specific conditions still need review |
| GN target graph | Exporter implemented, real exports pending | Requires generated GN output directories for intended configurations |
| Generated-code provenance | Partial | GN action-like targets expose scripts, inputs, outputs, and deps; imported generator modules and full output ownership remain open |
| Platform matrix | Analyzer implemented, real comparison pending | Compares only supplied GN/DEPS exports; no platform coverage is claimed yet |
| Test inventory | Not complete | Candidate discovery and harness/data mapping remain |
| License and provenance review | Not complete | Filename candidates and hashes are not legal review |
| Native dependency dispositions | Not complete | Depends on the full recursive dependency closure |

## Platform matrix tool

`tools/platform_matrix.py` accepts at least two export directories, each containing `gn_target_graph.json`. It compares target presence and selected target properties, generator-target presence, and declared gclient dependency entries. It writes `platform_matrix.json` and `platform_matrix.md`.

Example:

```bash
python3 tools/platform_matrix.py \
  --config linux-x64=/audit/linux-x64 \
  --config mac-arm64=/audit/mac-arm64 \
  --output /audit/platform-matrix
```

The analyzer does not configure or build Chromium. A target missing from one graph is not by itself proof that a platform is unsupported. The comparison is only as complete as its supplied exports.

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.
