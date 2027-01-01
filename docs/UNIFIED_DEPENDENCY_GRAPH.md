# Unified Dependency Graph

## Purpose

`tools/dependency_graph.py` combines observed GN target relationships, gclient checkout revision records, and GN generator input/output records into one normalized graph. It can also incorporate explicit human-authored relationships between GN targets and checked-out dependencies.

The graph preserves the distinction between build-graph dependencies and source-checkout dependencies. It does not infer that a GN target consumes a particular external checkout merely because both appear in the same repository.

## Node kinds

- `gn-target`: an evaluated GN target from a supplied configuration.
- `checkout-dependency`: a dependency reported by gclient declared or actual revision exports.
- `generated-input`: a path consumed by an exported generator action.
- `generated-output`: a path produced by an exported generator action.

## Edge kinds

- `gn-dependency`, `gn-public-dependency`, `gn-data-dependency`: relationships taken from evaluated GN target properties.
- `generator-input`, `generator-output`: input/output relationships retained from the GN generator export.
- `consumes-checkout-dependency`: an explicitly reviewed relationship supplied in a bindings file.

Every edge records the configuration and evidence source. The exporter does not invent edges when evidence is absent.

## Usage

Export one or more configurations first using `gn_graph.py` and `deps_audit.py`. Their outputs may be placed in the same configuration export directory.

Then run:

```bash
python3 tools/dependency_graph.py \
  --config linux-x64=/audit/linux-x64 \
  --config mac-arm64=/audit/mac-arm64 \
  --output /audit/unified-dependency-graph
```

Optional evidence-backed bindings use this JSON structure:

```json
{
  "schema_version": 1,
  "bindings": [
    {
      "gn_target": "//content:browser",
      "checkout_dependency": "src/third_party/example",
      "configurations": ["linux-x64"],
      "evidence": "Reviewed BUILD.gn and source include trace"
    }
  ]
}
```

Pass the file with `--bindings /audit/dependency-bindings.json`. Each binding must identify an existing GN target and checkout dependency, specify configurations, and cite evidence. Bindings are explicit human assertions, not automatic conclusions.

An optional disposition register can be attached with `--dispositions`. The tool attaches decisions only when the register ID exactly matches the checkout dependency name or its `checkout:` node ID. Run `dependency_disposition.py` separately to validate that register.

Outputs:

- `dependency_graph.json`: complete normalized nodes, edges, configuration observations, and evidence.
- `dependency_graph.md`: summary counts, checkout dependencies without explicit GN bindings, and review requirements.

## Interpretation rules

1. GN target dependencies describe build-graph relationships, not necessarily all runtime or source-level dependencies.
2. gclient records describe checkout revisions, not a complete semantic mapping to GN targets.
3. Generator inputs and outputs are paths; generated code ownership and generator implementation dependencies need further tracing.
4. A missing GN-to-checkout binding is unknown, not proof of non-use. The report lists checkout dependencies without explicit bindings so auditors can prioritize evidence gathering.
5. CIPD packages, hooks, toolchains, vendored sources, system libraries, and non-git dependencies require additional inventory sources.
6. Configuration absence is only meaningful for the exports actually supplied.
7. An attached disposition is metadata. This tool does not approve decisions or replace license/security review.

## Validation

Run the fixture test:

```bash
python3 tools/dependency_graph.py --self-test
```

The test covers GN edges, checkout nodes, generator output edges, and a manually evidenced target-to-checkout binding.
