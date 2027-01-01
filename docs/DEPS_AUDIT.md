# Recursive DEPS Audit

## Purpose

Chromium DEPS files are Python programs interpreted by depot_tools with scoped variables, conditions, platform-specific dependency maps, recursion rules, custom overrides, and hook metadata. Ruthenium must not recreate that evaluator with regular expressions or execute arbitrary DEPS content itself.

This tool delegates dependency resolution to gclient revinfo and stores its machine-readable output. It also records SHA-256 hashes and sizes for every discovered DEPS and .gclient file in the checkout.

## Prerequisites

- A completed Chromium checkout created with depot_tools / gclient.
- The checkout root must contain .gclient.
- gclient must be available on PATH.

## Usage

```bash
python3 tools/deps_audit.py \
  --root /path/to/chromium-checkout \
  --output /path/to/ruthenium-audit/deps \
  --include-all-os
```

The default pass records the dependency revisions selected by the current .gclient OS/CPU configuration, then records actual checked-out revisions. The optional --include-all-os pass also asks gclient to evaluate declared dependencies across all deps_os entries. It does not sync missing dependencies.

## Outputs

- gclient_declared_revisions.json — revisions selected by the current configuration.
- gclient_actual_revisions.json — revisions reported for checked-out dependencies.
- gclient_all_os_declared_revisions.json — optional all-OS declared dependency set.
- deps_files.json — path, byte size, and SHA-256 for each DEPS and .gclient file.
- deps_audit_metadata.json — commands, counts, timestamps, and limitations.

## Interpretation and limitations

- The effective dependency set depends on .gclient target_os/target_cpu configuration and custom overrides.
- --deps all expands OS-specific dependency declarations, but does not prove that every platform dependency is checked out or buildable.
- Revision output is not a complete semantic report of every condition, hook, pre-DEPS hook, generator, CIPD package, or license obligation.
- Hashes identify the exact configuration files that were present; they are not a security review.
- The tool does not run gclient sync and does not modify the checkout.
- Repeat the audit for the intended platform configurations and review unresolved or excluded dependencies manually.

## Upstream reference

The depot_tools gclient implementation documents revinfo, --actual, --deps, and --output-json: https://chromium.googlesource.com/chromium/tools/depot_tools/+/refs/heads/main/gclient.py
