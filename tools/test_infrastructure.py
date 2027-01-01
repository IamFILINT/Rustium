#!/usr/bin/env python3
"""Build a first-pass test infrastructure inventory from source paths and GN exports."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {".git", ".repo", "out", "node_modules", "__pycache__", ".cache"}
TEST_PATH = re.compile(
    r"(?:^|/)(?:test|tests|testing|unittests|browser_tests|web_tests|"
    r"layout_tests|fuzz|fuzzers|benchmark|benchmarks)(?:/|$)|"
    r"(?:_test|_tests|_unittest|_browsertest|_perftest)\.(?:cc|cpp|c|h|rs|py|js|mjs|ts)$",
    re.I,
)
HARNESS_NAMES = {
    "pytest.ini", "tox.ini", "pyproject.toml", "setup.cfg", "jest.config.js",
    "jest.config.ts", "vitest.config.ts", "karma.conf.js", "playwright.config.ts",
    "wdio.conf.js", "BUILD.gn", "CMakeLists.txt", "Cargo.toml", "package.json",
    "test_config.json", "test_suites.pyl", "PRESUBMIT.py",
}
DATA_HINT = re.compile(r"(?:^|/)(?:testdata|test_data|fixtures|golden|baselines|resources)(?:/|$)", re.I)


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc


def scan_paths(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    test_files: list[dict[str, Any]] = []
    harnesses: list[dict[str, Any]] = []
    data_candidates: list[dict[str, Any]] = []
    for current, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".venv"))
        base = Path(current)
        rel_dir = base.relative_to(root).as_posix()
        if rel_dir == ".":
            rel_dir = ""
        if rel_dir and DATA_HINT.search(rel_dir + "/"):
            data_candidates.append({"path": rel_dir, "kind": "directory-path heuristic"})
        for name in sorted(names):
            path = base / name
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if TEST_PATH.search(rel):
                test_files.append({"path": rel, "bytes": path.stat().st_size,
                                   "reason": "test path/name heuristic"})
            if name in HARNESS_NAMES or name.startswith(("pytest.", "jest.config.", "vitest.config.")):
                harnesses.append({"path": rel, "name": name})
            if DATA_HINT.search(rel):
                data_candidates.append({"path": rel, "kind": "data path/name heuristic"})
    return test_files, harnesses, data_candidates


def read_gn_targets(specs: list[str]) -> dict[str, list[dict[str, Any]]]:
    by_config: dict[str, list[dict[str, Any]]] = {}
    for spec in specs:
        if "=" not in spec:
            raise ValueError(f"Invalid GN export '{spec}'; expected NAME=EXPORT_DIR")
        name, raw = spec.split("=", 1)
        if not name or name in by_config:
            raise ValueError(f"Empty or duplicate configuration name: {name!r}")
        graph_path = Path(raw).expanduser().resolve() / "gn_target_graph.json"
        payload = read_json(graph_path)
        targets = payload.get("targets", payload) if isinstance(payload, dict) else None
        if not isinstance(targets, dict):
            raise ValueError(f"Unsupported GN graph structure: {graph_path}")
        rows = []
        for label, props in targets.items():
            if not isinstance(props, dict):
                continue
            target_type = str(props.get("type", ""))
            if props.get("testonly") is True or re.search(
                r"(?:test|unittest|browsertest|perftest|fuzzer|benchmark)",
                label, re.I
            ):
                rows.append({
                    "label": label,
                    "type": target_type,
                    "testonly": props.get("testonly"),
                    "toolchain": props.get("toolchain"),
                    "sources": props.get("sources", []),
                    "deps": props.get("deps", []),
                    "data_deps": props.get("data_deps", []),
                    "data": props.get("data", []),
                    "configuration": name,
                    "classification": "GN testonly" if props.get("testonly") is True
                                      else "GN label heuristic",
                })
        by_config[name] = rows
    return by_config


def build_report(root: Path, gn_specs: list[str]) -> dict[str, Any]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Source root does not exist: {root}")
    test_files, harnesses, data_candidates = scan_paths(root)
    gn = read_gn_targets(gn_specs)
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "gn_configurations": sorted(gn),
        "counts": {
            "path_test_candidates": len(test_files),
            "harness_config_candidates": len(harnesses),
            "test_data_path_candidates": len(data_candidates),
            "gn_test_targets_by_configuration": {
                name: len(rows) for name, rows in sorted(gn.items())
            },
        },
        "path_test_candidates": test_files,
        "harness_config_candidates": harnesses,
        "test_data_path_candidates": data_candidates,
        "gn_test_targets": gn,
        "limitations": [
            "Path/name matches are heuristic candidates and can include non-tests or miss tests.",
            "GN testonly and label heuristics do not prove a target is runnable or passing.",
            "Harness configuration files are identified by filename only; their semantics are not parsed.",
            "Test data candidates are path-based and are not automatically mapped to consuming test targets.",
            "This inventory does not execute tests, enumerate runtime dependencies, or validate platform coverage.",
        ],
    }


def write_report(report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "test_infrastructure.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Test Infrastructure Inventory", "",
        f"Generated: {report['generated_at']}", "",
        f"Source root: `{report['source_root']}`", "",
        "## Counts", "",
        "| Category | Count |", "|---|---:|",
        f"| Path/name test candidates | {report['counts']['path_test_candidates']} |",
        f"| Harness configuration candidates | {report['counts']['harness_config_candidates']} |",
        f"| Test-data path candidates | {report['counts']['test_data_path_candidates']} |",
        "",
        "## GN test targets", "",
    ]
    for config, rows in report["gn_test_targets"].items():
        lines += [f"### {config}", "", "| Target | Type | Classification |", "|---|---|---|"]
        lines += [f"| `{row['label']}` | {row['type'] or 'unknown'} | {row['classification']} |"
                  for row in rows]
        lines.append("")
    lines += ["## Harness candidates", ""]
    lines += [f"- `{row['path']}`" for row in report["harness_config_candidates"]]
    lines += ["", "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines.append("")
    (output / "test_infrastructure.md").write_text("\n".join(lines), encoding="utf-8")


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "base" / "unit_tests").mkdir(parents=True)
        (root / "base" / "unit_tests" / "sample_test.cc").write_text("int main(){}\n", encoding="utf-8")
        (root / "testing" / "fixtures").mkdir(parents=True)
        (root / "testing" / "fixtures" / "input.json").write_text("{}\n", encoding="utf-8")
        (root / "testing" / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        export = root / "gn"
        export.mkdir()
        graph = {
            "//base:unit_tests": {"type": "executable", "testonly": True,
                                  "sources": ["//base/unit_tests/sample_test.cc"]},
            "//base:core": {"type": "source_set", "testonly": False},
        }
        (export / "gn_target_graph.json").write_text(json.dumps(graph), encoding="utf-8")
        report = build_report(root, [f"linux={export}"])
        assert report["counts"]["path_test_candidates"] == 2
        assert report["counts"]["harness_config_candidates"] == 1
        assert report["counts"]["test_data_path_candidates"] >= 1
        assert report["gn_test_targets"]["linux"][0]["label"] == "//base:unit_tests"
        out = root / "report"
        write_report(report, out)
        assert (out / "test_infrastructure.json").is_file()
    print("test infrastructure self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Chromium source checkout root")
    parser.add_argument("--gn-export", action="append", default=[], metavar="NAME=EXPORT_DIR")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-test-audit"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.root is None:
        parser.error("--root is required unless --self-test is used")
    report = build_report(args.root, args.gn_export)
    write_report(report, args.output)
    print(json.dumps(report["counts"], indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
