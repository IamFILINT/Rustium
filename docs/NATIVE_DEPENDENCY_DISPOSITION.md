# Native Dependency Disposition

## Purpose

This register records an explicit, reviewable decision for every native dependency discovered during the M0 dependency audit. It is a decision ledger, not a dependency discovery engine and not an automated migration planner.

The register must be populated from the actual recursive dependency closure: Chromium DEPS, GN target dependencies, CIPD packages, vendored sources, generated-code toolchains, and relevant platform-specific dependencies. Do not populate it from assumptions or a short list of familiar libraries.

## Disposition values

| Value | Meaning | Minimum additional evidence |
|---|---|---|
| `keep-rust` | Retain a dependency whose native implementation is Rust and whose provenance/license evidence has been reviewed | `native_language: "Rust"` and non-empty `license_evidence` |
| `replace` | Replace the dependency with an identified alternative | `replacement` |
| `rewrite` | Reimplement the required capability within Ruthenium | `target_owner` |
| `exclude` | Remove the dependency/capability from the product scope | `impact_assessment` |
| `pending` | No disposition is ready | `review_status` should be `proposed` or `deferred` |

A Rust implementation is not automatically approved: security, maintenance, platform support, dependency closure, license compatibility, and provenance still require review. Likewise, a C/C++ dependency must not be marked replace/rewrite/exclude without an impact assessment.

## Review states

- `proposed`: recorded but not accepted.
- `accepted`: explicitly approved by a named reviewer and timestamped.
- `rejected`: reviewed and rejected; retain rationale and follow-up.
- `deferred`: review intentionally postponed; use `pending` disposition.

The validator does not grant acceptance. It only checks that an accepted record includes a reviewer and review timestamp.

## Record schema

Each record requires:

- Identity: `id`, `name`, `source`, `version_or_revision`.
- Classification: `ecosystem`, `native_language`, `scope`, `platforms`.
- Closure and compliance: `license_evidence`, `transitive_dependencies`.
- Decision: `disposition`, `rationale`, `evidence`, `review_status`.
- Conditional fields: `replacement` for replace; `target_owner` for rewrite; `impact_assessment` for exclude; `reviewer` and `reviewed_at` for accepted.

The `source` object uses `kind` (DEPS, GN, CIPD, vendored, Cargo, or other) and `reference` (a path, target label, package identifier, or upstream URL). Evidence fields should point to concrete audit artifacts, source locations, upstream records, hashes, or review documents.

## Workflow

1. Produce real per-platform DEPS and GN exports from a complete Chromium checkout.
2. Normalize every direct and transitive native dependency, including CIPD and vendored/generated inputs.
3. Assign stable IDs and record platform conditions and dependency edges.
4. Attach license/provenance evidence without treating a filename or SPDX string as legal approval.
5. Propose a disposition with a technical rationale and impact analysis.
6. Have a human reviewer accept/reject/defer it.
7. Run the validator and preserve the generated JSON/Markdown report with the audit artifacts.

## Usage

Create a JSON register with this top-level shape:

```json
{
  "schema_version": 1,
  "records": []
}
```

Validate and generate reports:

```bash
python3 tools/dependency_disposition.py \
  --input /audit/native-dependency-dispositions.json \
  --output /audit/dependency-disposition
```

Run the fixture test:

```bash
python3 tools/dependency_disposition.py --self-test
```

Outputs are `dependency_disposition.json` and `dependency_disposition.md`.

## Important limitations

- The tool does not discover dependencies or prove the supplied closure is complete.
- It does not infer whether a component is safe, maintained, compatible, or legally usable.
- Evidence references are not independently fetched or verified.
- A successful validation means the register is structurally consistent, not that its decisions are correct.
- No real Chromium dependency has been dispositioned yet; that requires the full M0 audit and human review.
