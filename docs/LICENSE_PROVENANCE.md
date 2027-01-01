# License and Provenance Inventory

This tool collects first-pass license and provenance signals from a source tree. It is an inventory aid, not a legal scanner or license-compatibility decision engine.

## Usage

```bash
python3 tools/license_provenance.py \
  --root /path/to/chromium/src \
  --output /audit/license-provenance
```

Run the fixture test:

```bash
python3 tools/license_provenance.py --self-test
```

## Recorded evidence

- Candidate license/copyright/notice files identified by filename.
- SHA-256 and byte size for candidate license files and dependency manifests.
- SPDX-License-Identifier text found in the first 1 MiB of scanned files.
- Candidate dependency manifests, including Cargo, npm, Go, Maven, Gradle, Composer, and Ruby files.
- Basic copyright-notice presence and URLs found in candidate license files.

## Important limitations

- Filename matching is heuristic and does not prove that a file is authoritative or exhaustive.
- SPDX expressions are recorded as text; syntax and license compatibility are not validated.
- Hashes provide stable byte identification only. They do not establish authorship, origin, or legal status.
- Manifests are not a complete dependency closure. Resolve lockfiles, DEPS, CIPD packages, vendored sources, generated code, and transitive dependencies separately.
- The scanner does not replace license texts, remove notices, or approve redistribution.
- A real Chromium checkout is required before this can produce meaningful project-wide results.

## Follow-up review required

1. Map each third-party component to its exact version/revision and source URL.
2. Associate every component with authoritative license text and required notices.
3. Trace vendored and generated files to their upstream origin and generator.
4. Check license obligations against the intended distribution model with qualified legal review.
5. Record a human-reviewed disposition for every native dependency proposed for Ruthenium.

## Acceptance criteria

- Fixture self-test validates license filename discovery, SPDX extraction, manifest hashing, and report generation.
- Tool is compiled and run in hosted CI.
- No legal approval or dependency disposition is inferred from scanner output.
