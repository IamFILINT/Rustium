# Platform Matrix Analyzer

The platform matrix analyzer compares exports from multiple independently generated Chromium configurations. It does not generate GN output directories, configure platforms, build targets, or claim that the supplied set is exhaustive.

## Required input

Each configuration directory must contain:

- `gn_target_graph.json` — output from `tools/gn_graph.py`.

Optional files:

- `gn_generation_targets.json` — action-like GN targets exported by the GN tool.
- `gclient_declared_revisions.json` — declared dependency revisions from `tools/deps_audit.py`.
- `gclient_actual_revisions.json` — actual checked-out dependency revisions. Preserved as an input indicator; not conflated with declared revisions in the comparison.

## Usage

```bash
python3 tools/platform_matrix.py \
  --config linux-x64=/audit/linux-x64 \
  --config mac-arm64=/audit/mac-arm64 \
  --config win-x64=/audit/win-x64 \
  --output /audit/platform-matrix
```

At least two configurations are required. Configuration names must be unique.

Outputs:

- `platform_matrix.json` — machine-readable comparison, including per-target property summaries and declared dependency differences.
- `platform_matrix.md` — concise human-readable report.

Run the fixture test:

```bash
python3 tools/platform_matrix.py --self-test
```

## What is compared

- GN target labels: common, configuration-specific, and absent labels.
- Selected target properties: type, toolchain, generator script/arguments, inputs, sources, outputs, dependencies, and testonly.
- GN action-like generator target presence.
- gclient declared dependency entries and whether their declared values differ.

## Interpretation constraints

- A target absent from one export is not automatically unsupported on that platform. GN args, feature flags, toolchain selection, and generation state can explain the difference.
- Target presence is not build evidence. Build/test results must be recorded separately.
- The analyzer compares only the configurations supplied. A complete platform matrix needs an explicit coverage plan for OS, CPU, toolchain, build mode, and relevant feature combinations.
- Declared dependency revisions and actual checked-out revisions are different facts. Do not infer one from the other.
- Generator target presence is not full generator provenance. Imported scripts, generated-file ownership, and execution behavior still need deeper tracing.
- Missing optional exports are reported through input metadata; they are not silently treated as proof that no dependencies or generators exist.

## Acceptance criteria

- Deterministic fixture self-test covers common and platform-specific targets, generator presence, and differing dependency declarations.
- Tool compiles and runs in the hosted validation workflow.
- Real Chromium comparisons remain pending until valid exports exist for at least two intended configurations.
