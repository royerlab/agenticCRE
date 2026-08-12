# Mammalian Decima oracle — verification record

**Date:** 2026-08-10
**Worktree:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-human-mouse-v2` (branch `agent-human-mouse-v2`)
**Goal:** make `mammalian_predict(model="decima")` return real per-celltype human expression predictions **when called from the `gReLu` env**.

Status: **working.** Every number below is pasted from a real run; nothing is stubbed.

---

## 1. What was broken

| # | Bug | Evidence it was real |
|---|-----|----------------------|
| (a) | `_ensure_decima_env()` hard-compared `CONDA_DEFAULT_ENV == "gReLu-decima-hf"` and was called from `load()`. The MCP server runs in `gReLu`, so this always raised. | Confirmed: after `source scripts/activate_grelu.sh`, `CONDA_DEFAULT_ENV == 'gReLu'`. |
| (a′) | **Deleting the gate is not sufficient** — the blocker underneath it. `decima` is genuinely absent from `gReLu`. | `conda run -n gReLu python -c "import importlib.util; print(importlib.util.find_spec('decima'))"` → `None`. torch 2.6.0+cu124 in `gReLu` vs 2.13.0+cu130 in `gReLu-decima-hf`. Removing the gate only converts `DecimaEnvUnavailable` into `ImportError`. |
| (b) | `LightningModel.load_from_checkpoint()` passed no `weights_only`; torch ≥ 2.6 refuses `rep0.ckpt`. | Reproduced verbatim in a test: `UnpicklingError: Weights only load failed … Unsupported global: GLOBAL numpy.core.multiarray._reconstruct`. |
| (c) | `predict()` probed `predict_on_seqs` / `predict`; neither exists, so control fell to the `callable(model)` branch and died. | Against installed decima 0.7.2: `hasattr(LightningModel,'predict_on_seqs') = False`, `hasattr(LightningModel,'predict') = False`, `forward/load_safetensor/predict_on_dataset = True`. |
| (d) | `mammalian_tools.py` passed a bare ~200 bp string. Decima needs a 5-channel, 524,288 bp, **gene-anchored** tensor and predicts the anchored gene's expression. There was no way for a caller to name the anchor gene. | Model accepts `(1, 5, 524288)`; the tool had no such parameter. |

---

## 2. What changed

| File | Change |
|---|---|
| `src/agenticcre/oracles/_decima_worker.py` | **New.** Out-of-process worker: slim metadata read, gene-anchored 5-channel input construction, real `model(x)` forward, celltype resolution, aggregation. Stdlib-only at import time so it is safe to import from `gReLu`. |
| `src/agenticcre/oracles/mammalian_decima.py` | Cross-env bridge (`conda run -n gReLu-decima-hf python -m agenticcre.oracles._decima_worker`, JSON on stdin, sentinel-framed JSON on stdout). Default checkpoint → `rep0.safetensors`; `.ckpt` still selectable via a relaxed `weights_only` path. Real prediction API. `device` plumbed through. |
| `src/agenticcre/sdk/tools/mammalian_tools.py` | `mammalian_predict` gained `anchor_gene` (required for decima), `insert_offset_bp`, `device`, `checkpoint_filename`, `include_reference_delta`. |
| `src/agenticcre/mcp/mammalian_server.py` | Advertised the new Decima parameters in the tool schema. |
| `src/agenticcre/data/paths.py`, `configs/paths.example.yaml` | New keys `hg38_fasta`, `decima_metadata_h5ad`, `decima_env_name`. No absolute lab paths in shipped source (PR #200 convention). |
| `tests/unit/mammalian/test_mammalian_decima_loader.py` | **Rewritten** against the real API (see §5). |
| `tests/unit/mammalian/test_mammalian_tools.py` | Replaced the test that asserted the *bug* (`DecimaEnvUnavailable` from `gReLu`). |
| `tests/integration/test_mammalian_decima_smoke.py` | Added a real bridge smoke test. |
| `scripts/e2e-tests/mammalian_decima_bridge_smoke.py` | **New.** Reproduces everything in §3–§4. |

Design note: `load()` still raises `DecimaEnvUnavailable` outside the decima env — it is the *in-process* path and genuinely cannot work there. `predict()` is the env-agnostic entry point and bridges.

---

## 3. Deliverable 1 — per-celltype vector from the `gReLu` env

`python scripts/e2e-tests/mammalian_decima_bridge_smoke.py` (anchor `ALB`, 200 bp random element at −10 kb, CPU):

```
caller CONDA_DEFAULT_ENV = 'gReLu'
decima importable in caller = False

