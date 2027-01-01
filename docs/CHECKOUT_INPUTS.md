# Non-Git Checkout Input Inventory

`tools/checkout_inputs.py` adds a conservative inventory pass for dependency and build inputs that are not reliably represented by a simple Git dependency list.

## What it records

- `.gclient`, `DEPS`, and `.gitmodules` files, including byte size and SHA-256.
- Textual signals for hooks, pre-DEPS hooks, CIPD references, dependency overrides, download/execute commands, Git URLs, and archive/binary references.
- Candidate CIPD manifest files such as `cipd.yaml`, `cipd_manifest.json`, and `ensure_file`.
- Git submodule declarations from `.gitmodules`.
- First-level `third_party` roots and presence of `README.chromium`, license/notice, and metadata files.

## Usage

```bash
python3 tools/checkout_inputs.py \
  --root /path/to/chromium/src \
  --output /audit/checkout-inputs
```

Outputs:
- `checkout_inputs.json`
- `checkout_inputs.md`

## Interpretation

This tool intentionally does not execute hooks, evaluate DEPS Python, resolve CIPD package instances, or infer that a candidate manifest is active. It records file/line evidence so that a later review can trace each non-Git input to the applicable checkout configuration and build targets.

A third-party directory with a README or license file is not automatically considered fully documented or legally cleared. Missing metadata signals are review candidates, not proof of missing obligations.

## Limits

- References embedded in scripts, remote configuration, generated files, or build services can be missed.
- Textual pattern matches can be false positives or false negatives.
- Git submodules are only one dependency mechanism.
- This pass does not establish complete dependency closure.
