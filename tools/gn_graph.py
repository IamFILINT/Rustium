#!/usr/bin/env python3
"""Export an evaluated GN target graph for one Chromium build configuration.

This tool delegates interpretation to GN. It does not parse BUILD.gn files.
Run it once per output directory / platform configuration.
"""
from __future__ import annotations
import argparse
import json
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


def export_graph(gn: str, out_dir: Path, output: Path, timeout: int) -> dict[str, Any]:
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
    output.mkdir(parents=True, exist_ok=True)
    (output / "gn_target_graph.json").write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "gn_targets.txt").write_text(targets.stdout, encoding="utf-8")
    (output / "gn_generation_targets.json").write_text(
        json.dumps(generation_targets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "gn_args.txt").write_text(args.stdout, encoding="utf-8")
    metadata = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "gn_executable": shutil.which(gn) or gn,
        "output_directory": str(out_dir),
        "commands": {"desc": desc_cmd, "ls": ls_cmd, "args": args_cmd},
        "target_count": sum(1 for line in targets.stdout.splitlines() if line.strip()),
        "generation_target_count": len(generation_targets),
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
        output = root / "audit"
        result = export_graph(str(shim), out_dir, output, 10)
        assert result["target_count"] == 2, result
        graph = json.loads((output / "gn_target_graph.json").read_text(encoding="utf-8"))
        assert any(label.startswith("//:demo") for label in graph)
        generation = json.loads((output / "gn_generation_targets.json").read_text(encoding="utf-8"))
        assert len(generation) == 1 and generation[0]["script"] == "//tools/gen.py"
        assert result["generation_target_count"] == 1
        assert (output / "gn_args.txt").exists()
    print("gn graph self-test: PASS")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, help="Existing GN output directory")
    parser.add_argument("--output", type=Path, default=Path("ruthenium-gn-audit"))
    parser.add_argument("--gn", default="gn", help="GN executable (default: gn from PATH)")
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
    metadata = export_graph(args.gn, args.out_dir, args.output, args.timeout)
    print(f"GN graph exported to {args.output.resolve()}")
    print(json.dumps({"output_directory": metadata["output_directory"], "target_count": metadata["target_count"], "generation_target_count": metadata["generation_target_count"]}, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