=== CONTEXT (gene-anchored 524,288 bp window) ===
  anchor_gene            ALB
  chrom                  chr4
  window_start           73233274
  window_end             73757562
  strand                 +
  tss                    73397114
  gene_mask_start        163840
  gene_mask_end          188208
  element_chrom_start    73387114
  element_chrom_end      73387313
  bases_changed          160
  expected_mismatch      160

=== DELIVERABLE 1: per-celltype vector ===
  n_tracks (raw model outputs) = 8856
  len(per-celltype vector)     = 201
  variance across cell types   = 0.270912
  stdev                        = 0.520492
  min / max                    = 0.066813 / 5.726177
  top 5 cell types:
      5.72618  hepatocyte
      2.31647  endothelial cell of hepatic sinusoid
      2.15212  kidney proximal convoluted tubule epithelial cell
      1.20783  Mueller cell
      1.16174  enterocyte
  bottom 5 cell types:
      0.07282  Plasma IgA
      0.07168  Treg cycling
      0.06977  NK
      0.06696  DC 1 cycling
      0.06681  Plasmablast
```

That the bridge really crossed envs (caller torch 2.6.0, worker torch 2.13.0):

```
PROBE: {'ok': True, 'op': 'probe', 'decima_version': '0.7.2',
        'torch_version': '2.13.0+cu130', 'cuda_available': False}
```

**Biological sanity check:** ALB (albumin) is the canonical hepatocyte marker, and `hepatocyte` comes out #1 of 201 with #2 also hepatic. A stub, a constant, or a mis-shaped input cannot produce this.

## 4. Deliverable 2 — named cell type + background

```
=== DELIVERABLE 2: named cell type 'hepatocyte' vs background ===
  TARGET     n=    8  mean=5.726177  std=1.427863  min=3.923686  max=8.614312
  BACKGROUND n= 8848  mean=0.451367  std=0.420952  min=0.007203  max=7.715117
  gap (T - B) = 5.274810
  target track indices = [5867, 5868, 5869, 5870, 5871, 5872, 5873, 5874]

=== edit is real (spliced vs reference) ===
  delta max_abs    = 0.020348
  delta target_mean= 0.013972043991088867
  REF  target mean = 5.712205
  ALT  target mean = 5.726177
```

Guard rails, all exercised live through the bridge (each **fails loudly** instead of silently returning a reference prediction or an empty selection):

```
A. Cell type 'cardiac muscle cell' does not match any of Decima's 201 cell_type labels.
   Decima uses a mixed atlas vocabulary, not the Census CL vocabulary.
B. Anchor gene 'MYOD1' is not among Decima's 18457 modelled genes …
   Closest available: ['YOD1', 'TMOD1', 'MYOZ1', 'MYOM1', 'MYOCD', …]
C. Element span chr4:72897114-72897313 falls outside the 524,288 bp window for ALB
   (chr4:73233275-73757562) … Decima would silently ignore it.
D. mammalian_predict(model='decima') requires anchor_gene=.
```

(C) matters most: `SeqBuilder.inject` only calls `warnings.warn` for an out-of-window variant and returns the window unchanged, so without this check an off-window splice yields a reference prediction mislabelled as an edit.

## 4b. A second anchor gene — and an honest negative

`--anchor-gene SFTPC --celltype "type II pneumocyte"`:

```
  top 5 cell types:
      1.16710  Cornified KC 1
      1.03139  Keratinocyte 5
      0.93117  Cornified KC 2
      0.60970  Sweat gland 2
      0.58206  ciliated cell
  TARGET     n=   51  mean=0.343307  std=0.117590
  BACKGROUND n= 8805  mean=0.143191  std=0.159153
  gap (T - B) = 0.200116
