#!/usr/bin/env python3
"""First-pass Chromium source-tree inventory for Ruthenium M0.

This is deliberately a filesystem/metadata scanner. It does not evaluate GN,
resolve gclient DEPS conditions, or certify license compliance.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {
    ".git", ".repo", "out", "node_modules", "__pycache__", ".cache",
}
SOURCE_EXTENSIONS = {
    ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx",
    ".m", ".mm", ".rs", ".asm", ".s", ".S", ".java", ".kt",
    ".js", ".mjs", ".ts", ".tsx", ".jsx", ".py", ".go", ".gn",
    ".gni", ".mojom", ".proto", ".idl", ".json", ".xml", ".html",
    ".css", ".swift", ".rc", ".cmake", ".sh",
}
PLATFORM_PATTERNS = {
    "windows": re.compile(r"(?:IS_WIN|BUILDFLAG\(IS_WIN\)|_WIN32|win/)", re.I),
    "macos": re.compile(r"(?:IS_MAC|BUILDFLAG\(IS_MAC\)|__APPLE__|mac/)", re.I),
    "linux": re.compile(r"(?:IS_LINUX|BUILDFLAG\(IS_LINUX\)|__linux__|linux/)", re.I),
    "android": re.compile(r"(?:IS_ANDROID|BUILDFLAG\(IS_ANDROID\)|__ANDROID__|android/)", re.I),
    "ios": re.compile(r"(?:IS_IOS|BUILDFLAG\(IS_IOS\)|ios/)", re.I),
    "chromeos": re.compile(r"(?:IS_CHROMEOS|BUILDFLAG\(IS_CHROMEOS\)|chromeos/)", re.I),
}
GENERATED_HINTS = re.compile(
    r"(?:generated|gen/|\.generated\.|\.pb\.(?:h|cc|rs)$|"
    r"\.mojom\-(?:blink|shared|lite)\.|grit/|\.grd$|\.grdp$)",
    re.I,
)
TEST_HINTS = re.compile(
    r"(?:^|/)(?:test|tests|testing|unittests|browser_tests|web_tests|"
    r"layout_tests|fuzz|fuzzer|benchmark|benchmarks)(?:/|$)|"
    r"(?:_test|_unittest|_browsertest|_perftest)\.(?:cc|cpp|h|rs|py)$",
    re.I,
)
LICENSE_NAMES = {
    "LICENSE", "LICENSE.txt", "COPYING", "COPYING.txt", "NOTICE",
    "NOTICE.txt", "PATENTS", "AUTHORS",
}
DEPS_URL_RE = re.compile(
    r"""['"]?(?P<name>[A-Za-z0-9_./+-]+)['"]?\s*:\s*['"](?P<url>(?:https?|ssh|git)://[^'"]+)['"]"""
)


def git_value(root: Path, *args: str) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL,
            text=True, timeout=10,
        ).strip()
    except Exception:
        return None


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
                try:
                    if path.is_symlink() or not path.is_file():
                        continue
                    yield path
                except OSError:
                    continue


def scan(root: Path, scopes: list[str] | None = None) -> dict[str, Any]:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    normalized_scopes = normalize_scopes(root, scopes)

    ext_counts: Counter[str] = Counter()
    lang_counts: Counter[str] = Counter()
    source_rows: list[dict[str, Any]] = []
    deps_rows: list[dict[str, str]] = []
    generated_rows: list[dict[str, str]] = []
    platform_rows: list[dict[str, Any]] = []
    test_rows: list[dict[str, str]] = []
    license_rows: list[dict[str, str]] = []
    total_bytes = 0
    file_count = 0
    read_errors: list[str] = []

    for path in walk_files(root, normalized_scopes):
        rel = path.relative_to(root).as_posix()
        suffix = path.suffix.lower()
        try:
            size = path.stat().st_size
        except OSError:
            continue
        file_count += 1
        total_bytes += size
        if suffix in SOURCE_EXTENSIONS:
            ext_counts[suffix or "[none]"] += 1
            lang_counts[suffix or "[none]"] += 1
            source_rows.append({"path": rel, "extension": suffix, "bytes": size})

        if path.name == "DEPS":
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")
                for match in DEPS_URL_RE.finditer(raw):
                    deps_rows.append({
                        "file": rel,
                        "key": match.group("name"),
                        "url": match.group("url"),
                    })
            except OSError as exc:
                read_errors.append(f"{rel}: {exc}")

        if GENERATED_HINTS.search(rel):
            generated_rows.append({"path": rel, "reason": "path/name heuristic"})

        if TEST_HINTS.search(rel):
            test_rows.append({"path": rel, "reason": "path/name heuristic"})

        if path.name in LICENSE_NAMES or path.name.startswith(("LICENSE-", "NOTICE-")):
            license_rows.append({"path": rel, "filename": path.name})

        if suffix in {".gn", ".gni", ".cc", ".cpp", ".h", ".c", ".mm", ".m", ".rs"}:
            try:
                sample = path.read_text(encoding="utf-8", errors="replace")[:1_000_000]
                matches = [name for name, pattern in PLATFORM_PATTERNS.items()
                           if pattern.search(sample)]
                if matches:
                    platform_rows.append({"path": rel, "markers": matches})
            except OSError as exc:
                read_errors.append(f"{rel}: {exc}")

    revision = git_value(root, "rev-parse", "HEAD")
    remote = git_value(root, "config", "--get", "remote.origin.url")
    branch = git_value(root, "branch", "--show-current")

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "scopes": normalized_scopes,
        "git": {"revision": revision, "branch": branch, "origin": remote},
        "coverage": {
            "files_seen": file_count,
            "total_bytes": total_bytes,
            "source_like_files": len(source_rows),
            "deps_url_matches": len(deps_rows),
            "generated_candidates": len(generated_rows),
            "test_candidates": len(test_rows),
            "license_candidates": len(license_rows),
            "read_errors": read_errors,
            "excluded_directory_names": sorted(EXCLUDED_DIRS),
        },
        "extension_counts": dict(sorted(ext_counts.items())),
        "source_inventory": source_rows,
        "dependency_manifest": deps_rows,
        "generated_code_candidates": generated_rows,
        "platform_markers": platform_rows,
        "test_inventory": test_rows,
        "license_candidates": license_rows,
        "limitations": [
            "DEPS URLs are regex matches only; conditions, vars, hooks, recursion, and revisions are not resolved.",
            "GN target graphs are not evaluated; BUILD.gn and .gni text is not a dependency graph.",
            "Generated-code and test classification uses path/name heuristics and may contain false positives and false negatives.",
            "Platform markers are textual hints, not proof that a target builds on a platform.",
            "License filenames are candidates only; no legal conclusion or license compatibility determination is made.",
            "A checkout is complete only if its gclient sync completed successfully; this tool cannot prove checkout completeness.",
            "Scoped runs cover only the supplied repository-relative scopes; unscanned paths are not proven absent.",
        ],
    }


