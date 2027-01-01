#!/usr/bin/env python3
"""Correlate M0 evidence sources without converting heuristic matches into facts."""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def load(path: Path, required: bool = True) -> Any:
    if not path.is_file():
        if required: raise ValueError(f"Missing input: {path}")
        return None
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise ValueError(f"Cannot read {path}: {exc}") from exc

def norm(value: str) -> str:
    value=value.replace("\\","/").lstrip("./")
    return value.removeprefix("//").removeprefix("src/").strip("/")

def under(path: str, prefix: str) -> bool:
    p, q = norm(path), norm(prefix)
    return bool(q) and (p == q or p.startswith(q + "/"))

def correlate(checkout: dict, licenses: dict, exports: list[tuple[str,dict]]) -> dict:
    signals=checkout.get("line_signals", [])
    third=checkout.get("third_party_roots", [])
    license_files=licenses.get("license_file_candidates", [])
    manifests=licenses.get("dependency_manifest_candidates", [])
    deps={}
    for config,payload in exports:
        for field in ("gclient_declared_revisions.json","gclient_actual_revisions.json"):
            for name,rev in payload.get(field,{}).items():
                row=deps.setdefault(name,{"name":name,"configurations":[],"declared":{},"actual":{}})
                if config not in row["configurations"]: row["configurations"].append(config)
                row["declared" if "declared" in field else "actual"][config]=rev
    rows=[]
    for name,row in sorted(deps.items()):
        path=norm(name)
        vend=[x for x in third if norm(x.get("directory","")) == path or under(path,x.get("directory","")) or under(x.get("directory",""),path)]
        lic=[x for x in license_files if under(x.get("path",""),path)]
        man=[x for x in manifests if under(x.get("path",""),path)]
        revision_differences=[]
        for config in sorted(set(row["declared"]) | set(row["actual"])):
            de=row["declared"].get(config); ae=row["actual"].get(config)
            dr=de.get("rev") if isinstance(de,dict) else None
            ar=ae.get("rev") if isinstance(ae,dict) else None
            if dr is not None and ar is not None and dr != ar:
                revision_differences.append({"configuration":config,"declared_rev":dr,"actual_rev":ar})
        rows.append({**row,"revision_differences":revision_differences,"correlation":{
            "third_party_metadata_candidates":[x.get("directory") for x in vend],
            "license_file_candidates":[x.get("path") for x in lic],
            "manifest_candidates":[x.get("path") for x in man],
            "review_state":"candidate-only",\n            "revision_status":"mismatch" if revision_differences else "no-mismatch-observed",
            "notes":["Path overlap is a discovery hint, not proof that metadata applies to this exact dependency or revision."]
        }})
    hook_rows=[{"file":s.get("file"),"line":s.get("line"),"text":s.get("text"),
        "status":"unresolved-command-context","note":"Hook declaration detected; resolve DEPS evaluation and command expansion before mapping to a consumer."}
        for s in signals if s.get("kind")=="hook_declaration"]
    cipd_rows=[]
    for s in signals:
        if s.get("kind")!="cipd_reference": continue
        refs=sorted(set(re.findall(r"(?:infra|chromium|fuchsia|gn|tools)/[A-Za-z0-9_.+/-]+",s.get("text",""))))
        cipd_rows.append({"file":s.get("file"),"line":s.get("line"),"text":s.get("text"),"package_path_candidates":refs,"status":"candidate-only"})
    target_candidates=[]
    for config,payload in exports:
        graph=payload.get("gn_target_graph.json",{})
        targets=graph.get("targets",graph) if isinstance(graph,dict) else {}
        for label,props in targets.items():
            if not isinstance(props,dict): continue
            values=[]
            for key in ("sources","inputs","outputs","script"):
                v=props.get(key,[])
                values += [v] if isinstance(v,str) else (v if isinstance(v,list) else [])
            for dep in rows:
                d=norm(dep["name"])
                hits=[v for v in values if isinstance(v,str) and (under(v,d) or under(d,v))]
                if hits: target_candidates.append({"configuration":config,"gn_target":label,"checkout_dependency":dep["name"],
                    "matched_fields":hits,"status":"candidate-only","note":"Literal path overlap only; inspect BUILD.gn and generator provenance before creating a binding."})
    return {"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),
        "dependency_count":len(rows),"dependencies":rows,"hook_candidates":hook_rows,
        "cipd_reference_candidates":cipd_rows,"gn_consumer_candidates":target_candidates,
        "counts":{"dependencies":len(rows),"dependencies_with_license_candidates":sum(bool(x["correlation"]["license_file_candidates"]) for x in rows),
          "dependencies_with_manifest_candidates":sum(bool(x["correlation"]["manifest_candidates"]) for x in rows),
          "hook_declarations":len(hook_rows),"cipd_reference_lines":len(cipd_rows),"gn_path_overlap_candidates":len(target_candidates)},
        "guardrails":["All correlations are discovery candidates, not verified facts.",
          "No GN-to-checkout consumption edge is created by this tool.",
          "Hook declarations are not executed and their expanded command context is not evaluated.",
          "CIPD package paths may be incomplete or false-positive text matches.",
          "License and manifest path overlap does not establish applicability, transitive closure, or legal compatibility.",
          "Actual revision values are reported as exported; this tool does not independently verify remote repository state."]}

