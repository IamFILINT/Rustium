# Dependency Resolution

## Purpose

`tools/dependency_resolution.py` computes transitive GN build-graph reachability from selected GN root targets to checkout dependencies that have explicit, evidence-backed `consumes-checkout-dependency` bindings in a unified dependency graph.

It answers which explicitly bound checkout dependencies are reachable from a given GN target through exported GN dependency edges and preserves a shortest witness path.

## Usage

Build the unified graph first with `tools/dependency_graph.py`, then run:

```bash
python3 tools/dependency_resolution.py \
  --graph /audit/unified-dependency-graph/dependency_graph.json \
  --root 'gn://browser:browser' \
  --output /audit/dependency-resolution
```

Omit `--root` to analyze every GN target present in the graph. Repeat `--root` to select multiple roots. Root IDs must exactly match IDs in the graph (normally `gn:<GN label>`).

## Outputs

- `dependency_resolution.json`: per-configuration root closures, explicit consumer mappings, evidence paths, and unresolved checkout dependencies.
- `dependency_resolution.md`: human-readable consumer table and root-target dependency paths.

## Resolution semantics

- GN dependency edges are traversed in the direction “target depends on dependency”.
- External checkout dependencies are included only through explicit `consumes-checkout-dependency` edges.
- The evidence path is a shortest GN dependency path followed by the explicit checkout binding.
- Configurations are evaluated separately; a dependency is not assumed to exist in a configuration where it has no exported binding.
- Root targets are included only in configurations where the GN export records that target as observed. Minimal fixture graphs without per-target observations retain the supplied root for each listed configuration.
- Unbound checkout dependencies remain unresolved. They are not classified as unused.

## Limitations

This is build-graph reachability, not proof of runtime loading, source-level includes, ABI coupling, or license obligations. The current graph does not encode semantic transitive dependencies between external checkouts. Those require additional source, manifest, DEPS, package-manager, and provenance evidence. The tool does not automatically create or approve dependency bindings.

## Validation

```bash
python3 tools/dependency_resolution.py --self-test
```
