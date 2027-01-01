# GN Target Graph Export

## Purpose

Ruthenium must inventory Chromium's evaluated build graph, not infer it by grepping BUILD.gn and .gni files. This tool invokes the GN executable against an already-generated output directory and exports the graph for that exact configuration.

## Prerequisites

- A complete Chromium checkout created with depot_tools / gclient.
- GN available on PATH (Chromium's checkout/build tooling normally provides it).
- A successfully generated GN output directory for the configuration being audited. The tool does not run gn gen or alter build arguments.

## Usage

From the Ruthenium repository:

```bash
python3 tools/gn_graph.py \
  --out-dir /path/to/chromium/src/out/Default \
  --source-root /path/to/chromium/src \
  --output /path/to/ruthenium-audit/linux-x64
```

Repeat for each selected platform/configuration, using a distinct output directory: Linux x64, Windows x64, macOS arm64 and/or x64, Android arm64, and any additional architecture or toolchain in the support matrix.

The exporter runs GN's evaluated target description for the //... label pattern across toolchains, lists matching targets, and captures the GN args reported by that output directory. It does not execute a build. `--source-root` is optional but recommended: when supplied, generator script files are hashed and statically scanned for local Python/JavaScript import candidates. Without it, scripts remain explicitly reported as unresolved and output ownership is still mapped.

## Outputs

- gn_target_graph.json — JSON returned by GN for the full target pattern.
- gn_targets.txt — target labels returned by gn ls.
- gn_generation_targets.json — action-like targets with available scripts, inputs, outputs, arguments, and dependency fields; this is the first generator-provenance layer.
- generated_code_provenance.json — normalized generator commands, inputs, declared outputs, per-output ownership (unique or ambiguous), script resolution status and SHA-256 when resolvable, and static imported-module candidates when `--source-root` is provided.
- gn_args.txt — arguments reported by gn args.
- gn_export_metadata.json — commands, timestamp, output directory, target/generation/output counts, unresolved script count, and limitations.

## Reproducibility

Keep each platform/configuration export in its own directory. Record the Chromium source revision and gclient revinfo -a output alongside the GN artifacts. Do not compare graphs from different Chromium revisions as if they were the same build input.

## Limitations

- The output is only as complete as the generated GN output directory.
- The tool does not create or validate platform build arguments.
- GN graph dependencies are not the same as gclient DEPS dependencies.
- A target appearing in the graph does not prove that it builds or passes tests.
- GN's JSON schema can vary by GN version; the raw object is preserved rather than normalized into a speculative schema.
- Generator provenance is derived from action-like GN metadata. Output ownership maps only declared outputs; generated files omitted from GN action metadata remain unresolved.
- Imported-module rows are static source references resolved under the supplied source root (or script directory for Python), not runtime execution proof. Dynamic imports, module search paths altered at runtime, and non-Python/JavaScript generators are not traced.
- A unique declared owner does not prove the target builds or that the output is deterministic. This is a graph export, not yet a semantic Rust migration analysis.

## Reference

GN's reference documents gn desc with an output directory and label/pattern, its JSON format, and gn ls target listing: https://gn.googlesource.com/gn/+/HEAD/docs/reference.md
