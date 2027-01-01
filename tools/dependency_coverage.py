#!/usr/bin/env python3
"""Audit evidence coverage for every checkout dependency in a unified graph.

Coverage is deliberately conservative: a field is only "provided" when it has
at least one non-empty evidence reference. It is "verified" only when a named
reviewer and review timestamp are supplied. The tool does not validate the
truth or legal sufficiency of referenced evidence.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DIMENSIONS = (
    "source_provenance",
    "revision",
    "license",
    "transitive_closure",
    "consumer_mapping",
    "disposition",
)
ALLOWED_STATES = {"provided", "verified", "missing"}


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load {path}: {exc}") from exc


def normalize_evidence(value: Any, where: str) -> dict[str, Any]:
    if value is None:
        return {"status": "missing", "references": []}
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be an object")
    state = value.get("status", "missing")
    if state not in ALLOWED_STATES:
        raise ValueError(f"{where}.status must be one of {sorted(ALLOWED_STATES)}")
    refs = value.get("references", [])
    if not isinstance(refs, list) or any(not isinstance(x, str) or not x.strip() for x in refs):
        raise ValueError(f"{where}.references must be an array of non-empty strings")
    refs = [x.strip() for x in refs]
    reviewer = value.get("reviewer")
    reviewed_at = value.get("reviewed_at")
    if state == "missing" and refs:
        raise ValueError(f"{where}: missing evidence cannot contain references")
    if state in {"provided", "verified"} and not refs:
        raise ValueError(f"{where}: {state} evidence requires at least one reference")
    if state == "verified" and not (
        isinstance(reviewer, str) and reviewer.strip()
        and isinstance(reviewed_at, str) and reviewed_at.strip()
    ):
        raise ValueError(f"{where}: verified evidence requires reviewer and reviewed_at")
    return {
        "status": state,
        "references": refs,
        "reviewer": reviewer if isinstance(reviewer, str) else None,
        "reviewed_at": reviewed_at if isinstance(reviewed_at, str) else None,
    }


def build(graph_path: Path, register_path: Path, output: Path) -> dict[str, Any]:
    graph = load_json(graph_path)
    register = load_json(register_path)
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list):
        raise ValueError("Graph input must contain a nodes array")
    if not isinstance(register, dict) or register.get("schema_version") != 1:
        raise ValueError("Evidence register must be an object with schema_version: 1")
    records = register.get("dependencies")
    if not isinstance(records, list):
        raise ValueError("Evidence register must contain a dependencies array")

    deps = {
        node.get("id"): node for node in graph["nodes"]
        if isinstance(node, dict) and node.get("kind") == "checkout-dependency"
        and isinstance(node.get("id"), str)
    }
    by_id: dict[str, dict[str, Any]] = {}
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"dependencies[{index}] must be an object")
        dep_id = record.get("dependency_id")
        if not isinstance(dep_id, str) or not dep_id.strip():
            raise ValueError(f"dependencies[{index}].dependency_id is required")
        if dep_id not in deps:
            raise ValueError(f"dependencies[{index}] references unknown graph dependency: {dep_id}")
        if dep_id in by_id:
            raise ValueError(f"Duplicate evidence record for {dep_id}")
        by_id[dep_id] = record

    rows = []
    for dep_id, node in sorted(deps.items()):
        record = by_id.get(dep_id, {})
        evidence = {
            dimension: normalize_evidence(record.get(dimension), f"{dep_id}.{dimension}")
            for dimension in DIMENSIONS
        }
        states = [item["status"] for item in evidence.values()]
        verified = sum(state == "verified" for state in states)
        provided = sum(state in {"provided", "verified"} for state in states)
        overall = "complete" if verified == len(DIMENSIONS) else (
            "partial" if provided else "missing"
        )
        rows.append({
            "dependency_id": dep_id,
            "name": node.get("name", dep_id.removeprefix("checkout:")),
            "coverage": overall,
            "verified_dimensions": verified,
            "provided_dimensions": provided,
            "total_dimensions": len(DIMENSIONS),
            "evidence": evidence,
        })

    counts = Counter(row["coverage"] for row in rows)
    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "graph_input": str(graph_path),
        "register_input": str(register_path),
        "dependency_count": len(rows),
        "coverage_counts": {key: counts.get(key, 0) for key in ("complete", "partial", "missing")},
        "dimensions": list(DIMENSIONS),
        "dependencies": rows,
        "limitations": [
            "Coverage states measure evidence references and review metadata, not factual correctness.",
            "A verified state means a reviewer attested to the evidence; this tool does not independently validate it.",
            "No dependency absent from the supplied graph is assessed.",
            "An omitted register record is reported as missing evidence for all dimensions.",
            "This report is not a legal opinion or a license-compatibility determination.",
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "dependency_coverage.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Ruthenium Dependency Evidence Coverage", "",
        f"Generated: {report['generated_at']}", "",
        f"- Dependencies assessed: **{report['dependency_count']}**",
        f"- Complete (all dimensions verified): **{counts.get('complete', 0)}**",
        f"- Partial (some evidence provided): **{counts.get('partial', 0)}**",
        f"- Missing (no evidence provided): **{counts.get('missing', 0)}**", "",
        "## Coverage dimensions", "",
        "| Dimension | Meaning |", "|---|---|",
        "| source_provenance | Origin, upstream identity, and provenance trail |",
        "| revision | Pinned revision/version and its evidence |",
        "| license | License text and applicable provenance evidence |",
        "| transitive_closure | Evidence for recursively included dependencies |",
        "| consumer_mapping | Evidence identifying actual consumers |",
        "| disposition | Reviewed keep/replace/rewrite/exclude decision |", "",
        "## Dependency results", "",
        "| Dependency | Overall | Verified | Provided |", "|---|---|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['name']}` | {row['coverage']} | "
            f"{row['verified_dimensions']}/{row['total_dimensions']} | "
            f"{row['provided_dimensions']}/{row['total_dimensions']} |"
        )
    lines += ["", "## Interpretation", "",
              "- `complete` requires all six dimensions to be marked `verified` with references, reviewer, and timestamp.",
              "- `partial` means at least one dimension has evidence marked `provided` or `verified`.",
              "- `missing` means no dimension has an evidence reference.",
              "- A reference is not proof of correctness; reviewers must inspect the cited material.", "",
              "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines.append("")
    (output / "dependency_coverage.md").write_text("\n".join(lines), encoding="utf-8")
    return report


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        graph = root / "graph.json"
        graph.write_text(json.dumps({"nodes": [
            {"id": "checkout:alpha", "kind": "checkout-dependency", "name": "alpha"},
            {"id": "checkout:beta", "kind": "checkout-dependency", "name": "beta"},
        ]}), encoding="utf-8")
        register = root / "evidence.json"
        register.write_text(json.dumps({"schema_version": 1, "dependencies": [{
            "dependency_id": "checkout:alpha",
            **{key: {"status": "verified", "references": [f"docs/{key}.md"],
                     "reviewer": "reviewer", "reviewed_at": "2027-01-01"}
               for key in DIMENSIONS},
        }, {
            "dependency_id": "checkout:beta",
            "revision": {"status": "provided", "references": ["audit/revisions.json"]},
        }]}), encoding="utf-8")
        report = build(graph, register, root / "out")
        assert report["coverage_counts"] == {"complete": 1, "partial": 1, "missing": 0}
        assert report["dependencies"][0]["coverage"] == "complete"
        assert report["dependencies"][1]["coverage"] == "partial"
        assert (root / "out" / "dependency_coverage.md").is_file()
        register.write_text(json.dumps({"schema_version": 1, "dependencies": [{
            "dependency_id": "checkout:alpha",
            "license": {"status": "verified", "references": ["LICENSE"]},
        }]}), encoding="utf-8")
        try:
            build(graph, register, root / "bad")
        except ValueError:
            pass
        else:
            raise AssertionError("verified evidence without reviewer must fail")
    print("dependency coverage self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path)
    parser.add_argument("--register", type=Path)
    parser.add_argument("--output", type=Path, default=Path("ruthenium-dependency-coverage"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.graph or not args.register:
        parser.error("--graph and --register are required unless --self-test is used")
    report = build(args.graph, args.register, args.output)
    print(json.dumps({
        "dependency_count": report["dependency_count"],
        "coverage_counts": report["coverage_counts"],
        "output": str(args.output.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
