# Material workspace

This is a local snapshot for a future new core repository. No repositories or remotes were initialized.

Before serving `web/`: `python3 tools/material-workspace.py assemble --profile runtime`.
Before the existing complete validation/rebuild suite: `python3 tools/material-workspace.py assemble --profile full`.
Verify: `python3 tools/material-workspace.py verify --profile full`.

Core catalogs, emulator implementations, adapters and tests remain in the core. Every brand has controller, accessory and shared indexes.
The payload folders are ignored by the prospective core. Publish chosen material repositories separately, then register real submodules at the paths in `config/material-workspace.json`. Their remote URLs and commit pins must be real before initializing/publishing the new total repository. See `docs/platform/material-repository-layout.md`.
