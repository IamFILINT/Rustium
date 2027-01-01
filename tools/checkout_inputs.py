#!/usr/bin/env python3
"""Inventory non-Git checkout inputs and execution hooks without evaluating them."""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

EXCLUDED_DIRS = {".git", ".repo", "out", "node_modules", "__pycache__", ".cache"}
CONTROL_NAMES = {"DEPS", ".gclient", ".gitmodules"}
CIPD_NAMES = {"cipd.yaml", "cipd.yml", "cipd_manifest.json", "cipd_manifest.yaml", "cipd_manifest.yml", "ensure_file"}
VENDOR_METADATA = {"README.chromium", "METADATA", "LICENSE", "LICENSE.txt", "COPYING", "NOTICE", "PATENTS", "DIR_METADATA"}
SIGNALS = {
    "hook_declaration": re.compile(r"\b(?:pre_deps_hooks|hooks)\s*=", re.I),
    "cipd_reference": re.compile(r"\b(?:cipd|packages)\b|\.cipd(?:/|$)|infra/tools/cipd", re.I),
    "custom_dependency_override": re.compile(r"\bcustom_deps\s*=|\bdeps_os\s*=", re.I),
    "download_or_execute": re.compile(r"\b(?:download|curl|wget|python|python3|bash|sh|powershell|cmd)\b", re.I),
    "git_dependency": re.compile(r"(?:https?|ssh|git)://|git@"),
    "archive_or_binary": re.compile(r"\.(?:zip|tar\.gz|tgz|7z|exe|dll|dylib|so|jar)(?:['\"\s]|$)", re.I),
}
SECTION = re.compile(r'^\s*\[submodule\s+["\'](.+?)["\']\]\s*$')
SUBPATH = re.compile(r"^\s*path\s*=\s*(.+?)\s*$")

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()

def normalize_scopes(root, scopes):
    if not scopes: return ["."]
    normalized = []
    for raw in scopes:
        if not raw or raw in (".", "./"):
            normalized.append("."); continue
        candidate = Path(raw)
        if candidate.is_absolute(): raise ValueError(f"Scope must be repository-relative: {raw}")
        resolved = (root / candidate).resolve()
        try: rel = resolved.relative_to(root).as_posix()
        except ValueError as exc: raise ValueError(f"Scope escapes root: {raw}") from exc
        if not resolved.exists(): raise ValueError(f"Scope does not exist: {raw}")
        normalized.append(rel)
    normalized = sorted(set(normalized))
    for index, first in enumerate(normalized):
        for second in normalized[index + 1:]:
            if first == "." or second == "." or first == second \
                    or second.startswith(first + "/") or first.startswith(second + "/"):
                raise ValueError(f"Overlapping scopes: {first!r} and {second!r}")
    return normalized

def walk(root, scopes=None):
    for scope in normalize_scopes(root, scopes):
        target = root if scope == "." else root / scope
        if target.is_file():
            if not target.is_symlink(): yield target
            continue
        for current, dirs, names in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".venv"))
            for name in sorted(names):
                p = Path(current) / name
                if not p.is_symlink() and p.is_file(): yield p

def scan(root, scopes=None):
    root = root.resolve()
    if not root.is_dir(): raise ValueError(f"Not a directory: {root}")
    normalized_scopes = normalize_scopes(root, scopes)
    controls, cipd, vendors, submodules, signals, errors = [], [], {}, [], [], []
    for path in walk(root, normalized_scopes):
        rel, name = path.relative_to(root).as_posix(), path.name
        if name in CONTROL_NAMES or name.endswith(".gclient"):
            try: controls.append({"path": rel, "bytes": path.stat().st_size, "sha256": digest(path)})
            except OSError as exc: errors.append(f"{rel}: {exc}")
            try:
                for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    for kind, pattern in SIGNALS.items():
                        if pattern.search(line):
                            signals.append({"file": rel, "line": n, "kind": kind, "text": line.strip()[:500]})
            except OSError as exc: errors.append(f"{rel}: {exc}")
        if name.lower() in CIPD_NAMES or name.endswith(".cipd"):
            try: cipd.append({"path": rel, "bytes": path.stat().st_size, "sha256": digest(path)})
            except OSError as exc: errors.append(f"{rel}: {exc}")
        if name == ".gitmodules":
            try:
                current = None
                for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    m = SECTION.match(line)
                    if m:
                        current = {"name": m.group(1), "file": rel, "line": n, "path": None}
                        submodules.append(current)
                    m = SUBPATH.match(line)
                    if m and current is not None: current["path"] = m.group(1)
            except OSError as exc: errors.append(f"{rel}: {exc}")
        parts = Path(rel).parts
        if len(parts) >= 2 and parts[0] == "third_party":
            item = vendors.setdefault(parts[1], {"directory": f"third_party/{parts[1]}", "metadata_files": []})
            if name in VENDOR_METADATA or name.startswith(("LICENSE-", "NOTICE-")):
                item["metadata_files"].append(rel)
    vendor_rows = []
    for _, item in sorted(vendors.items()):
        item["metadata_files"] = sorted(set(item["metadata_files"]))
        item["has_readme_chromium"] = any(Path(x).name == "README.chromium" for x in item["metadata_files"])
        item["has_license_signal"] = any(Path(x).name.startswith(("LICENSE", "COPYING", "NOTICE", "PATENTS")) for x in item["metadata_files"])
        vendor_rows.append(item)
    counts = Counter(x["kind"] for x in signals)
    return {
        "schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(), "root": str(root),
        "scopes": normalized_scopes,
        "counts": {
            "control_files": len(controls), "cipd_manifest_candidates": len(cipd),
            "git_submodule_declarations": len(submodules), "third_party_roots": len(vendor_rows),
            "third_party_roots_with_readme_chromium": sum(x["has_readme_chromium"] for x in vendor_rows),
            "third_party_roots_with_license_signal": sum(x["has_license_signal"] for x in vendor_rows),
            "line_signals": len(signals), "line_signals_by_kind": dict(sorted(counts.items())),
            "read_errors": len(errors),
        },
        "control_files": controls, "cipd_manifest_candidates": cipd, "git_submodules": submodules,
        "third_party_roots": vendor_rows, "line_signals": signals, "read_errors": errors,
        "limitations": [
            "Candidate inventory only; DEPS and gclient are not evaluated.",
            "Hook commands are recorded as text signals and are never executed.",
            "CIPD references embedded in scripts or remote configuration may be missed.",
            "A manifest filename does not prove that it is active in the selected build.",
            "Third-party metadata presence does not establish complete provenance or license compliance.",
            "Git submodule declarations do not include all DEPS-managed or non-Git dependencies.",
            "Scoped runs cover only the supplied repository-relative scopes; unscanned paths are not proven absent.",
        ],
    }