def write_outputs(data: dict[str, Any], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    mappings = {
        "source_inventory.json": data["source_inventory"],
        "dependency_manifest.json": data["dependency_manifest"],
        "generated_code_candidates.json": data["generated_code_candidates"],
        "platform_markers.json": data["platform_markers"],
        "test_inventory.json": data["test_inventory"],
        "license_candidates.json": data["license_candidates"],
    }
    for filename, value in mappings.items():
        (out / filename).write_text(
            json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    (out / "audit_summary.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    counts = "\n".join(
        f"| `{ext}` | {count:,} |"
        for ext, count in data["extension_counts"].items()
    ) or "| — | 0 |"
    coverage = data["coverage"]
    summary = f"""# Ruthenium First-Pass Inventory

- Generated: {data['generated_at']}
- Root: `{data['root']}`
- Git revision: `{data['git']['revision'] or 'unavailable'}`
- Git branch: `{data['git']['branch'] or 'unavailable'}`
- Origin: `{data['git']['origin'] or 'unavailable'}`

## Coverage

| Metric | Count |
|---|---:|
| Files seen | {coverage['files_seen']:,} |
| Total bytes | {coverage['total_bytes']:,} |
| Source-like files | {coverage['source_like_files']:,} |
| DEPS URL regex matches | {coverage['deps_url_matches']:,} |
| Generated-code candidates | {coverage['generated_candidates']:,} |
| Test candidates | {coverage['test_candidates']:,} |
| License candidates | {coverage['license_candidates']:,} |
| Read errors | {len(coverage['read_errors']):,} |

## Extension counts

| Extension | Files |
|---|---:|
{counts}

## Limitations

""" + "\n".join(f"- {item}" for item in data["limitations"]) + "\n"
    (out / "audit_summary.md").write_text(summary, encoding="utf-8")


def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "base").mkdir()
        (root / "base" / "sample.cc").write_text("// BUILDFLAG(IS_WIN)\n", encoding="utf-8")
        (root / "base" / "DEPS").write_text(
            "deps = { 'src/example': 'https://example.invalid/repo.git' }\n",
            encoding="utf-8",
        )
        (root / "testing").mkdir()
        (root / "testing" / "sample_test.py").write_text("assert True\n", encoding="utf-8")
        (root / "third_party").mkdir()
        (root / "third_party" / "LICENSE").write_text("placeholder\n", encoding="utf-8")
        result = scan(root)
        assert result["coverage"]["files_seen"] == 4, result["coverage"]
        assert result["coverage"]["source_like_files"] == 2, result["coverage"]
        assert result["dependency_manifest"][0]["url"] == "https://example.invalid/repo.git"
        assert result["platform_markers"][0]["markers"] == ["windows"]
        assert result["coverage"]["test_candidates"] == 1
        assert result["coverage"]["license_candidates"] == 1
        scoped = scan(root, ["base"])
        assert scoped["scopes"] == ["base"]
        assert scoped["coverage"]["files_seen"] == 2
        assert all(row["path"].startswith("base/") for row in scoped["source_inventory"])
        for invalid in (["../escape"], ["base", "base/sample.cc"], ["." , "base"]):
            try:
                scan(root, invalid)
            except ValueError:
                pass
            else:
                raise AssertionError(f"invalid scopes accepted: {invalid}")
    print("inventory self-test: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Root of a completed Chromium checkout")
    parser.add_argument("--scope", action="append",
                        help="Optional repository-relative directory/file scope; repeat for non-overlapping chunks")
    parser.add_argument("--out", type=Path, default=Path("ruthenium-audit"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0
    if args.root is None:
        parser.error("--root is required unless --self-test is used")

    data = scan(args.root, args.scope)
    write_outputs(data, args.out)
    print(f"Inventory written to {args.out.resolve()}")
    print(json.dumps(data["coverage"], indent=2))
    return 0 if not data["coverage"]["read_errors"] else 2


if __name__ == "__main__":
    sys.exit(main())
