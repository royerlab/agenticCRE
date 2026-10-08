# Installation and pretrained inference evidence — 2026-10-08

Three GPT-6-Luna specialists independently exercised installation, native Mac
execution, and scientific-runtime loading, with cross-review and integration.
The tested CPU installation paths pass. These are software acceptance results;
biological accuracy and a complete agent design workflow remain separate checks.

| Environment | Installation evidence | Real pretrained CPU inference |
| --- | --- | --- |
| Native macOS 15 / arm64 / Python 3.11.9 | Fresh wheel + dependencies, CLI/resources, six MCP servers and 64 tools, real stdio analysis call | MPRA-Gosai: 3 finite tracks; repeat delta 0; changed-input delta 6.97512 |
| Native Ubuntu 24.04 / x86-64 / Python 3.12.15 | Same base acceptance; public scientific dependencies installed separately | MPRA-Gosai: 3 finite tracks; repeat delta 0; changed-input delta 6.97511 |
| Independent Linux runtime / x86-64 / Python 3.12.12 | Fresh venv, 195 compatible installed packages including test utilities, no system-site packages | MPRA-Gosai: 3 finite tracks; repeat delta 0; changed-input delta 6.97512 |
| Independent Linux runtime / x86-64 / Python 3.11.13 | Fresh venv, public dependencies and pinned public Danio source, no system-site packages | DanioDecima: 304 finite outputs, stable repeats, changed-input delta 0.0561443 |

The native [workflow run](https://github.com/royerlab/agenticCRE/actions/runs/37831005421)
passed on both platforms at source revision `8794c1b`. Native means actual
Darwin/arm64 and Linux/x86-64 runner environments, verified at runtime; there was
no Mac emulation on the Linux host. MPS was available on Mac, but these forwards
explicitly used CPU. The independent Linux runs record their own exact source
revisions and wheel hashes in [matrix.json](matrix.json).

[The reproduction procedure](../../reference/installation-validation.md) and
[dated dependency snapshots](../../../requirements/validation/2026-10-08/)
provide the setup commands. The [JSON schema](../../reference/installation-validation.schema.json)
separates base installation, import, synthetic-model, and pretrained-inference
claims. A regression test checks this matrix against its raw receipts. Each
wheel has its own SHA256; the `0.0.0` development version is not used as identity.

The executed checks found and repaired:

- [#432](https://github.com/royerlab/agenticCRE/issues/432): PyTorch 2.6 rejected NumPy checkpoint metadata. The production loader now scopes the necessary NumPy classes, handles NumPy 1/2 and supported Torch API differences, and preserves caller allowlists. Real serialized-array tests pass; executable pickle payloads remain rejected under restricted loading.
- [#433](https://github.com/royerlab/agenticCRE/issues/433): relative clean-install work directories broke when subprocesses changed directory. The harness now resolves paths, retains evidence, and records the actual child runtime separately from the invoking interpreter.
- MPRA construction needs a separate Enformer initialization file. Both weight files now have immutable revisions and SHA256 pins; the native workflow downloads them explicitly, then loads and predicts offline. Missing, mismatched, duplicate, conflicting, or escaping auxiliary paths fail the acceptance check.
- Danio source provenance now rejects dirty, untracked, and ignored importable code. A private bytecode cache prevents an old source cache from changing a supposedly pinned runtime.

The final focused sets passed 24 loader/model-acceptance cases and 34
installation/schema/Danio cases. Additional real-version probes confirm Torch
2.5.1 + NumPy 1.26.4 restricted loading and rejection/restoration behavior
([output](torch251-numpy1264.txt)); Torch 2.4.1 preserves its legacy default
loader ([output](torch241-numpy1264.txt)), without claiming restricted-loading
support. The runnable [compatibility probe](probe_checkpoint_compat.py) records
its helper hash. The full Python 3.10/3.11/3.12 suites passed in
[CI run 37831005349](https://github.com/royerlab/agenticCRE/actions/runs/37831005349).
CI is rerun for the final evidence commit. The separate Claude review workflow
remains unavailable because its GitHub App returns 401; it is not counted as
passing review.

MPRA input was deterministic 200-base synthetic DNA; Danio used synthetic DNA
in a 524,288-base context. Raw reports preserve input hashes and numerical
checks. The Danio epoch-5 checkpoint was separately staged and verified as
SHA256 `e31a2f2c96da4f1e9493139847e40d2d91fd352e3825b9fbae5ab9d119d56642`.
Its corrected public download route was not part of this test.

Windows, CUDA/MPS inference, Mac DanioDecima, Borzoi, CATlas, human Decima,
reference-genome acquisition, biological benchmarks, and complete
LLM-driven discovery/design workflows are unqualified by these runs. No paid
design LLM or scheduler job was launched. Raw receipts keep original machine
paths as evidence; use the reproduction guide for portable commands. Model
weights and environments are not committed.