def self_test():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / ".gclient").write_text("solutions = []\ntarget_os = ['android']\ncustom_deps = {}\n", encoding="utf-8")
        (root / "DEPS").write_text("pre_deps_hooks = []\nhooks = [{'name':'fetch tool','action':['python3','get.py']}]\ncipd = {'packages':['infra/tools/cipd/\${platform}']}\n", encoding="utf-8")
        (root / ".gitmodules").write_text('[submodule "vendor/example"]\n\tpath = vendor/example\n\turl = https://example.invalid/repo.git\n', encoding="utf-8")
        c = root / "infra" / "cipd"; c.mkdir(parents=True); (c / "cipd.yaml").write_text("package: example\n", encoding="utf-8")
        v = root / "third_party" / "sample"; v.mkdir(parents=True)
        (v / "README.chromium").write_text("Name: sample\n", encoding="utf-8")
        (v / "LICENSE").write_text("Example license\n", encoding="utf-8")
        report = scan(root)
        assert report["counts"]["control_files"] == 3
        assert report["counts"]["cipd_manifest_candidates"] == 1
        assert report["counts"]["git_submodule_declarations"] == 1
        assert report["counts"]["third_party_roots"] == 1
        assert report["third_party_roots"][0]["has_readme_chromium"]
        assert report["third_party_roots"][0]["has_license_signal"]
        assert report["counts"]["line_signals"] >= 4
        scoped = scan(root, ["third_party"])
        assert scoped["scopes"] == ["third_party"]
        assert scoped["counts"]["control_files"] == 0
        assert scoped["third_party_roots"][0]["directory"] == "third_party/sample"
    print("checkout inputs self-test: PASS")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path); p.add_argument("--output", type=Path, default=Path("ruthenium-checkout-inputs"))
    p.add_argument("--scope", action="append",
                   help="Optional repository-relative directory/file scope; repeat for non-overlapping chunks")
    p.add_argument("--self-test", action="store_true"); a = p.parse_args()
    if a.self_test: self_test(); return 0
    if a.root is None: p.error("--root is required unless --self-test is used")
    report = scan(a.root, a.scope); a.output.mkdir(parents=True, exist_ok=True)
    (a.output / "checkout_inputs.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# Non-Git Checkout Input Inventory", "", f"Generated: {report['generated_at']}", "",
             f"- Control files: **{report['counts']['control_files']}**",
             f"- CIPD manifest candidates: **{report['counts']['cipd_manifest_candidates']}**",
             f"- Git submodule declarations: **{report['counts']['git_submodule_declarations']}**",
             f"- Third-party roots: **{report['counts']['third_party_roots']}**",
             f"- Line signals: **{report['counts']['line_signals']}**", "",
             "| Third-party directory | README.chromium | License signal |", "|---|---:|---:|"]
    for x in report["third_party_roots"]:
        lines.append(f"| {x['directory']} | {'yes' if x['has_readme_chromium'] else 'no'} | {'yes' if x['has_license_signal'] else 'no'} |")
    lines += ["", "## Line signals", ""]
    lines += [f"- {x['file']}:{x['line']} **{x['kind']}** — {x['text']}" for x in report["line_signals"]]
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in report["limitations"]] + [""]
    (a.output / "checkout_inputs.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"counts": report["counts"], "output": str(a.output.resolve())}, indent=2))
    return 0 if not report["read_errors"] else 2

if __name__ == "__main__":
    try: sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr); sys.exit(2)
