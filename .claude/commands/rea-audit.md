---
description: Audit OUR release build for leaked source maps, debug files, secrets, risky Electron fuses
argument-hint: <absolute path to our build output>
---

Run `./scripts/rea-release-gate.sh $ARGUMENTS medium`.

For each `exposed` check: explain the risk in one line, find the build config that
causes it in our repo (webpack/vite/electron-builder/forge/tsconfig/CI), and propose
the exact fix as a diff. For `unknown` checks, say what extra input REA would need.
Ask before applying changes.
