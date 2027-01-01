#!/usr/bin/env python3
"""Compare GN and gclient audit exports across platform configurations.

Each configuration is a directory containing gn_target_graph.json and, optionally,
gclient_declared_revisions.json / gclient_actual_revisions.json. The tool compares
observed exports only; it never infers unobserved platform coverage.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def load_json(path: Path, required: bool = True) -> Any:
    if not path.is_file():
        if required:
            raise ValueError(f"Required export is missing: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read valid JSON from {path}: {exc}") from exc


def normalize_graph(payload: Any, source: Path) -> dict[str, dict[str, Any]]:
    targets = payload.get("targets", payload) if isinstance(payload, dict) else None
    if not isinstance(targets, dict):
        raise ValueError(f"Unsupported GN graph structure in {source}")
    normalized: dict[str, dict[str, Any]] = {}
    for label, props in targets.items():
        if isinstance(label, str) and isinstance(props, dict):
            normalized[label] = props
    return normalized


def normalize_revisions(payload: Any, source: Path) -> dict[str, dict[str, Any]]:
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError(f"Expected an object in {source}")
    result: dict[str, dict[str, Any]] = {}
    for name, value in payload.items():
        if isinstance(value, dict):
            result[str(name)] = value
        else:
            result[str(name)] = {"value": value}
    return result


def target_summary(props: dict[str, Any]) -> dict[str, Any]:
    fields = ("type", "toolchain", "script", "args", "inputs", "sources",
              "outputs", "deps", "public_deps", "data_deps", "testonly")
    return {key: props[key] for key in fields if key in props}


def compare_maps(configs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    names = sorted(configs)
    target_sets = {name: set(configs[name]["targets"]) for name in names}
    union = set().union(*target_sets.values()) if target_sets else set()
    intersection = set.intersection(*target_sets.values()) if target_sets else set()
    targets: dict[str, Any] = {}
    for label in sorted(union):
        present = [name for name in names if label in target_sets[name]]
        missing = [name for name in names if label not in target_sets[name]]
        summaries = {name: target_summary(configs[name]["targets"][label])
                     for name in present}
        distinct = {json.dumps(value, sort_keys=True, ensure_ascii=False)
                    for value in summaries.values()}
        targets[label] = {
            "present_in": present,
            "absent_from": missing,
            "properties_by_configuration": summaries,
            "properties_differ": len(distinct) > 1,
        }

    dep_names = sorted(set().union(*(
        set(configs[name]["declared_deps"]) for name in names
    ))) if names else []
    dependencies: dict[str, Any] = {}
    for dep in dep_names:
        present = [name for name in names if dep in configs[name]["declared_deps"]]
        values = {name: configs[name]["declared_deps"][dep] for name in present}
        revisions = {json.dumps(value, sort_keys=True, ensure_ascii=False)
                     for value in values.values()}
        dependencies[dep] = {
            "present_in": present,
            "absent_from": [name for name in names if name not in present],
            "declared_values_by_configuration": values,
            "declared_values_differ": len(revisions) > 1,
        }

    gen_sets = {name: set(configs[name]["generators"]) for name in names}
    gen_union = set().union(*gen_sets.values()) if gen_sets else set()
    generators = {
        label: {
            "present_in": [name for name in names if label in gen_sets[name]],
            "absent_from": [name for name in names if label not in gen_sets[name]],
        }
        for label in sorted(gen_union)
    }
    return {
        "configurations": names,
        "target_counts": {name: len(target_sets[name]) for name in names},
        "targets_common_to_all": sorted(intersection),
        "targets": targets,
        "generator_counts": {name: len(gen_sets[name]) for name in names},
        "generators": generators,
        "declared_dependency_counts": {
            name: len(configs[name]["declared_deps"]) for name in names
        },
        "declared_dependencies": dependencies,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Platform Matrix Report", "",
        f"Generated: {report['generated_at']}", "",
        "> This report compares only the supplied exports. It does not establish",
        "> complete Chromium platform coverage or buildability.", "",
        "## Configurations", "",
        "| Configuration | GN targets | Generator targets | Declared dependencies |",
        "|---|---:|---:|---:|",
    ]
    for name in report["configurations"]:
        lines.append(
            f"| {name} | {report['target_counts'][name]} | "
            f"{report['generator_counts'][name]} | "
            f"{report['declared_dependency_counts'][name]} |"
        )
    lines += ["", f"Targets common to all supplied configurations: **{len(report['targets_common_to_all'])}**.", "",
              "## Target differences", "",
              "| Target label | Present in | Absent from | Properties differ |",
              "|---|---|---|---|"]
    for label, row in report["targets"].items():
        if row["absent_from"] or row["properties_differ"]:
            lines.append(
                f"| `{label}` | {', '.join(row['present_in']) or '—'} | "
                f"{', '.join(row['absent_from']) or '—'} | "
                f"{'yes' if row['properties_differ'] else 'no'} |"
            )
    lines += ["", "## Generator target presence", "",
              "| Generator target | Present in | Absent from |", "|---|---|---|"]
    for label, row in report["generators"].items():
        if row["absent_from"]:
            lines.append(f"| `{label}` | {', '.join(row['present_in'])} | {', '.join(row['absent_from'])} |")
    lines += ["", "## Declared dependency differences", "",
              "| Dependency | Present in | Absent from | Revision/config differs |",
              "|---|---|---|---|"]
    for dep, row in report["declared_dependencies"].items():
        if row["absent_from"] or row["declared_values_differ"]:
            lines.append(
                f"| `{dep}` | {', '.join(row['present_in']) or '—'} | "
                f"{', '.join(row['absent_from']) or '—'} | "
                f"{'yes' if row['declared_values_differ'] else 'no'} |"
            )
    lines += ["", "## Interpretation limits", "",
              "- A missing target means it was absent from that exported GN configuration, not necessarily unsupported by the platform.",
              "- Dependency comparison uses declared gclient revision objects; actual checkout revisions are preserved in inputs but not conflated with declarations.",
              "- Generator comparison is target-label presence only; detailed action properties remain available in the source GN exports.",
              "- Platform completeness requires a separately maintained configuration plan and successful exports for every required OS/CPU/toolchain/feature combination.",
              ""]
    return "\n".join(lines)


def analyze(specs: list[str], output: Path) -> dict[str, Any]:
    configs: dict[str, dict[str, Any]] = {}
    for spec in specs:
        if "=" not in spec:
            raise ValueError(f"Invalid configuration '{spec}'; expected NAME=EXPORT_DIR")
        name, raw_dir = spec.split("=", 1)
        if not name or name in configs:
            raise ValueError(f"Configuration name is empty or duplicated: {name!r}")
        directory = Path(raw_dir).expanduser().resolve()
        graph_path = directory / "gn_target_graph.json"
        targets = normalize_graph(load_json(graph_path), graph_path)
        gen_path = directory / "gn_generation_targets.json"
        gen_payload = load_json(gen_path, required=False)
        generators = set()
        if isinstance(gen_payload, list):
            generators = {row["label"] for row in gen_payload
                          if isinstance(row, dict) and isinstance(row.get("label"), str)}
        declared_path = directory / "gclient_declared_revisions.json"
        actual_path = directory / "gclient_actual_revisions.json"
        declared = normalize_revisions(load_json(declared_path, False), declared_path)
        actual = normalize_revisions(load_json(actual_path, False), actual_path)
        configs[name] = {
            "directory": str(directory), "targets": targets, "generators": generators,
            "declared_deps": declared, "actual_deps": actual,
            "has_declared_deps": declared_path.is_file(),
            "has_actual_deps": actual_path.is_file(),
        }
    if len(configs) < 2:
        raise ValueError("At least two configurations are required for a platform comparison")
    comparison = compare_maps(configs)
    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "configurations": comparison["configurations"],
        "inputs": {name: {key: configs[name][key] for key in
                          ("directory", "has_declared_deps", "has_actual_deps")}
                   for name in sorted(configs)},
        **comparison,
        "limitations": [
            "Only supplied exports are compared; no platform coverage is inferred.",
            "GN target presence is not evidence of successful compilation or runtime support.",
            "gclient declarations are compared separately from actual checked-out revisions.",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "platform_matrix.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "platform_matrix.md").write_text(render_markdown(report), encoding="utf-8")
    return report


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for name, labels, deps in (
            ("linux", ["//:base", "//:linux_only"], {"src": {"rev": "aaa"}}),
            ("mac", ["//:base", "//:mac_only"], {"src": {"rev": "bbb"}}),
        ):
            folder = root / name
            folder.mkdir()
            graph = {label: {"type": "group", "deps": []} for label in labels}
            graph["//:base"]["testonly"] = True
            (folder / "gn_target_graph.json").write_text(json.dumps(graph), encoding="utf-8")
            (folder / "gn_generation_targets.json").write_text(
                json.dumps([{"label": "//:gen", "script": "//gen.py"}]), encoding="utf-8")
            (folder / "gclient_declared_revisions.json").write_text(
                json.dumps(deps), encoding="utf-8")
        report = analyze([f"linux={root / 'linux'}", f"mac={root / 'mac'}"], root / "out")
        assert report["target_counts"] == {"linux": 2, "mac": 2}
        assert report["targets_common_to_all"] == ["//:base"]
        assert report["targets"]["//:linux_only"]["absent_from"] == ["mac"]
        assert report["declared_dependencies"]["src"]["declared_values_differ"]
        assert report["generators"]["//:gen"]["present_in"] == ["linux", "mac"]
        assert (root / "out" / "platform_matrix.md").is_file()
    print("platform matrix self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", action="append", default=[], metavar="NAME=EXPORT_DIR",
                        help="Configuration export directory; repeat at least twice")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-platform-matrix"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if len(args.config) < 2:
        parser.error("at least two --config NAME=EXPORT_DIR arguments are required")
    report = analyze(args.config, args.output)
    print(json.dumps({
        "configurations": report["configurations"],
        "target_counts": report["target_counts"],
        "targets_common_to_all": len(report["targets_common_to_all"]),
        "output": str(args.output.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