def self_test():
    checkout={"line_signals":[{"kind":"hook_declaration","file":"DEPS","line":4,"text":"hooks = []"},
      {"kind":"cipd_reference","file":"DEPS","line":5,"text":"infra/tools/cipd/$platform"}],
      "third_party_roots":[{"directory":"third_party/alpha","metadata_files":["third_party/alpha/LICENSE"]}]}
    licenses={"license_file_candidates":[{"path":"third_party/alpha/LICENSE"}],
      "dependency_manifest_candidates":[{"path":"third_party/alpha/Cargo.toml"}]}
    payload={"gclient_declared_revisions.json":{"src/third_party/alpha":{"rev":"abc"}},
      "gclient_actual_revisions.json":{"src/third_party/alpha":{"rev":"abc"}},
      "gn_target_graph.json":{"//alpha:lib":{"sources":["//third_party/alpha/src/lib.rs"]}}}
    r=correlate(checkout,licenses,[("linux",payload)])
    assert r["dependency_count"]==1
    assert r["counts"]["dependencies_with_license_candidates"]==1
    assert r["counts"]["dependencies_with_manifest_candidates"]==1
    assert r["counts"]["gn_path_overlap_candidates"]==1
    assert r["dependencies"][0]["revision_differences"]==[]
    payload["gclient_actual_revisions.json"]["src/third_party/alpha"]["rev"]="different"
    mismatch=correlate(checkout,licenses,[("linux",payload)])
    assert mismatch["dependencies"][0]["revision_differences"][0]["actual_rev"]=="different"
    assert mismatch["dependencies"][0]["correlation"]["revision_status"]=="mismatch"
    assert r["counts"]["hook_declarations"]==1 and r["counts"]["cipd_reference_lines"]==1
    print("evidence correlation self-test: PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkout-inputs",type=Path); p.add_argument("--license-provenance",type=Path)
    p.add_argument("--export",action="append",default=[],metavar="NAME=DIR")
    p.add_argument("--output",type=Path,default=Path("rustium-evidence-correlation"))
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: self_test(); return 0
    if not a.checkout_inputs or not a.license_provenance or not a.export:
        p.error("--checkout-inputs, --license-provenance and at least one --export NAME=DIR are required")
    exports=[]
    for spec in a.export:
        if "=" not in spec: raise ValueError(f"Invalid export: {spec}")
        name,raw=spec.split("=",1); directory=Path(raw); payload={}
        for filename in ("gclient_declared_revisions.json","gclient_actual_revisions.json","gn_target_graph.json"):
            payload[filename]=load(directory/filename,required=False) or {}
        exports.append((name,payload))
    report=correlate(load(a.checkout_inputs),load(a.license_provenance),exports)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"evidence_correlation.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\\n",encoding="utf-8")
    lines=["# M0 Evidence Correlation","",f"Generated: {report['generated_at']}","",
      f"- Checkout dependencies: **{report['dependency_count']}**",
      f"- Dependencies with license candidates: **{report['counts']['dependencies_with_license_candidates']}**",
      f"- Dependencies with manifest candidates: **{report['counts']['dependencies_with_manifest_candidates']}**",
      f"- Hook declarations: **{report['counts']['hook_declarations']}**",
      f"- CIPD reference lines: **{report['counts']['cipd_reference_lines']}**",
      f"- GN path-overlap candidates: **{report['counts']['gn_path_overlap_candidates']}**","",
      "## Dependency correlations","","| Dependency | Configs | License candidates | Manifest candidates |","|---|---|---:|---:|"]
    for d in report["dependencies"]:
        c=d["correlation"]; lines.append(f"| `{d['name']}` | {', '.join(d['configurations'])} | {len(c['license_file_candidates'])} | {len(c['manifest_candidates'])} |")
    lines += ["","## Review rule","","Every row is a candidate requiring human inspection. Do not promote a path overlap into a dependency binding or legal/provenance conclusion without direct source evidence.","","## Limitations",""]+[f"- {x}" for x in report["guardrails"]]
    (a.output/"evidence_correlation.md").write_text("\\n".join(lines)+"\\n",encoding="utf-8")
    print(json.dumps(report["counts"],indent=2)); return 0

if __name__=="__main__":
    try: sys.exit(main())
    except (OSError,ValueError) as exc: print(f"error: {exc}",file=sys.stderr); sys.exit(2)
