#!/usr/bin/env python3
"""Audit the effective Chromium dependency closure through depot_tools gclient.

DEPS files are Python programs with gclient-specific evaluation semantics.
This tool deliberately delegates evaluation to gclient instead of executing
DEPS files itself or attempting to recreate gclient's resolver.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {".git", ".repo", "out", "node_modules", "__pycache__", ".cache"}

def run_gclient(gclient: str, root: Path, extra: list[str], timeout: int) -> dict[str, Any]:
    command = [gclient, "revinfo", *extra, "--output-json", "-"]
    try:
        result = subprocess.run(command, cwd=root, check=True, capture_output=True,
                                text=True, encoding="utf-8", errors="replace",
                                timeout=timeout)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"gclient failed ({exc.returncode}): {' '.join(command)}\n{detail}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"gclient timed out after {timeout}s: {' '.join(command)}") from exc
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("gclient revinfo did not emit valid JSON on stdout") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Unexpected gclient revinfo JSON type: {type(data).__name__}")
    return {"command": command, "data": data, "stderr": result.stderr}

def inventory_deps_files(root: Path) -> list[dict[str, Any]]:
    rows = []
    for current, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".venv"))
        base = Path(current)
        for name in sorted(names):
            if name != "DEPS" and name != ".gclient":
                continue
            path = base / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            rows.append({
                "path": path.relative_to(root).as_posix(),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
    return rows

def audit(root: Path, output: Path, gclient: str, timeout: int,
          include_all_os: bool) -> dict[str, Any]:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Checkout root does not exist: {root}")
    if not (root / ".gclient").is_file():
        raise ValueError(f"No .gclient file found at checkout root: {root}")

    declared = run_gclient(gclient, root, [], timeout)
    actual = run_gclient(gclient, root, ["--actual"], timeout)
    all_os = None
    if include_all_os:
        all_os = run_gclient(gclient, root, ["--deps", "all"], timeout)

    deps_files = inventory_deps_files(root)
    output.mkdir(parents=True, exist_ok=True)
    payloads = {
        "gclient_declared_revisions.json": declared["data"],
        "gclient_actual_revisions.json": actual["data"],
        "deps_files.json": deps_files,
    }
    if all_os is not None:
        payloads["gclient_all_os_declared_revisions.json"] = all_os["data"]
    for filename, payload in payloads.items():
        (output / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    metadata = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "checkout_root": str(root),
        "gclient_executable": shutil.which(gclient) or gclient,
        "declared_dependency_count": len(declared["data"]),
        "actual_dependency_count": len(actual["data"]),
        "deps_file_count": len(deps_files),
        "all_os_pass_requested": include_all_os,
        "all_os_declared_dependency_count": len(all_os["data"]) if all_os else None,
        "commands": {
            "declared": declared["command"],
            "actual": actual["command"],
            "all_os_declared": all_os["command"] if all_os else None,
        },
        "limitations": [
            "The effective dependency set depends on the .gclient target OS/CPU configuration.",
            "The optional --deps all pass expands declared OS-specific dependencies; it does not prove those dependencies are checked out or buildable.",
            "gclient revinfo reports dependency URLs and revisions, not a complete semantic record of every DEPS condition, hook, or generator.",
            "DEPS file hashes identify the exact files reviewed but do not constitute a hook security or license review.",
            "Non-git dependency types and dependencies suppressed by custom_deps or platform conditions require separate disposition review.",
            "The tool does not run gclient sync and does not modify the checkout."
        ],
    }
    (output / "deps_audit_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return metadata

def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        checkout = root / "checkout"
        checkout.mkdir()
        (checkout / ".gclient").write_text("solutions = []\n", encoding="utf-8")
        (checkout / "DEPS").write_text("deps = {}\n", encoding="utf-8")
        nested = checkout / "third_party" / "sample"
        nested.mkdir(parents=True)
        (nested / "DEPS").write_text("deps = {}\n", encoding="utf-8")
        fake = root / "fake_gclient.py"
        fake.write_text(
            "import json, sys\n"
            "a=sys.argv[1:]\n"
            "actual='--actual' in a\n"
            "all_os='all' in a\n"
            "data={'src': {'url':'https://example.invalid/chromium', 'rev':'abc123'}}\n"
            "if actual: data['src']['rev']='def456'\n"
            "if all_os: data['android']={'url':'https://example.invalid/android', 'rev':'789abc'}\n"
            "print(json.dumps(data))\n", encoding="utf-8")
        shim = root / "gclient"
        shim.write_text(
            "#!" + sys.executable + "\nimport runpy\nrunpy.run_path(" + repr(str(fake)) + ", run_name='__main__')\n",
            encoding="utf-8")
        shim.chmod(0o755)
        output = root / "audit"
        result = audit(checkout, output, str(shim), 10, True)
        assert result["declared_dependency_count"] == 1
        assert result["actual_dependency_count"] == 1
        assert result["all_os_declared_dependency_count"] == 2
        files = json.loads((output / "deps_files.json").read_text(encoding="utf-8"))
        assert {item["path"] for item in files} == {".gclient", "DEPS", "third_party/sample/DEPS"}
    print("DEPS audit self-test: PASS")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Root of a completed gclient checkout")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-deps-audit"))
    parser.add_argument("--gclient", default="gclient", help="gclient executable")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--include-all-os", action="store_true",
                        help="Also run gclient revinfo --deps all for declared OS-specific deps")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.root is None:
        parser.error("--root is required unless --self-test is used")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    metadata = audit(args.root, args.output, args.gclient, args.timeout, args.include_all_os)
    print(f"DEPS audit written to {args.output.resolve()}")
    print(json.dumps({k: metadata[k] for k in (
        "declared_dependency_count", "actual_dependency_count",
        "deps_file_count", "all_os_declared_dependency_count")}, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
