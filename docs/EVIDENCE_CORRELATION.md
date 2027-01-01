# M0 Evidence Correlation

`tools/evidence_correlator.py` joins existing evidence exports to make the next manual audit pass more efficient.

## Inputs

- `checkout_inputs.json` from the non-Git checkout inventory.
- `license_provenance.json` from the license/provenance scanner.
- One or more configuration export directories containing `gclient_declared_revisions.json`, `gclient_actual_revisions.json`, and optionally `gn_target_graph.json`.

## Usage

```bash
python3 tools/evidence_correlator.py \
  --checkout-inputs /audit/checkout-inputs/checkout_inputs.json \
  --license-provenance /audit/license-provenance/license_provenance.json \
  --export linux-x64=/audit/linux-x64 \
  --export mac-arm64=/audit/mac-arm64 \
  --output /audit/evidence-correlation
```

Outputs `evidence_correlation.json` and `evidence_correlation.md`.

## What it correlates

- Declared and actual gclient revisions by dependency and configuration, including explicit revision-mismatch records when both values are present and differ.
- Third-party metadata, license-file, and dependency-manifest candidates whose paths overlap a checkout dependency.
- Hook declaration locations and unresolved command context.
- CIPD reference lines and package-path candidates.
- Literal GN source/input/output path overlaps as possible consumer leads.

## Evidence discipline

Revision mismatches are deterministic comparisons of the exported values; a matching revision is only reported as no mismatch observed, not as proof of provenance or integrity. All path-based correlations are explicitly marked as candidates. A path overlap is not proof of dependency applicability or consumption. The tool does not create GN-to-checkout binding edges, evaluate DEPS, expand hook commands, resolve CIPD instances, or make license decisions. A reviewer must inspect the original DEPS/BUILD.gn/CIPD/license evidence before updating a binding or disposition register.
