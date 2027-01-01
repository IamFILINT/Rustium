# Rustium Status

Last updated: 2027-01-01

Latest confirmed tooling validation: [Run #106](https://github.com/IamFILINT/Rustium/actions/runs/53132083675) completed successfully. Python compilation and all eleven self-tests passed, including dependency resolution and its cross-configuration root-presence checks.

## Repository bootstrap

- [x] Repository created: `IamFILINT/Rustium`
- [x] Project charter, architecture direction, and roadmap documented
- [x] Filesystem inventory scanner added
- [x] GN evaluated target graph exporter and generator-action extraction added
- [x] gclient-based DEPS revision exporter added
- [x] Cross-configuration platform matrix analyzer added
- [x] Test-infrastructure candidate inventory added
- [x] License/provenance signal inventory added
- [x] Native dependency disposition register validator added
- [x] Unified GN/gclient dependency graph exporter added
- [x] Dependency evidence coverage auditor added
- [x] Non-Git checkout input inventory added for hook/CIPD/submodule and third-party metadata signals
- [x] M0 evidence correlation candidate generator added
- [x] GN-root dependency resolution and shortest evidence-path exporter added
- [x] Documentation and fixture self-tests added for the tooling above

## M0 execution status

| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Historical research snapshot must be revalidated during full checkout |
| Filesystem inventory | Tool ready, real run pending | Requires completed gclient checkout |
| Recursive DEPS closure | Exporter implemented, real run pending | Platform-specific conditions still need review |
| GN target graph | Exporter implemented, real exports pending | Requires generated GN output directories for intended configurations |
| Generated-code provenance | Partial | Generator actions expose scripts, inputs, outputs, and deps; imported generator modules and output ownership remain open |
| Platform matrix | Analyzer implemented, real comparison pending | Fixture CI passed; no real platform coverage is claimed |
| Test infrastructure | Tool implemented, real inventory pending | Candidate inventory only; no Chromium tests executed |
| License and provenance | Signal scanner implemented, real audit pending | No legal review or compatibility approval |
| Native dependency dispositions | Register validator implemented, decisions pending | No Chromium dependency has been dispositioned |
| Unified dependency graph | Exporter implemented, real exports pending | GN-to-checkout bindings require explicit source evidence |
| Dependency evidence coverage | Tool implemented, real register pending | Requires real graph and human-reviewed evidence register |
| Evidence correlation | Tool implemented, real exports pending | Correlations remain candidate-only; no inferred bindings |
| Dependency resolution | Tool implemented, fixture CI passed | Computes GN-root reachability through explicit checkout bindings; real exports and binding evidence remain pending |

## Dependency resolution

The dependency-resolution fixture suite passed in [Run #106](https://github.com/IamFILINT/Rustium/actions/runs/53132083675), including a regression check that excludes GN roots from configurations where they were not observed.


`tools/dependency_resolution.py` traverses GN dependency edges separately for each exported configuration, then follows only explicit `consumes-checkout-dependency` bindings. It reports root-target closures, dependency consumer mappings, and shortest witness paths. Unbound checkout dependencies remain unresolved rather than being treated as unused. See [DEPENDENCY_RESOLUTION.md](DEPENDENCY_RESOLUTION.md).

## Execution blocker

A complete Chromium checkout is too large to assume a standard GitHub-hosted runner can handle. The manual full-checkout workflow requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.
