# CREsted (DeepZebraFish) — OPTIONAL / PHASE 2 / ISOLATED

> **This directory is dormant by default.** It explores
> [CREsted](https://github.com/aertslab/crested) — specifically the pretrained **`DeepZebraFish`**
> chromatin-accessibility model — as an *alternative oracle* to Decima for zebrafish synthetic-CRE
> design. It is a **post-preprint, low-priority** effort and is intentionally **isolated from
> `main`**, which is expected to undergo many rounds of refactoring.

## Isolation contract

- **Gated off by default.** Nothing CREsted-related loads unless `AGENTICCRE_ENABLE_CRESTED=1`.
  With the flag unset (the default everywhere, including `main`), the MCP server is never built,
  `agenticcre.oracles.crested` and Keras are never imported, and no agent sees the tools.
- **No agent wiring.** The CREsted skill stays `status: not-yet-integrated`, and no agent tool
  list is edited until the PI explicitly graduates this work.
- **No default-env dependencies.** CREsted (Keras 3) lives in its **own** `crested` conda env
  (`scripts/envs/create_crested.sh`), separate from `gReLu`.

## Enabling it (for development on the `crested` branch only)

```bash
# 1. Build the separate env (one-time)
bash scripts/envs/create_crested.sh

# 2. Activate it and turn the flag on
conda activate crested
export AGENTICCRE_ENABLE_CRESTED=1
```

## Status

Design, decisions, phasing, and the sorted commit plan live in
[`docs/design/crested-oracle-integration.md`](../../docs/design/crested-oracle-integration.md).
Phase 1 = predict + in-silico-evolution design. Phase 2 = CREsted-accessibility vs
Decima-expression benchmark.
