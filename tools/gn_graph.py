#!/usr/bin/env python3
"""Export an evaluated GN target graph for one Chromium build configuration.

This tool delegates interpretation to GN. It does not parse BUILD.gn files.
Run it once per output directory / platform configuration.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def run(command: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"Command failed ({exc.returncode}): {' '.join(command)}\n{detail}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Command timed out after {timeout}s: {' '.join(command)}") from exc

def extract_generation_targets(graph: Any) -> list[dict[str, Any]]:
    """Select GN action-like targets while preserving their original properties."""
    targets = graph.get("targets", graph) if isinstance(graph, dict) else {}
    if not isinstance(targets, dict):
        return []
    action_types = {"action", "action_foreach", "copy", "generated_file"}
    useful_fields = (
        "type", "toolchain", "script", "args", "depfile", "inputs",
        "sources", "outputs", "deps", "public_deps", "data_deps",
    )
    rows = []
    for label, properties in targets.items():
        if not isinstance(properties, dict):
            continue
        target_type = properties.get("type")
        if target_type not in action_types and not (
            properties.get("script") and properties.get("outputs")
        ):
            continue
        row = {"label": label}
        row.update({key: properties[key] for key in useful_fields if key in properties})
        rows.append(row)
    return rows


def _script_language(script: Any) -> str:
    if not isinstance(script, str) or not script:
        return "unknown"
    suffix = Path(script.split("(", 1)[0]).suffix.lower()
    return {
        ".py": "python",
        ".js": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".ts": "typescript",
        ".pl": "perl",
        ".rb": "ruby",
        ".sh": "shell",
    }.get(suffix, suffix.lstrip(".") or "unknown")


def _resolve_script(script: Any, source_root: Path | None) -> tuple[Path | None, str]:
    if not isinstance(script, str) or not script:
        return None, "no-script-declared"
    if source_root is None:
        return None, "source-root-not-provided"
    raw = script.split("(", 1)[0].strip()
    if raw.startswith("//"):
        candidate = source_root / raw[2:]
    elif raw.startswith("/"):
        candidate = Path(raw)
    else:
        return None, "unsupported-script-path-form"
    try:
        candidate.resolve().relative_to(source_root.resolve())
    except ValueError:
        return None, "outside-source-root"
    if candidate.is_file():
        return candidate, "resolved"
    return None, "script-file-not-found"


def _python_imports(script: Path, source_root: Path) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(script.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return [{"module": "<parse-error>", "resolution": "unparsed"}]
    modules: list[tuple[str, int, Path]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.append((alias.name, 0, script.parent))
        elif isinstance(node, ast.ImportFrom):
            modules.append((node.module or "", node.level, script.parent))
    rows = []
    for module, level, base in modules:
        anchors = []
        if level:
            anchor = base
            for _ in range(level - 1):
                anchor = anchor.parent
            anchors.append(anchor)
        else:
            # Absolute imports may resolve from the checkout root or the script directory.
            anchors.extend([source_root, script.parent])
        parts = [part for part in module.split(".") if part] if module else []
        resolved = None
        for anchor in anchors:
            target = anchor.joinpath(*parts) if parts else anchor
            candidates = [target.with_suffix(".py")] if parts else []
            candidates.append(target / "__init__.py")
            resolved = next((path for path in candidates if path.is_file()), None)
            if resolved:
                break
        rows.append({
            "module": "." * level + module if module else "." * level,
            "resolution": "resolved-under-source-root" if resolved else "unresolved-or-external",
            "resolved_path": str(resolved.resolve()) if resolved else None,
        })
    return rows


def _js_imports(script: Path) -> list[dict[str, Any]]:
    try:
        text = script.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    pattern = re.compile(r"(?:from\s+|require\s*\(\s*)['\"](\.[^'\"]+)['\"]")
    rows = []
    for specifier in sorted(set(pattern.findall(text))):
        base = (script.parent / specifier).resolve()
        candidates = [base, *(base.with_name(base.name + suffix) for suffix in (".js", ".ts", ".mjs", ".cjs")),
                      base / "index.js", base / "index.ts"]
        resolved = next((path for path in candidates if path.is_file()), None)
        rows.append({
            "module": specifier,
            "resolution": "resolved-under-source-root" if resolved else "unresolved-or-external",
            "resolved_path": str(resolved) if resolved else None,
        })
    return rows


def build_generated_code_provenance(generation_targets: list[dict[str, Any]],
                                    source_root: Path | None = None) -> dict[str, Any]:
    """Map generator commands, inputs, outputs, and candidate module references.

    Output ownership comes directly from GN action metadata. Imported-module
    discovery is static and heuristic: it is a review aid, not proof that a
    generator executes a particular module path.
    """
    resolved_root = source_root.resolve() if source_root else None
    owners_by_output: dict[str, list[dict[str, Any]]] = {}
    targets_out: list[dict[str, Any]] = []
    script_cache: dict[str, dict[str, Any]] = {}
    for target in generation_targets:
        label = target.get("label", "<unknown>")
        script = target.get("script")
        language = _script_language(script)
        script_path, script_status = _resolve_script(script, resolved_root)
        script_info: dict[str, Any] = {
            "declared": script,
            "language": language,
            "resolution_status": script_status,
            "resolved_path": str(script_path) if script_path else None,
            "sha256": None,
            "imports_are_static_candidates_only": True,
            "import_candidates": [],
        }
        if script_path:
            key = str(script_path)
            if key not in script_cache:
                script_cache[key] = {
                    "sha256": hashlib.sha256(script_path.read_bytes()).hexdigest(),
                    "language": language,
                    # Import resolution is rooted at the checkout source tree when supplied.
                    # JS relative resolution is script-local and remains valid regardless of root.
                    "import_candidates": (
                        _python_imports(script_path, resolved_root) if language == "python"
                        else _js_imports(script_path) if language in ("javascript", "typescript")
                        else []
                    ),
                }
            script_info.update(script_cache[key])
        args = target.get("args") if isinstance(target.get("args"), list) else []
        command = [script, *args] if isinstance(script, str) and script else list(args)
        inputs: list[str] = []
        for field in ("inputs", "sources"):
            values = target.get(field)
            if isinstance(values, list):
                inputs.extend(value for value in values if isinstance(value, str) and value not in inputs)
        outputs = target.get("outputs") if isinstance(target.get("outputs"), list) else []
        outputs = [value for value in outputs if isinstance(value, str)]
        target_row = {
            "label": label,
            "type": target.get("type"),
            "toolchain": target.get("toolchain"),
            "declared_command": command,
            "args": args,
            "inputs": inputs,
            "outputs": outputs,
            "deps": target.get("deps", []),
            "public_deps": target.get("public_deps", []),
            "data_deps": target.get("data_deps", []),
            "script": script_info,
        }
        targets_out.append(target_row)
        for output_path in outputs:
            owners_by_output.setdefault(output_path, []).append({
                "label": label,
                "toolchain": target.get("toolchain"),
                "type": target.get("type"),
                "script": script,
                "script_language": language,
                "script_resolution_status": script_status,
            })
    ownership = []
    for output_path in sorted(owners_by_output):
        owners = owners_by_output[output_path]
        ownership.append({
            "path": output_path,
            "owners": owners,
            "ownership_status": "unique" if len(owners) == 1 else "ambiguous",
        })
    script_unresolved = sum(
        1 for target in targets_out
        if target["script"]["resolution_status"] != "resolved"
    )
    return {
        "schema_version": 1,
        "source_root": str(resolved_root) if resolved_root else None,
        "generator_target_count": len(targets_out),
        "generator_with_script_count": sum(
            1 for target in targets_out if isinstance(target.get("script", {}).get("declared"), str)
        ),
        "generator_without_script_count": sum(
            1 for target in targets_out if not isinstance(target.get("script", {}).get("declared"), str)
        ),
        "script_unresolved_count": script_unresolved,
        "output_count": len(ownership),
        "uniquely_owned_output_count": sum(1 for row in ownership if row["ownership_status"] == "unique"),
        "ambiguous_output_count": sum(1 for row in ownership if row["ownership_status"] != "unique"),
        "targets": targets_out,
        "output_ownership": ownership,
        "limitations": [
            "Output ownership is derived only from action-like GN targets present in this evaluated export.",
            "Generated files not declared in GN action outputs are not mapped.",
            "Imported-module rows are static source references resolved under --source-root; they are candidates, not runtime execution proof.",
            "Undeclared generated inputs supplied through args variables or external tools are not recovered.",
            "Re-run for each platform/configuration export; do not merge outputs across configurations.",
        ],
    }


def export_graph(gn: str, out_dir: Path, output: Path, timeout: int,
                 source_root: Path | None = None) -> dict[str, Any]:
    out_dir = out_dir.resolve()
    if not out_dir.is_dir():
        raise ValueError(f"GN output directory does not exist: {out_dir}")
    desc_cmd = [gn, "desc", str(out_dir), "//...", "--format=json", "--all-toolchains"]
    ls_cmd = [gn, "ls", str(out_dir), "//...", "--all-toolchains"]
    args_cmd = [gn, "args", str(out_dir), "--list", "--short"]
    desc = run(desc_cmd, timeout)
    try:
        graph = json.loads(desc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GN did not return valid JSON for gn desc //... --format=json; check GN version and command compatibility.") from exc
    targets = run(ls_cmd, timeout)
    args = run(args_cmd, timeout)
    generation_targets = extract_generation_targets(graph)
    provenance = build_generated_code_provenance(generation_targets, source_root)
    output.mkdir(parents=True, exist_ok=True)
    (output / "gn_target_graph.json").write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "gn_targets.txt").write_text(targets.stdout, encoding="utf-8")
    (output / "gn_generation_targets.json").write_text(
        json.dumps(generation_targets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "generated_code_provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "gn_args.txt").write_text(args.stdout, encoding="utf-8")
    metadata = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "gn_executable": shutil.which(gn) or gn,
        "output_directory": str(out_dir),
        "source_root": provenance["source_root"],
        "commands": {"desc": desc_cmd, "ls": ls_cmd, "args": args_cmd},
        "target_count": sum(1 for line in targets.stdout.splitlines() if line.strip()),
        "generation_target_count": len(generation_targets),
        "generated_output_count": provenance["output_count"],
        "ambiguous_generated_output_count": provenance["ambiguous_output_count"],
        "unresolved_generator_script_count": provenance["script_unresolved_count"],
        "graph_json_top_level_type": type(graph).__name__,
        "limitations": [
            "The graph represents only the GN configuration already generated in this output directory.",
            "Run separately for every intended OS, CPU, toolchain, and feature configuration.",
            "GN target dependencies do not replace the recursive gclient DEPS checkout dependency inventory.",
            "This export does not build targets or prove that they compile successfully.",
            "The JSON schema is preserved from the installed GN version; consumers should validate it before assuming a fixed schema."
        ]
    }
    (output / "gn_export_metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return metadata

def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        out_dir = root / "out" / "Default"
        out_dir.mkdir(parents=True)
        fake_gn = root / "fake_gn.py"
        fake_gn.write_text(
            "import json, sys\n"
            "a=sys.argv[1:]\n"
            "if a[0]=='desc': print(json.dumps({'//:demo(//toolchain:default)': {'type':'group','deps':[]}, '//tools:codegen(//toolchain:default)': {'type':'action','script':'//tools/gen.py','inputs':['//tools/schema.idl'],'outputs':['//out/gen/schema.cc']}}))\n"
            "elif a[0]=='ls': print('//:demo\\n//base:unit_tests')\n"
            "elif a[0]=='args': print('target_os = linux')\n"
            "else: raise SystemExit(2)\n", encoding="utf-8")
        shim = root / "gn"
        shim.write_text(
            "#!" + sys.executable + "\nimport runpy\nrunpy.run_path(" + repr(str(fake_gn)) + ", run_name='__main__')\n",
            encoding="utf-8")
        shim.chmod(0o755)
        source_root = root / "src"
        (source_root / "tools").mkdir(parents=True)
        (source_root / "tools" / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
        generator_script = source_root / "tools" / "gen.py"
        generator_script.write_text("import helper\n", encoding="utf-8")
        output = root / "audit"
        result = export_graph(str(shim), out_dir, output, 10, source_root)
        assert result["target_count"] == 2, result
        graph = json.loads((output / "gn_target_graph.json").read_text(encoding="utf-8"))
        assert any(label.startswith("//:demo") for label in graph)
        generation = json.loads((output / "gn_generation_targets.json").read_text(encoding="utf-8"))
        assert len(generation) == 1 and generation[0]["script"] == "//tools/gen.py"
        assert result["generation_target_count"] == 1
        assert result["generated_output_count"] == 1
        assert result["ambiguous_generated_output_count"] == 0
        assert result["unresolved_generator_script_count"] == 0
        assert (output / "gn_args.txt").exists()
        provenance = json.loads((output / "generated_code_provenance.json").read_text(encoding="utf-8"))
        assert provenance["output_count"] == 1
        assert provenance["output_ownership"][0]["ownership_status"] == "unique"
        assert provenance["output_ownership"][0]["owners"][0]["label"].startswith("//tools:codegen")
        target = provenance["targets"][0]
        assert target["declared_command"][0] == "//tools/gen.py"
        assert target["script"]["resolution_status"] == "resolved"
        assert target["script"]["language"] == "python"
        assert target["script"]["sha256"]
        imports = target["script"]["import_candidates"]
        assert any(row["module"] == "helper" and row["resolution"] == "resolved-under-source-root" for row in imports), imports

        # Without a source root, scripts remain explicitly unresolved but ownership still maps.
        unresolved_output = root / "audit-no-source"
        unresolved_result = export_graph(str(shim), out_dir, unresolved_output, 10)
        unresolved_provenance = json.loads(
            (unresolved_output / "generated_code_provenance.json").read_text(encoding="utf-8"))
        assert unresolved_result["unresolved_generator_script_count"] == 1
        assert unresolved_provenance["output_ownership"][0]["ownership_status"] == "unique"
        assert unresolved_provenance["targets"][0]["script"]["resolution_status"] == "source-root-not-provided"

        js_script = source_root / "tools" / "gen.js"
        js_script.write_text("require('./helper.js');\n", encoding="utf-8")
        (source_root / "tools" / "helper.js").write_text("module.exports = 1;\n", encoding="utf-8")
        ambiguous = build_generated_code_provenance([
            {"label": "//tools:a", "type": "action", "script": "//tools/gen.js",
             "outputs": ["//out/shared.js"]},
            {"label": "//tools:b", "type": "action", "script": "//tools/gen.py",
             "outputs": ["//out/shared.js"]},
        ], source_root)
        assert ambiguous["output_count"] == 1
        assert ambiguous["ambiguous_output_count"] == 1
        assert ambiguous["output_ownership"][0]["ownership_status"] == "ambiguous"
        assert len(ambiguous["output_ownership"][0]["owners"]) == 2
        js_imports = ambiguous["targets"][0]["script"]["import_candidates"]
        assert js_imports[0]["module"] == "./helper.js"
        assert js_imports[0]["resolution"] == "resolved-under-source-root"
    print("gn graph self-test: PASS")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, help="Existing GN output directory")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-gn-audit"))
    parser.add_argument("--gn", default="gn", help="GN executable (default: gn from PATH)")
    parser.add_argument("--source-root", type=Path,
                        help="Chromium src checkout root for resolving generator scripts and static imports")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.out_dir is None:
        parser.error("--out-dir is required unless --self-test is used")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    metadata = export_graph(args.gn, args.out_dir, args.output, args.timeout, args.source_root)
    print(f"GN graph exported to {args.output.resolve()}")
    print(json.dumps({"output_directory": metadata["output_directory"], "target_count": metadata["target_count"], "generation_target_count": metadata["generation_target_count"], "generated_output_count": metadata["generated_output_count"]}, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
