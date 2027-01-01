#!/usr/bin/env python3
"""Inventory license, SPDX, and provenance signals without making legal conclusions."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {".git", ".repo", "out", "node_modules", "__pycache__", ".cache", ".venv"}
LICENSE_NAME = re.compile(
    r"^(?:licen[cs]e|copying|copyright|notice|third_party_licenses|"
    r"license\.md|license\.txt|copying\.third_party)(?:\..*)?$", re.I
)
MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "go.mod", "go.sum", "pom.xml",
    "build.gradle", "build.gradle.kts", "composer.json", "Gemfile",
    "Gemfile.lock", "requirements.txt", "METADATA", "OWNERS",
}
SPDX_LINE = re.compile(r"SPDX-License-Identifier:\s*([^\r\n*]+)", re.I)
COPYRIGHT_LINE = re.compile(r"Copyright\s*(?:\(c\)|©)?\s*(?:19|20)\d{2}", re.I)
URL = re.compile(r"https?://[^\s<>\]\[)\"']+")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_scopes(root: Path, scopes: list[str] | None) -> list[str]:
    if not scopes:
        return ["."]
    normalized = []
    for raw in scopes:
        if not raw or raw in (".", "./"):
            normalized.append(".")
            continue
        candidate = Path(raw)
        if candidate.is_absolute():
            raise ValueError(f"Scope must be repository-relative: {raw}")
        resolved = (root / candidate).resolve()
        try:
            rel = resolved.relative_to(root).as_posix()
        except ValueError as exc:
            raise ValueError(f"Scope escapes root: {raw}") from exc
        if not resolved.exists():
            raise ValueError(f"Scope does not exist: {raw}")
        normalized.append(rel)
    normalized = sorted(set(normalized))
    for index, first in enumerate(normalized):
        for second in normalized[index + 1:]:
            if first == "." or second == "." or first == second \
                    or second.startswith(first + "/") or first.startswith(second + "/"):
                raise ValueError(f"Overlapping scopes: {first!r} and {second!r}")
    return normalized


def walk_files(root: Path, scopes: list[str] | None = None):
    for scope in normalize_scopes(root, scopes):
        target = root if scope == "." else root / scope
        if target.is_file():
            if not target.is_symlink():
                yield target
            continue
        for current, dirs, names in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".venv"))
            base = Path(current)
            for name in sorted(names):
                path = base / name
                if path.is_symlink() or not path.is_file():
                    continue
                yield path


def scan(root: Path, scopes: list[str] | None = None) -> dict[str, Any]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Source root does not exist: {root}")
    normalized_scopes = normalize_scopes(root, scopes)
    license_files = []
    manifests = []
    spdx_files = []
    copyright_files = []
    unreadable = []
    for path in walk_files(root, normalized_scopes):
        rel = path.relative_to(root).as_posix()
        name = path.name
        is_license = bool(LICENSE_NAME.match(name))
        is_manifest = name in MANIFEST_NAMES
        try:
            size = path.stat().st_size
            digest = sha256_file(path) if is_license or is_manifest else None
            sample = path.read_bytes()[:1024 * 1024]
            text = sample.decode("utf-8", errors="replace")
        except OSError as exc:
            unreadable.append({"path": rel, "error": str(exc)})
            continue

        spdx = sorted(set(match.strip().rstrip("*/ ") for match in SPDX_LINE.findall(text)))
        copyright_hits = COPYRIGHT_LINE.findall(text)
        if is_license:
            license_files.append({
                "path": rel, "bytes": size, "sha256": digest,
                "spdx_identifiers": spdx, "urls": sorted(set(URL.findall(text)))[:100],
                "copyright_notice_detected": bool(copyright_hits),
            })
        if is_manifest:
            manifests.append({
                "path": rel, "bytes": size, "sha256": digest,
                "spdx_identifiers": spdx,
            })
        if spdx:
            spdx_files.append({"path": rel, "identifiers": spdx})
        if copyright_hits:
            copyright_files.append({"path": rel, "notice_count": len(copyright_hits)})

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "scopes": normalized_scopes,
        "counts": {
            "license_file_candidates": len(license_files),
            "dependency_manifest_candidates": len(manifests),
            "files_with_spdx_identifiers": len(spdx_files),
            "files_with_copyright_notices": len(copyright_files),
            "unreadable_files": len(unreadable),
        },
        "license_file_candidates": license_files,
        "dependency_manifest_candidates": manifests,
        "spdx_identifier_files": spdx_files,
        "copyright_notice_files": copyright_files,
        "unreadable_files": unreadable,
        "limitations": [
            "Filename matching is heuristic; relevant license texts may use other names and matched files may not be authoritative licenses.",
            "SPDX expressions are extracted as text only; this tool does not validate SPDX syntax or resolve license compatibility.",
            "Only the first 1 MiB of each file is inspected for SPDX and copyright text.",
            "Hashes identify the scanned bytes but do not establish origin, authorship, integrity, or legal status.",
            "Dependency manifests are candidates; transitive dependencies and vendored code require separate provenance resolution.",
            "No legal conclusion, license approval, or redistribution permission is inferred.",
            "Scoped runs cover only the supplied repository-relative scopes; unscanned paths are not proven absent.",
        ],
    }


def write_report(report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "license_provenance.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# License and Provenance Inventory", "",
        f"Generated: {report['generated_at']}", "",
        f"Source root: `{report['source_root']}`", "",
        "## Counts", "",
        "| Signal | Count |", "|---|---:|",
    ]
    for key, label in (
        ("license_file_candidates", "License-file candidates"),
        ("dependency_manifest_candidates", "Dependency manifest candidates"),
        ("files_with_spdx_identifiers", "Files with SPDX identifiers"),
        ("files_with_copyright_notices", "Files with copyright notices"),
        ("unreadable_files", "Unreadable files"),
    ):
        lines.append(f"| {label} | {report['counts'][key]} |")
    lines += ["", "## License-file candidates", "",
              "| Path | Bytes | SHA-256 | SPDX text |", "|---|---:|---|---|"]
    for row in report["license_file_candidates"]:
        lines.append(
            f"| `{row['path']}` | {row['bytes']} | `{row['sha256']}` | "
            f"{', '.join(row['spdx_identifiers']) or 'not detected'} |"
        )
    lines += ["", "## Dependency manifests", ""]
    lines += [f"- `{row['path']}` (SHA-256: `{row['sha256']}`)"
              for row in report["dependency_manifest_candidates"]]
    lines += ["", "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines.append("")
    (output / "license_provenance.md").write_text("\n".join(lines), encoding="utf-8")


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "LICENSE").write_text(
            "SPDX-License-Identifier: MIT\nCopyright (c) 2024 Example\n", encoding="utf-8")
        (root / "src").mkdir()
        (root / "src" / "main.rs").write_text(
            "// SPDX-License-Identifier: Apache-2.0 OR MIT\nfn main() {}\n", encoding="utf-8")
        (root / "Cargo.toml").write_text('[package]\nname = "fixture"\n', encoding="utf-8")
        report = scan(root)
        assert report["counts"]["license_file_candidates"] == 1
        assert report["counts"]["dependency_manifest_candidates"] == 1
        assert report["license_file_candidates"][0]["spdx_identifiers"] == ["MIT"]
        source_spdx = next(row for row in report["spdx_identifier_files"] if row["path"] == "src/main.rs")
        assert source_spdx["identifiers"] == ["Apache-2.0 OR MIT"]
        out = root / "report"
        write_report(report, out)
        assert (out / "license_provenance.json").is_file()
        assert (out / "license_provenance.md").is_file()
        scoped = scan(root, ["src"])
        assert scoped["scopes"] == ["src"]
        assert scoped["counts"]["license_file_candidates"] == 0
        assert scoped["spdx_identifier_files"][0]["path"] == "src/main.rs"
    print("license provenance self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Source checkout root")
    parser.add_argument("--scope", action="append",
                        help="Optional repository-relative directory/file scope; repeat for non-overlapping chunks")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-license-audit"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.root is None:
        parser.error("--root is required unless --self-test is used")
    report = scan(args.root, args.scope)
    write_report(report, args.output)
    print(json.dumps(report["counts"], indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
