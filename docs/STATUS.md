# Rustium Status

Last updated: 2027-01-01

Latest confirmed CI tooling validation: [Run #118](https://github.com/IamFILINT/Rustium/actions/runs/53135567461) completed successfully. Python compilation and all twelve self-tests passed, including the generated-code provenance/output-ownership fixtures added to `tools/gn_graph.py`. The full-audit workflow now also passes `--source-root` to capture script hashes and static import candidates. The full-audit workflow itself has not yet run on the required self-hosted runner. The full-audit workflow now pins the requested Chromium SHA across `gclient sync`, verifies that the checked-out SHA did not change, and accepts only an exact 40-character commit SHA (rather than interpolating an unrestricted ref into the shell). The full-audit workflow itself has not yet run on the required self-hosted runner.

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
- [x] Full-audit workflow expanded to run the existing M0 passes against a pinned checkout and one evaluated Linux x64 GN configuration
- [x] Generated-code provenance and output-ownership mapping added to `gn_graph.py` with fixture coverage
- [x] Scoped repository-relative directory/file scanning added to `inventory.py`, `license_provenance.py`, and `checkout_inputs.py`

## M0 execution status

| Audit area | Status | Notes |
|---|---|---|
| Repository and revision baseline | Partial | Historical research snapshot must be revalidated during full checkout |
| Filesystem inventory | Tool ready, real run pending | Requires completed gclient checkout |
| Recursive DEPS closure | Exporter implemented, real run pending | Platform-specific conditions still need review |
| GN target graph | Exporter implemented, real exports pending | Requires generated GN output directories for intended configurations |
| Generated-code provenance | Partial | `generated_code_provenance.json` now maps declared generator commands, inputs, outputs, unique/ambiguous output ownership, script SHA-256, and static import candidates when `--source-root` is supplied; real exports and source review remain pending |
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

## Full-audit workflow readiness

The manual workflow now runs the existing inventory passes against a pinned Chromium checkout: filesystem inventory, declared/actual and all-OS gclient revision exports, Linux x64 GN generation and graph export, checkout-input and license/provenance signals, test-infrastructure candidates, evidence correlation, and the unified GN/gclient graph. It explicitly records that this is a first real baseline, not M0 completion. No new audit script was introduced for this workflow expansion.

The workflow has not yet been run against Chromium. Its first execution still requires a user-managed self-hosted Linux x64 runner with the `large-disk` label and sufficient disk, memory, CPU, and network capacity. The revision input is restricted to a full commit SHA and the post-sync checkout is checked against that SHA.

No real Chromium graph/dependency exports, complete source audit, source migration, or Rust browser implementation are claimed at this stage.
