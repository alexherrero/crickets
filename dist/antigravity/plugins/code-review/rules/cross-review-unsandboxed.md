---
name: cross-review-unsandboxed
description: Run cross-review.sh standalone with BypassSandbox true on Antigravity after writing review material inside the sandbox.
kind: rule
supported_hosts: [antigravity]
version: 0.1.0
trigger: model_decision
---

## Rule: cross-review-unsandboxed

When invoking `cross-review.sh` (`code-review`) on Antigravity:

1. Assemble the review material (`review_material.py`) inside the standard sandbox (`BypassSandbox: false`) and write it to a scratch path (for example `/tmp/review-material.txt`).
2. Run `cross-review.sh` in its own standalone `run_command` call with `BypassSandbox: true`, a literal script path (already resolved beforehand — no `$(...)` or `$VAR`), and file redirection (`< /tmp/review-material.txt`), with no command chaining (`&&` or `;`) or pipes (`|`).

Antigravity's terminal sandbox blocks network requests and macOS Keychain access, so signed-in `agy` and `claude` CLIs fail auth (`Waiting for authentication` / `Not logged in`) inside the sandbox. Running only `cross-review.sh` unsandboxed with a literal command shape minimizes what leaves the sandbox and preserves prefix auto-approval.
