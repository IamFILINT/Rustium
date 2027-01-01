#!/usr/bin/env python3
"""Validate human-reviewed native dependency disposition records and emit reports."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DISPOSITIONS = {"keep-rust", "replace", "rewrite", "exclude", "pending"}
REVIEW_STATES = {"proposed", "accepted", "rejected", "deferred"}
REQUIRED_BASE = {
    "id", "name", "source", "version_or_revision", "ecosystem",
    "native_language", "scope", "platforms", "license_evidence",
    "transitive_dependencies", "disposition", "rationale", "evidence",
    "review_status",
}
SOURCE_KINDS = {"DEPS", "GN", "CIPD", "vendored", "Cargo", "other"}


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_record(record: Any, index: int) -> list[str]:
    errors: list[str] = []
    prefix = f"records[{index}]"
    if not isinstance(record, dict):
        return [f"{prefix}: must be an object"]
    missing = sorted(REQUIRED_BASE - record.keys())
    if missing:
        errors.append(f"{prefix}: missing required fields: {', '.join(missing)}")
        return errors

    for key in ("id", "name", "version_or_revision", "ecosystem", "native_language",
                "rationale", "review_status"):
        if not nonempty(record.get(key)):
            errors.append(f"{prefix}.{key}: must be a non-empty string")

    if not isinstance(record["source"], dict):
        errors.append(f"{prefix}.source: must be an object")
    else:
        if record["source"].get("kind") not in SOURCE_KINDS:
            errors.append(f"{prefix}.source.kind: must be one of {', '.join(sorted(SOURCE_KINDS))}")
        if not nonempty(record["source"].get("reference")):
            errors.append(f"{prefix}.source.reference: must identify the source location or URL")

    if not isinstance(record["scope"], str) or not record["scope"].strip():
        errors.append(f"{prefix}.scope: must describe the dependency's role")
    if not isinstance(record["platforms"], list) or not record["platforms"] or not all(nonempty(x) for x in record["platforms"]):
        errors.append(f"{prefix}.platforms: must be a non-empty array of platform/configuration strings")
    if not isinstance(record["license_evidence"], list) or not all(nonempty(x) for x in record["license_evidence"]):
        errors.append(f"{prefix}.license_evidence: must be an array of evidence references (empty is allowed only when unknown is documented)")
    if not isinstance(record["transitive_dependencies"], list) or not all(nonempty(x) for x in record["transitive_dependencies"]):
        errors.append(f"{prefix}.transitive_dependencies: must be an array of dependency IDs/names")
    if not isinstance(record["evidence"], list) or not record["evidence"]:
        errors.append(f"{prefix}.evidence: must contain at least one evidence reference")
    elif not all(nonempty(x) for x in record["evidence"]):
        errors.append(f"{prefix}.evidence: entries must be non-empty strings")

    disposition = record.get("disposition")
    if disposition not in DISPOSITIONS:
        errors.append(f"{prefix}.disposition: must be one of {', '.join(sorted(DISPOSITIONS))}")
    status = record.get("review_status")
    if status not in REVIEW_STATES:
        errors.append(f"{prefix}.review_status: must be one of {', '.join(sorted(REVIEW_STATES))}")

    if disposition == "replace" and not nonempty(record.get("replacement")):
        errors.append(f"{prefix}.replacement: required for replace disposition")
    if disposition == "rewrite" and not nonempty(record.get("target_owner")):
        errors.append(f"{prefix}.target_owner: required for rewrite disposition")
    if disposition == "exclude" and not nonempty(record.get("impact_assessment")):
        errors.append(f"{prefix}.impact_assessment: required for exclude disposition")
    if disposition == "keep-rust":
        if record.get("native_language", "").lower() != "rust":
            errors.append(f"{prefix}.native_language: keep-rust requires native_language='Rust'")
        if not record.get("license_evidence"):
            errors.append(f"{prefix}.license_evidence: keep-rust requires license/provenance evidence")

    if status == "accepted":
        for key in ("reviewer", "reviewed_at"):
            if not nonempty(record.get(key)):
                errors.append(f"{prefix}.{key}: required for accepted review status")
        if disposition == "pending":
            errors.append(f"{prefix}: pending disposition cannot have accepted review status")
    if status == "deferred" and disposition != "pending":
        errors.append(f"{prefix}: deferred review must use pending disposition")

    return errors


def build_report(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Input must be an object with schema_version: 1")
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("Input 'records' must be an array")
    errors: list[str] = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        errors.extend(validate_record(record, index))
        if isinstance(record, dict) and nonempty(record.get("id")):
            if record["id"] in seen:
                errors.append(f"records[{index}].id: duplicate ID {record['id']!r}")
            seen.add(record["id"])
    if errors:
        raise ValueError("Invalid disposition register:\n- " + "\n- ".join(errors))

    disposition_counts = Counter(row["disposition"] for row in records)
    review_counts = Counter(row["review_status"] for row in records)
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "counts_by_disposition": dict(sorted(disposition_counts.items())),
        "counts_by_review_status": dict(sorted(review_counts.items())),
        "accepted_decisions": sum(row["review_status"] == "accepted" for row in records),
        "records": records,
        "limitations": [
            "This validator checks record completeness and consistency; it does not discover dependencies.",
            "Disposition values are human decisions, not recommendations produced by this tool.",
            "Accepted status requires an explicitly named reviewer and review timestamp.",
            "License evidence references are not legal conclusions or compatibility approvals.",
            "A record is only as complete as the dependency and transitive-closure evidence supplied by auditors.",
        ],
    }


def write_report(report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "dependency_disposition.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Native Dependency Disposition Register", "",
        f"Generated: {report['generated_at']}", "",
        f"Records: **{report['record_count']}**",
        f"Accepted human decisions: **{report['accepted_decisions']}**", "",
        "## Disposition counts", "",
        "| Disposition | Count |", "|---|---:|",
    ]
    lines += [f"| {key} | {value} |" for key, value in report["counts_by_disposition"].items()]
    lines += ["", "## Records", ""]
    if not report["records"]:
        lines.append("No dependency records have been entered yet.")
    for row in report["records"]:
        lines += [
            f"### {row['id']} — {row['name']}", "",
            f"- **Disposition:** {row['disposition']}",
            f"- **Review:** {row['review_status']}",
            f"- **Source:** {row['source']['kind']} — {row['source']['reference']}",
            f"- **Version/revision:** {row['version_or_revision']}",
            f"- **Native language:** {row['native_language']}",
            f"- **Platforms:** {', '.join(row['platforms'])}",
            f"- **Scope:** {row['scope']}",
            f"- **Rationale:** {row['rationale']}",
            f"- **Evidence:** {', '.join(row['evidence'])}",
        ]
        if row.get("reviewer"):
            lines.append(f"- **Reviewer:** {row['reviewer']} ({row.get('reviewed_at', 'date not supplied')})")
        lines.append("")
    lines += ["## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines.append("")
    (output / "dependency_disposition.md").write_text("\n".join(lines), encoding="utf-8")


def self_test() -> None:
    import tempfile
    valid = {
        "id": "dep-rustls", "name": "rustls", "source": {"kind": "Cargo", "reference": "Cargo.lock"},
        "version_or_revision": "0.23.x", "ecosystem": "Rust crate", "native_language": "Rust",
        "scope": "TLS implementation", "platforms": ["linux-x64"],
        "license_evidence": ["docs/license-provenance/rustls"], "transitive_dependencies": [],
        "disposition": "keep-rust", "rationale": "Rust-native candidate; complete security and license review remains tracked.",
        "evidence": ["Cargo.lock entry", "upstream repository"], "review_status": "proposed",
    }
    report = build_report({"schema_version": 1, "records": [valid]})
    assert report["record_count"] == 1
    assert report["accepted_decisions"] == 0
    bad = dict(valid, id="dep-bad", disposition="replace")
    try:
        build_report({"schema_version": 1, "records": [bad]})
    except ValueError as exc:
        assert "replacement" in str(exc)
    else:
        raise AssertionError("replace without replacement must fail")
    accepted = dict(valid, review_status="accepted", reviewer="Reviewer", reviewed_at="2027-01-01")
    assert build_report({"schema_version": 1, "records": [accepted]})["accepted_decisions"] == 1
    with tempfile.TemporaryDirectory() as temp:
        write_report(report, Path(temp))
        assert (Path(temp) / "dependency_disposition.json").is_file()
        assert (Path(temp) / "dependency_disposition.md").is_file()
    print("dependency disposition self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Human-authored disposition register JSON")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-dependency-disposition"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.input is None:
        parser.error("--input is required unless --self-test is used")
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    report = build_report(payload)
    write_report(report, args.output)
    print(json.dumps({
        "record_count": report["record_count"],
        "counts_by_disposition": report["counts_by_disposition"],
        "counts_by_review_status": report["counts_by_review_status"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
