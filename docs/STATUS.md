# Ruthenium Status

Last updated: 2027-01-01

Latest tooling CI: [Run #27 — success](https://github.com/IamFILINT/Ruthenium/actions/runs/53129480276). Python compilation and all three fixture tests passed.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Ruthenium`
- [x] Project charter and hard constraints documented
- [x] Initial architecture direction documented
- [x] M0 audit plan documented
- [x] Roadmap documented
- [x] First-pass inventory scanner added
- [x] GN evaluated target graph exporter added
- [x] GN exporter usage and limitations documented
- [x] First-pass GN code-generation action extraction added
- [x] gclient-based DEPS audit tool added
- [x] DEPS audit usage and limitations documented
- [x] Hosted-runner tooling validation workflow added
- [x] Manual self-hosted full-checkout audit workflow added

## M0 execution status

| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Prior research snapshot recorded; revision must be revalidated during full checkout |
| Filesystem inventory | Tool ready, not run on full checkout | Requires completed gclient checkout |
| Recursive DEPS closure | gclient-based exporter implemented; real Chromium run pending | Requires a complete gclient checkout and platform-specific review |
| GN target graph | Exporter implemented; real Chromium export pending | Requires generated GN output directories for each platform/configuration |
| Generated-code provenance | Partial | GN action-like targets now export scripts, inputs, outputs, and deps; generator module tracing and full output ownership remain open |
| Platform matrix | Not done | Textual markers are not build evidence |
| Test inventory | First-pass candidates only | Test harnesses and data still need mapping |
| License review | Not done | Filename candidates are not legal review |
| Native dependency dispositions | Not done | Depends on full dependency closure |

## Execution blocker

The complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The full audit workflow requires a self-hosted Linux x64 runner carrying the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

The GN and DEPS exporters have fixture-based self-tests wired into CI. Latest validation run #27 passed all three tools, including GN action-level generator extraction; real Chromium graph/dependency exports have not yet been produced. No full Chromium source audit, source migration, or Rust browser implementation is claimed at this stage.
