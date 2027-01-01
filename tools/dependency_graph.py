#!/usr/bin/env python3
"""Build a normalized, evidence-preserving dependency graph from GN and gclient exports.

The tool merges observed GN target edges, gclient dependency records, generator
input/output relationships, and optional human-authored GN-to-checkout bindings.
It never guesses that a GN target consumes a particular external checkout.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def load_json(path: Path, required: bool = True) -> Any:
    if not path.is_file():
        if required:
            raise ValueError(f"Required input is missing: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load {path}: {exc}") from exc


def config_spec(spec: str) -> tuple[str, Path]:
    if "=" not in spec:
        raise ValueError(f"Invalid configuration {spec!r}; expected NAME=EXPORT_DIR")
    name, raw = spec.split("=", 1)
    if not name or not raw:
        raise ValueError(f"Invalid configuration {spec!r}; expected NAME=EXPORT_DIR")
    return name, Path(raw).expanduser().resolve()


def revision_fields(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {"revision_value": value}


def build(config_specs: list[str], output: Path,
          bindings_path: Path | None = None,
          dispositions_path: Path | None = None) -> dict[str, Any]:
    configs: dict[str, Path] = {}
    for spec in config_specs:
        name, directory = config_spec(spec)
        if name in configs:
            raise ValueError(f"Duplicate configuration name: {name}")
        configs[name] = directory
    if not configs:
        raise ValueError("At least one configuration is required")

    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    observations: dict[str, dict[str, Any]] = {}

    def add_node(node_id: str, kind: str, **attrs: Any) -> None:
        if node_id not in nodes:
            nodes[node_id] = {"id": node_id, "kind": kind, **attrs}
        else:
            for key, value in attrs.items():
                if key not in nodes[node_id] or nodes[node_id][key] in (None, [], {}):
                    nodes[node_id][key] = value

    def add_edge(source: str, target: str, kind: str, configuration: str,
                 evidence: str, **attrs: Any) -> None:
        key = (source, target, kind, configuration)
        row = edges.setdefault(key, {
            "source": source, "target": target, "kind": kind,
            "configurations": [], "evidence": [],
        })
        if configuration not in row["configurations"]:
            row["configurations"].append(configuration)
        if evidence not in row["evidence"]:
            row["evidence"].append(evidence)
        row.update({k: v for k, v in attrs.items() if k not in row})

    for config, directory in sorted(configs.items()):
        graph_path = directory / "gn_target_graph.json"
        graph = load_json(graph_path)
        target_map = graph.get("targets", graph) if isinstance(graph, dict) else None
        if not isinstance(target_map, dict):
            raise ValueError(f"Unsupported GN graph structure: {graph_path}")

        for label, props in target_map.items():
            if not isinstance(label, str) or not isinstance(props, dict):
                continue
            node_id = f"gn:{label}"
            add_node(node_id, "gn-target", label=label,
                     target_type=props.get("type"), toolchain=props.get("toolchain"))
            observations.setdefault(node_id, {"configurations": []})
            if config not in observations[node_id]["configurations"]:
                observations[node_id]["configurations"].append(config)

        for label, props in target_map.items():
            if not isinstance(label, str) or not isinstance(props, dict):
                continue
            source = f"gn:{label}"
            for field, edge_kind in (("deps", "gn-dependency"),
                                     ("public_deps", "gn-public-dependency"),
                                     ("data_deps", "gn-data-dependency")):
                values = props.get(field, [])
                if not isinstance(values, list):
                    continue
                for dep in values:
                    if isinstance(dep, str):
                        target = f"gn:{dep}"
                        add_node(target, "gn-target", label=dep)
                        add_edge(source, target, edge_kind, config,
                                 f"{graph_path.name}:{label}:{field}")

        gen_path = directory / "gn_generation_targets.json"
        generators = load_json(gen_path, required=False) or []
        if isinstance(generators, list):
            for generator in generators:
                if not isinstance(generator, dict) or not isinstance(generator.get("label"), str):
                    continue
                label = generator["label"]
                generator_id = f"gn:{label}"
                add_node(generator_id, "gn-target", label=label,
                         target_type=generator.get("type", "generator"))
                for field in ("inputs", "sources"):
                    for item in generator.get(field, []) if isinstance(generator.get(field, []), list) else []:
                        if isinstance(item, str):
                            file_id = f"file:{item}"
                            add_node(file_id, "generated-input", path=item)
                            add_edge(generator_id, file_id, "generator-input", config,
                                     f"{gen_path.name}:{label}:{field}")
                for item in generator.get("outputs", []) if isinstance(generator.get("outputs", []), list) else []:
                    if isinstance(item, str):
                        file_id = f"file:{item}"
                        add_node(file_id, "generated-output", path=item)
                        add_edge(generator_id, file_id, "generator-output", config,
                                 f"{gen_path.name}:{label}:outputs")

        for filename, actual in (("gclient_declared_revisions.json", False),
                                 ("gclient_actual_revisions.json", True)):
            path = directory / filename
            payload = load_json(path, required=False)
            if not isinstance(payload, dict):
                continue
            for dep_name, raw_value in payload.items():
                dep_id = f"checkout:{dep_name}"
                value = revision_fields(raw_value)
                add_node(dep_id, "checkout-dependency", name=str(dep_name))
                obs = observations.setdefault(dep_id, {
                    "configurations": [], "declared": {}, "actual": {},
                })
                if config not in obs["configurations"]:
                    obs["configurations"].append(config)
                obs["actual" if actual else "declared"][config] = value

    binding_rows: list[dict[str, Any]] = []
    if bindings_path:
        payload = load_json(bindings_path)
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise ValueError("Bindings file must be an object with schema_version: 1")
        rows = payload.get("bindings")
        if not isinstance(rows, list):
            raise ValueError("Bindings file must contain a bindings array")
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"bindings[{index}] must be an object")
            target = row.get("gn_target")
            dependency = row.get("checkout_dependency")
            evidence = row.get("evidence")
            if not all(isinstance(x, str) and x.strip() for x in (target, dependency, evidence)):
                raise ValueError(f"bindings[{index}] requires non-empty gn_target, checkout_dependency, and evidence")
            source_id, target_id = f"gn:{target}", f"checkout:{dependency}"
            if source_id not in nodes:
                raise ValueError(f"bindings[{index}] references unknown GN target: {target}")
            if target_id not in nodes:
                raise ValueError(f"bindings[{index}] references unknown checkout dependency: {dependency}")
            configs_for_binding = row.get("configurations", sorted(configs))
            if not isinstance(configs_for_binding, list) or not configs_for_binding:
                raise ValueError(f"bindings[{index}].configurations must be a non-empty array")
            unknown = sorted(set(configs_for_binding) - set(configs))
            if unknown:
                raise ValueError(f"bindings[{index}] names unknown configurations: {unknown}")
            for config in configs_for_binding:
                add_edge(source_id, target_id, "consumes-checkout-dependency",
                         config, evidence, binding_status="human-authored")
            binding_rows.append(row)

    disposition_map: dict[str, dict[str, Any]] = {}
    if dispositions_path:
        payload = load_json(dispositions_path)
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise ValueError("Disposition input must contain a records array")
        for row in payload["records"]:
            if isinstance(row, dict) and isinstance(row.get("id"), str):
                disposition_map[row["id"]] = row
        # Attach by explicit checkout dependency name/ID only; never fuzzy-match.
        for dep_id, node in nodes.items():
            if node["kind"] != "checkout-dependency":
                continue
            match = disposition_map.get(node.get("name", "")) or disposition_map.get(dep_id)
            if match:
                node["disposition_record"] = match.get("id")
                node["disposition"] = match.get("disposition")
                node["review_status"] = match.get("review_status")

    bound_checkout_ids = {
        edge["target"] for edge in edges.values()
        if edge["kind"] == "consumes-checkout-dependency"
    }
    checkout_ids = {
        node_id for node_id, node in nodes.items()
        if node["kind"] == "checkout-dependency"
    }
    unbound_checkout_dependencies = sorted(checkout_ids - bound_checkout_ids)
    edge_rows = list(edges.values())
    for row in edge_rows:
        row["configurations"].sort()
        row["evidence"].sort()
    for node_id, row in observations.items():
        nodes[node_id]["observed"] = row
    counts = Counter(node["kind"] for node in nodes.values())
    edge_counts = Counter(edge["kind"] for edge in edge_rows)
    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "configurations": sorted(configs),
        "node_count": len(nodes),
        "edge_count": len(edge_rows),
        "bound_checkout_dependency_count": len(bound_checkout_ids),
        "unbound_checkout_dependency_count": len(unbound_checkout_dependencies),
        "unbound_checkout_dependencies": unbound_checkout_dependencies,
        "node_counts_by_kind": dict(sorted(counts.items())),
        "edge_counts_by_kind": dict(sorted(edge_counts.items())),
        "nodes": sorted(nodes.values(), key=lambda row: row["id"]),
        "edges": sorted(edge_rows, key=lambda row: (row["source"], row["kind"], row["target"], row["configurations"])),
        "inputs": {
            "configuration_exports": {name: str(path) for name, path in sorted(configs.items())},
            "bindings_file": str(bindings_path.resolve()) if bindings_path else None,
            "dispositions_file": str(dispositions_path.resolve()) if dispositions_path else None,
        },
        "limitations": [
            "GN target edges and gclient checkout dependencies are separate namespaces; no automatic target-to-checkout relationship is inferred.",
            "GN-to-checkout consumption edges exist only when supplied in the human-authored bindings file with evidence.",
            "gclient dependency records may omit non-git/CIPD/hook/toolchain inputs; those require separate inventories.",
            "Generator input/output edges reflect only fields present in the GN generator export.",
            "This graph is limited to the supplied configurations and exports; missing exports are not interpreted as absent dependencies.",
            "Disposition data is attached only by exact dependency name or ID and is not validated by this tool.",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "dependency_graph.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Ruthenium Unified Dependency Graph", "",
        f"Generated: {report['generated_at']}", "",
        f"- Configurations: {', '.join(report['configurations'])}",
        f"- Nodes: **{report['node_count']}**",
        f"- Edges: **{report['edge_count']}**",
        f"- Checkout dependencies with explicit GN bindings: **{report['bound_checkout_dependency_count']}**",
        f"- Checkout dependencies without explicit GN bindings: **{report['unbound_checkout_dependency_count']}**", "",
        "## Node counts", "",
        "| Node kind | Count |", "|---|---:|",
    ]
    lines += [f"| {key} | {value} |" for key, value in report["node_counts_by_kind"].items()]
    lines += ["", "## Edge counts", "", "| Edge kind | Count |", "|---|---:|"]
    lines += [f"| {key} | {value} |" for key, value in report["edge_counts_by_kind"].items()]
    lines += ["", "## Checkout dependencies without explicit bindings", ""]
    if report["unbound_checkout_dependencies"]:
        lines += [f"- `{item}`" for item in report["unbound_checkout_dependencies"]]
    else:
        lines.append("Every observed checkout dependency has an explicit binding in the supplied register.")
    lines += ["", "## Review requirements", "",
              "- Add GN-to-checkout consumption relationships only with source evidence in a bindings JSON file.",
              "- Resolve unmatched checkout dependencies through DEPS, GN, CIPD, vendored-source, and generator investigations.",
              "- Do not interpret missing bindings as proof that a dependency is unused.",
              "- Do not treat an attached disposition as approved unless its review state explicitly says accepted.", "",
              "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines.append("")
    (output / "dependency_graph.md").write_text("\n".join(lines), encoding="utf-8")
    return report


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        export = root / "linux"
        export.mkdir()
        (export / "gn_target_graph.json").write_text(json.dumps({
            "//browser:app": {"type": "group", "deps": ["//content:browser"]},
            "//content:browser": {"type": "source_set", "deps": []},
        }), encoding="utf-8")
        (export / "gn_generation_targets.json").write_text(json.dumps([{
            "label": "//tools:gen", "inputs": ["//schema.idl"],
            "outputs": ["//out/generated.cc"],
        }]), encoding="utf-8")
        (export / "gclient_declared_revisions.json").write_text(json.dumps({
            "src/third_party/example": {"url": "https://example.invalid/repo", "rev": "abc"}
        }), encoding="utf-8")
        (export / "gclient_actual_revisions.json").write_text(json.dumps({
            "src/third_party/example": {"url": "https://example.invalid/repo", "rev": "abc"}
        }), encoding="utf-8")
        bindings = root / "bindings.json"
        bindings.write_text(json.dumps({"schema_version": 1, "bindings": [{
            "gn_target": "//content:browser",
            "checkout_dependency": "src/third_party/example",
            "configurations": ["linux"],
            "evidence": "reviewed BUILD.gn source_set dependency trace",
        }]}), encoding="utf-8")
        report = build(["linux=" + str(export)], root / "report", bindings)
        assert report["node_counts_by_kind"]["gn-target"] == 3
        assert report["node_counts_by_kind"]["checkout-dependency"] == 1
        assert report["edge_counts_by_kind"]["gn-dependency"] == 1
        assert report["edge_counts_by_kind"]["consumes-checkout-dependency"] == 1
        assert report["edge_counts_by_kind"]["generator-output"] == 1
        assert report["bound_checkout_dependency_count"] == 1
        assert report["unbound_checkout_dependency_count"] == 0
        assert (root / "report" / "dependency_graph.md").is_file()
    print("dependency graph self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", action="append", default=[], metavar="NAME=EXPORT_DIR")
    parser.add_argument("--bindings", type=Path, help="Optional evidence-backed GN-to-checkout bindings JSON")
    parser.add_argument("--dispositions", type=Path, help="Optional human-authored disposition register JSON")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-dependency-graph"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.config:
        parser.error("at least one --config NAME=EXPORT_DIR is required")
    report = build(args.config, args.output, args.bindings, args.dispositions)
    print(json.dumps({
        "configurations": report["configurations"],
        "node_count": report["node_count"],
        "edge_count": report["edge_count"],
        "node_counts_by_kind": report["node_counts_by_kind"],
        "edge_counts_by_kind": report["edge_counts_by_kind"],
        "output": str(args.output.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
