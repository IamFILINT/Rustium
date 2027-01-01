# Dependency Evidence Coverage

`tools/dependency_coverage.py` evaluates whether each checkout dependency observed in a unified dependency graph has evidence recorded for six required dimensions.

## Dimensions

- `source_provenance`: upstream identity, origin, and provenance trail.
- `revision`: pinned revision/version and evidence supporting it.
- `license`: applicable license text and provenance evidence.
- `transitive_closure`: evidence that recursive dependencies have been identified.
- `consumer_mapping`: evidence connecting the dependency to its actual consumers.
- `disposition`: a reviewed keep/replace/rewrite/exclude decision.

## Evidence register schema

The input is a JSON object with `schema_version: 1` and a `dependencies` array. Each record uses the exact graph node ID (for example, `checkout:src/third_party/example`) as `dependency_id`.

Each dimension is an object with:
- `status`: `missing`, `provided`, or `verified`.
- `references`: non-empty evidence references for provided/verified states.
- `reviewer` and `reviewed_at`: required for verified states.

Example:

```json
{
  "schema_version": 1,
  "dependencies": [
    {
      "dependency_id": "checkout:src/third_party/example",
      "source_provenance": {
        "status": "provided",
        "references": ["audit/upstream-origin.md"]
      },
      "revision": {
        "status": "verified",
        "references": ["exports/gclient_actual_revisions.json"],
        "reviewer": "reviewer-handle",
        "reviewed_at": "2027-01-01"
      }
    }
  ]
}
```

Unspecified dimensions and dependencies omitted from the register are treated as missing.

## Running

```bash
python tools/dependency_coverage.py \
  --graph audit/dependency_graph.json \
  --register audit/dependency_evidence.json \
  --output audit/dependency-coverage
```

Outputs:
- `dependency_coverage.json`: machine-readable per-dependency and per-dimension results.
- `dependency_coverage.md`: review-oriented summary.

## Interpretation and limits

- `complete` requires all six dimensions to be `verified`.
- `partial` means at least one dimension has a provided or verified evidence reference.
- `missing` means no evidence references are recorded.
- A verified state records a human attestation. The tool does not independently validate source material, reviewer competence, license compatibility, or legal sufficiency.
- The tool assesses only checkout dependencies present in the supplied graph. It cannot detect dependencies omitted from the graph.
- Empty or placeholder references are rejected only when structurally blank; reviewers must still inspect references for quality and authenticity.

This is an evidence-coverage control, not an automated dependency approval mechanism.