```

SFTPC is the canonical AT2 marker, so ideally `type II pneumocyte` would rank first. It is enriched 2.4× over background but is **not** top-ranked. Cause, from `metadata.h5ad` `.var`:

```
  ALB     pearson=0.6221    SFTPC   pearson=0.1283
  dataset-wide pearson: median=0.6831 q25=0.5277 q75=0.8055
```

Decima models SFTPC poorly (held-out r = 0.128, below the 25th percentile). This is a property of the anchor gene, not of the pipeline. The oracle now surfaces it rather than letting a caller read the ranking at face value:

```
ALB:   pearson=0.6221 low_conf=False
SFTPC: pearson=0.1283 low_conf=True
   WARN: SFTPC has held-out pearson 0.128, below the dataset 25th percentile (0.528).
         Decima predicts this gene poorly, so the cell-type ranking may be unreliable.
```

**Rule of thumb: check `anchor_gene_pearson` before trusting a ranking.**

---

## 5. Deliverable 3 — the mutation test

The old test file defined a `FakeModel` with a `predict_on_seqs` method — something the real library has **never** had. That fake is precisely why four breakages shipped green. The rewrite asserts against the real API and uses **booby-trapped** doubles: `RecordingModel.predict_on_seqs` / `.predict` raise `AssertionError` if anything touches them, and `TorchStrictLightningModel` reproduces the genuine torch ≥ 2.6 unpickling failure. A contract test asserts the absent methods directly on the installed library.

### Mutation 1 — re-add the `predict_on_seqs` probe → RED

```
######## MUTATION 1: predict_on_seqs probe re-added -> EXPECT RED ########
E  agenticcre.oracles.mammalian_decima.DecimaEnvUnavailable: Failed to predict … Original error:
   predict_on_seqs() does not exist on decima 0.7.2 LightningModel. Production code must not probe for it.

FAILED tests/unit/mammalian/test_mammalian_decima_loader.py::test_forward_feeds_five_channel_524288_tensor
FAILED tests/unit/mammalian/test_mammalian_decima_loader.py::test_predict_runs_in_process_without_probing_predict_on_seqs
FAILED tests/unit/mammalian/test_mammalian_decima_loader.py::test_predict_reference_window_when_sequence_is_none
3 failed, 24 passed, 1 skipped in 3.88s
```

Restored → GREEN:

```
######## MUTATION 1 RESTORED -> EXPECT GREEN ########
s...........................                                             [100%]
27 passed, 1 skipped in 3.39s
```

### Mutation 2 — revert to plain `load_from_checkpoint` → RED

```
######## MUTATION 2: plain load_from_checkpoint -> EXPECT RED ########
src/agenticcre/oracles/_decima_worker.py:84: in _load_model
    model = LightningModel.load_from_checkpoint(checkpoint_path)
E  _pickle.UnpicklingError: Weights only load failed. WeightsUnpickler error: Unsupported global:
   GLOBAL numpy.core.multiarray._reconstruct was not an allowed global by default.

FAILED tests/unit/mammalian/test_mammalian_decima_loader.py::test_load_model_uses_load_safetensor_for_safetensors
FAILED tests/unit/mammalian/test_mammalian_decima_loader.py::test_ckpt_load_relaxes_weights_only_guard
2 failed, 25 passed, 1 skipped in 3.30s
```

Restored → GREEN:

```
######## MUTATION 2 RESTORED -> EXPECT GREEN ########
s...........................                                             [100%]
27 passed, 1 skipped in 3.73s
######## confirm no mutation markers remain ########
none
```

---

## 6. Deliverable 4 — pytest baseline vs after

Baseline established by stashing the working tree back to HEAD and running the suite the same way (my first baseline reading was not reproducible, so it was re-derived rigorously):

```
### TRUE BASELINE (HEAD, working tree stashed) ###
(no tracked modifications - clean HEAD)
1137 passed, 24 warnings in 209.18s (0:03:29)
```

After (deterministic across three runs; the first two predate the §7 `forward()` fix):

```
--- run 1 ---
1156 passed, 1 skipped, 25 warnings in 203.78s (0:03:23)
--- run 2 ---
1156 passed, 1 skipped, 23 warnings in 208.06s (0:03:28)

