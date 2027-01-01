#!/usr/bin/env python3
"""Resolve transitive checkout dependencies reachable from GN targets.

Only explicit consumes-checkout-dependency edges are treated as external
dependency bindings. The tool computes GN dependency reachability per supplied
configuration and emits shortest evidence paths; it never guesses bindings.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


GN_EDGE_KINDS = {"gn-dependency", "gn-public-dependency", "gn-data-dependency"}


def load_graph(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load dependency graph {path}: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("nodes"), list) or not isinstance(value.get("edges"), list):
        raise ValueError("Input must be a dependency_graph.json object with nodes and edges arrays")
    return value


def resolve(graph: dict[str, Any], selected_roots: list[str] | None = None) -> dict[str, Any]:
    nodes = {row["id"]: row for row in graph["nodes"]
             if isinstance(row, dict) and isinstance(row.get("id"), str)}
    edges = [row for row in graph["edges"] if isinstance(row, dict)]
    configurations = graph.get("configurations", [])
    if not isinstance(configurations, list) or not configurations:
        configurations = sorted({c for edge in edges for c in edge.get("configurations", [])})
    roots = selected_roots or sorted(
        node_id for node_id, node in nodes.items() if node.get("kind") == "gn-target"
    )
    unknown_roots = sorted(set(roots) - set(nodes))
    if unknown_roots:
        raise ValueError("Unknown root target IDs: " + ", ".join(unknown_roots))
    invalid_roots = sorted(root for root in roots if nodes[root].get("kind") != "gn-target")
    if invalid_roots:
        raise ValueError("Root IDs must identify GN targets: " + ", ".join(invalid_roots))

    results = []
    dependency_consumers: dict[str, set[str]] = defaultdict(set)
    dependency_configurations: dict[str, set[str]] = defaultdict(set)
    for config in configurations:
        adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
        bindings: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for edge in edges:
            if config not in edge.get("configurations", []):
                continue
            kind, source, target = edge.get("kind"), edge.get("source"), edge.get("target")
            if kind in GN_EDGE_KINDS and source in nodes and target in nodes:
                adjacency[source].append((target, kind))
            elif kind == "consumes-checkout-dependency" and source in nodes and target in nodes:
                bindings[source].append((target, kind))
                dependency_consumers[target].add(source)
                dependency_configurations[target].add(config)

        for root in roots:
            observed = nodes[root].get("observed", {})
            observed_configs = observed.get("configurations") if isinstance(observed, dict) else None
            # Older/minimal fixture graphs may omit observations; real exports include them.
            if isinstance(observed_configs, list) and config not in observed_configs:
                continue
            queue = deque([(root, [root])])
            visited = {root}
            paths: dict[str, list[str]] = {}
            while queue:
                current, path = queue.popleft()
                for dep_id, _kind in sorted(adjacency.get(current, [])):
                    if dep_id not in visited:
                        visited.add(dep_id)
                        queue.append((dep_id, path + [dep_id]))
                for checkout_id, _kind in sorted(bindings.get(current, [])):
                    paths.setdefault(checkout_id, path + [checkout_id])
            results.append({
                "configuration": config,
                "root": root,
                "reachable_gn_target_count": len(visited),
                "checkout_dependency_count": len(paths),
                "checkout_dependencies": [
                    {"id": dep_id, "name": nodes.get(dep_id, {}).get("name", dep_id),
                     "evidence_path": paths[dep_id]}
                    for dep_id in sorted(paths)
                ],
            })

    checkout_ids = sorted(node_id for node_id, node in nodes.items()
                          if node.get("kind") == "checkout-dependency")
    unresolved = [dep_id for dep_id in checkout_ids if dep_id not in dependency_consumers]
    consumers = [{
        "id": dep_id,
        "name": nodes[dep_id].get("name", dep_id),
        "consumer_gn_targets": sorted(dependency_consumers.get(dep_id, set())),
        "bound_configurations": sorted(dependency_configurations.get(dep_id, set())),
        "unbound": dep_id not in dependency_consumers,
    } for dep_id in checkout_ids]
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "configurations": configurations,
        "root_count": len(roots),
        "checkout_dependency_count": len(checkout_ids),
        "resolved_checkout_dependency_count": len(checkout_ids) - len(unresolved),
        "unresolved_checkout_dependency_count": len(unresolved),
        "unresolved_checkout_dependencies": unresolved,
        "dependency_consumers": consumers,
        "root_resolutions": results,
        "limitations": [
            "Only explicit consumes-checkout-dependency bindings are resolved as external dependencies.",
            "GN reachability is limited to dependency edges present in the supplied exports and configurations.",
            "A checkout dependency with no binding is unresolved, not proven unused.",
            "This computes build-graph reachability, not runtime loading, source include, ABI, or license dependency semantics.",
            "No transitive relationship between two checkout dependencies is inferred from gclient revision records.",
        ],
    }


def self_test() -> None:
    graph = {
        "configurations": ["linux"],
        "nodes": [
            {"id": "gn://:browser", "kind": "gn-target"},
            {"id": "gn://:content", "kind": "gn-target"},
            {"id": "gn://:net", "kind": "gn-target"},
            {"id": "checkout:src/third_party/tls", "kind": "checkout-dependency", "name": "src/third_party/tls"},
            {"id": "checkout:src/third_party/zlib", "kind": "checkout-dependency", "name": "src/third_party/zlib"},
        ],
        "edges": [
            {"source": "gn://:browser", "target": "gn://:content", "kind": "gn-dependency", "configurations": ["linux"]},
            {"source": "gn://:content", "target": "gn://:net", "kind": "gn-public-dependency", "configurations": ["linux"]},
            {"source": "gn://:net", "target": "checkout:src/third_party/tls", "kind": "consumes-checkout-dependency", "configurations": ["linux"]},
        ],
    }
    report = resolve(graph, ["gn://:browser"])
    assert report["root_resolutions"][0]["checkout_dependency_count"] == 1
    assert report["root_resolutions"][0]["checkout_dependencies"][0]["id"] == "checkout:src/third_party/tls"
    assert report["root_resolutions"][0]["checkout_dependencies"][0]["evidence_path"] == [
        "gn://:browser", "gn://:content", "gn://:net", "checkout:src/third_party/tls"]
    assert report["unresolved_checkout_dependencies"] == ["checkout:src/third_party/zlib"]

    # A GN target observed only on Linux must not be reported as a macOS root.
    multi = {
        "configurations": ["linux", "mac"],
        "nodes": [
            {"id": "gn://:linux-only", "kind": "gn-target",
             "observed": {"configurations": ["linux"]}},
            {"id": "checkout:src/third_party/tls", "kind": "checkout-dependency"},
        ],
        "edges": [
            {"source": "gn://:linux-only", "target": "checkout:src/third_party/tls",
             "kind": "consumes-checkout-dependency", "configurations": ["linux"]},
        ],
    }
    multi_report = resolve(multi, ["gn://:linux-only"])
    assert [row["configuration"] for row in multi_report["root_resolutions"]] == ["linux"]
    try:
        resolve(multi, ["checkout:src/third_party/tls"])
    except ValueError:
        pass
    else:
        raise AssertionError("checkout dependencies cannot be selected as GN roots")
    print("dependency resolution self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, help="dependency_graph.json input")
    parser.add_argument("--root", action="append", help="Optional GN root node ID; repeatable")
    parser.add_argument("--output", type=Path, default=Path("rustium-dependency-resolution"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.graph:
        parser.error("--graph is required unless --self-test is used")
    report = resolve(load_graph(args.graph), args.root)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "dependency_resolution.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Rustium Dependency Resolution", "",
        f"Generated: {report['generated_at']}", "",
        f"- Configurations: {', '.join(report['configurations'])}",
        f"- Checkout dependencies: **{report['checkout_dependency_count']}**",
        f"- With explicit consumer bindings: **{report['resolved_checkout_dependency_count']}**",
        f"- Unresolved: **{report['unresolved_checkout_dependency_count']}**", "",
        "## Checkout dependency consumers", "",
        "| Dependency | GN consumers | Configurations | Status |",
        "|---|---|---|---|",
    ]
    for row in report["dependency_consumers"]:
        status = "bound" if not row["unbound"] else "unresolved"
        lines.append(f"| `{row['name']}` | {', '.join(row['consumer_gn_targets']) or '—'} | {', '.join(row['bound_configurations']) or '—'} | {status} |")
    lines += ["", "## Root target transitive closure", ""]
    for row in report["root_resolutions"]:
        lines += [f"### `{row['root']}` ({row['configuration']})", "",
                  f"Reachable GN targets: {row['reachable_gn_target_count']}; explicitly bound checkout dependencies: {row['checkout_dependency_count']}.", ""]
        for dep in row["checkout_dependencies"]:
            lines.append(f"- `{dep['name']}` — path: " + " → ".join(f"`{item}`" for item in dep["evidence_path"]))
        lines.append("")
    lines += ["## Limitations", ""] + [f"- {item}" for item in report["limitations"]] + [""]
    (args.output / "dependency_resolution.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "root_count": report["root_count"],
        "checkout_dependency_count": report["checkout_dependency_count"],
        "resolved_checkout_dependency_count": report["resolved_checkout_dependency_count"],
        "unresolved_checkout_dependency_count": report["unresolved_checkout_dependency_count"],
        "output": str(args.output.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