=== FINAL FULL UNIT SUITE (post-fix) ===
1158 passed, 1 skipped, 25 warnings in 203.86s (0:03:23)
```

Collection: 1137 → 1159 = **+22**, matching the tests added (+19 loader API rewrite, +1 tools, +1 anchor-gene confidence, +1 batched-output regression). **Zero regressions; zero failures.**

The live ALB prediction is byte-identical before and after the `forward()` fix (`hepatocyte 5.72618`), confirming the fix is behaviour-preserving on the supported path.

The 1 skip is `test_real_decima_lightningmodel_has_no_predict_on_seqs` (`importorskip("decima")`, unavailable in `gReLu`). Its assertions were verified directly in the decima env:

```
CONTRACT CHECK against installed decima 0.7.2:
  hasattr predict_on_seqs   = False
  hasattr predict           = False
  hasattr forward           = True
  hasattr load_safetensor   = True
  hasattr predict_on_dataset= True
```

`flake8` on all changed files: clean (exit 0).

---

## 6b. One extra defect found and fixed during self-review

My own first draft of `forward()` reduced the model output with
`while y.ndim > 1: y = y.squeeze(-1) if y.shape[-1] == 1 else y.squeeze(0)`.
`squeeze(0)` is a **no-op** when dim 0 is not 1, so a batched `(B>1, n_tasks)`
tensor spins forever. Confirmed empirically rather than argued:

```
$ timeout 10 python -c "... while y.ndim > 1: ..."   # y = torch.zeros(3, 12, 1)
terminated after 5000001 iterations, shape (3, 12)
exit=124 (124 == timed out == confirmed infinite loop)
```

Unreachable today (the helper always feeds batch=1), but a live trap for the
batching work in limitation #2. Replaced with an explicit reduction that raises
`DecimaWorkerError`, covered by
`test_forward_rejects_batched_output_instead_of_hanging`.

## 7. Known limitations

1. **CPU only, so far.** Model load 5.7 s, metadata 2.7 s, one forward ~16 s; a single bridged prediction is ~60 s wall clock. Fine for prediction, unusable for ISM. `device="cuda"` is plumbed through but was **not** exercised on a GPU node in this session.
2. **One subprocess per sequence.** `predict()` with a list spawns a worker per sequence, reloading the 188 M-param model each time. An optimizer inner loop needs a batched/persistent worker (`SeqDataset.from_one_hot` + `predict_on_dataset`, or a long-lived worker process).
3. **`mammalian_optimize(model="decima")` still raises `NotImplementedError`** — unchanged, out of scope here.
4. **Census → Decima label resolution does not exist yet.** Decima's 201 labels are a mixed vocabulary (CL-canonical, atlas-native, informal) with no ontology-term column; `cardiac muscle cell` and `cardiomyocyte` both miss. Currently the tool fails loudly with near candidates. A real resolution layer is follow-up work.
5. **Human only.** `SUPPORTED_GENOMES = {"hg38"}`; mouse continues to route to gReLU Borzoi.
6. **Anchor-gene quality varies a lot** (§4b). Low-pearson anchors give unreliable rankings; the warning flags them but nothing blocks the call.
7. **Machine-local setup required:** `configs/paths.yaml` (git-ignored) supplies `hg38_fasta`, since genomepy here has only GRCz11/danRer11 and the default `genome="hg38"` would trigger a UCSC download. `metadata.h5ad` (3.27 GB) is auto-discovered in the HF cache.

## 8. Reproduce

```bash
source scripts/activate_grelu.sh /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-human-mouse-v2
python scripts/e2e-tests/mammalian_decima_bridge_smoke.py                     # ALB / hepatocyte
python scripts/e2e-tests/mammalian_decima_bridge_smoke.py \
    --anchor-gene SFTPC --celltype "type II pneumocyte"
TEST_MODE=fast python -m pytest tests/unit/mammalian -q
```
