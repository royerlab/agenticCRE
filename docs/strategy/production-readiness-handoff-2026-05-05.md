# Production-Readiness Handoff: Containerization + Eval Harness

**Date:** 2026-05-05
**Author:** assistant (handoff for Yang-Joon)
**Context:** Follow-up to the production-readiness review on `feat/agent-stream-repl-logdir`.
The review identified the two highest-leverage gaps for moving agenticCRE from
"HPC research prototype" to "deployable, regression-tested system": (1) container
image for single-GPU deployment, (2) automated eval harness on top of the existing
session artifacts.

## Scope

In scope:
- Container image (Docker + Singularity/Apptainer) for a single-GPU host, no SLURM.
- Eval harness on top of `tool_calls.jsonl`, `observation_log.jsonl`, trajectory CSVs.
- CI gates for both.

Out of scope (intentionally — these come later):
- Multi-tenant SaaS, web UI, billing, auth.
- Cloud-managed inference for Decima/CODA.
- Cross-organism deployment story (mammalian path is on its own track).

## Correction to prior assessment

The prior write-up listed "train or fine-tune one small model end-to-end" as a gap.
This is **incorrect**. AlphaGenome was fine-tuned on zebrafish data, and Decima was
re-trained on a separate dataset. Both qualify as end-to-end ML work. The actionable
follow-up is not "do this work" but "make the work discoverable":

- HuggingFace model card per checkpoint with training details, dataset, eval metrics.
- Public Colab/notebook reproducing the fine-tune at small scale.
- Brief preprint-style writeup or paper-supplement section.

This is independent of the two workstreams below but relevant to the career-positioning
thread of the prior conversation.

---

## Workstream 1 — Containerization (single-GPU)

### Goal

`docker run` (or `singularity run`) on any single-GPU host, with:
- `ANTHROPIC_API_KEY`
- mounted output directory
- (optional) mounted reference / checkpoint cache

…runs an end-to-end design task with no HPC, no `module load`, no SLURM.

Two flavors:
1. **Docker** for cloud GPUs (EC2 / GCP / Modal / Replicate / Lambda).
2. **Singularity / Apptainer** for non-Biohub HPC users (rootless).

### Friction inventory

Survey of `agenticCRE-main` showing what assumes the Biohub HPC:

| Friction | Where | Containerization fix |
|---|---|---|
| `module load anaconda; module load data.science` | `tests/run_e2e_slurm.sh`, `scripts/**/submit_*.sh`, several skills | Bake conda env into image; activate via `ENTRYPOINT` |
| `AGENTICCRE_EXECUTION_MODE=slurm` default | `src/agenticcre/sdk/execution.py` | Set `direct` in image; fail fast if `slurm` requested without `sbatch` |
| Hardcoded reference paths under `/hpc/reference/...` | `CLAUDE.md`, several tool modules | Introduce `AGENTICCRE_REFERENCE_ROOT`; document mount point |
| Decima/CODA checkpoints on `/hpc/scratch/...` only | `CLAUDE.md`, `coda_tools.py` | Mirror to HuggingFace; download-on-first-run with checksum |
| `genomepy` cache races, `~/.cache/genomepy` corruption | `feedback_no_rebase_active_jobs.md`, cross-locus work | Bake `GENOMEPY_CACHE_DIR=$TMPDIR/genomepy_$$` as default |
| gReLU + samtools + scipy + libstdc++ shimming | `feedback_slurm_libstdcpp.md`, `feedback_grelu_env.md` | Capture working env via `conda env export --no-builds`; pin gReLU < 1.0.10 |
| `bwrap` sandbox failures with skill `!backtick` prefetch | RHEL8-specific issue | Container is Ubuntu — issue disappears |

### Image design

Multi-stage Dockerfile (sketch — refine in `containers/Dockerfile`):

```dockerfile
# syntax=docker/dockerfile:1.6
# ---- Stage 1: CUDA + system deps ----
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04 AS base
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates build-essential \
        samtools tabix bcftools \
        wget bzip2 xz-utils \
    && rm -rf /var/lib/apt/lists/*

# ---- Stage 2: micromamba env ----
FROM base AS conda
RUN curl -L https://micro.mamba.pm/api/micromamba/linux-64/latest \
    | tar -xj -C /usr/local/bin/ bin/micromamba
ENV MAMBA_ROOT_PREFIX=/opt/micromamba
ENV PATH=/opt/micromamba/envs/agenticcre/bin:$PATH

COPY containers/environment-grelu.yml /tmp/env.yml
RUN micromamba env create -y -n agenticcre -f /tmp/env.yml \
    && micromamba clean --all --yes

# ---- Stage 3: app ----
FROM conda AS app
WORKDIR /opt/agenticcre
COPY pyproject.toml setup.py setup.cfg ./
COPY src/ ./src/
COPY data/ ./data/
COPY configs/ ./configs/
RUN pip install --no-deps -e .

VOLUME /data/reference
VOLUME /data/checkpoints
VOLUME /work/output

ENV AGENTICCRE_EXECUTION_MODE=direct \
    AGENTICCRE_REFERENCE_ROOT=/data/reference \
    AGENTICCRE_CHECKPOINT_ROOT=/data/checkpoints \
    AGENTICCRE_OUTPUT_DIR=/work/output \
    GENOMEPY_CACHE_DIR=/tmp/genomepy

ENTRYPOINT ["agenticcre"]
CMD ["--help"]
```

Capture the conda env from a known-good HPC shell:

```bash
# On HPC with working env
module load anaconda
conda activate gReLu
conda env export --no-builds --from-history \
    | grep -v '^prefix:' \
    > containers/environment-grelu.yml
# Manually pin: gReLU<1.0.10, pytorch CUDA build, genomepy, samtools
```

### Image targets

| Tag | Contents | Size | Use case |
|---|---|---|---|
| `agenticcre:cpu` | env without GPU PyTorch, no optimizers | ~1.5 GB | CI smoke tests, prediction-only collaborators |
| `agenticcre:gpu` | full env, no model weights | ~6–8 GB | Default — collaborators mount their own weights |
| `agenticcre:gpu-with-weights` | above + Decima zebrafish + CODA Malinois | ~12–15 GB | One-shot demos, Modal/Replicate Spaces |

Tag pattern: `ghcr.io/yangjun9095/agenticcre:<flavor>-<git-sha>` plus semver tags
on releases.

### Reference data + checkpoints

Don't bake into the default image. Provide a download script that uses `huggingface-cli`
and `genomepy`, and a `configs/checkpoints.yaml` with SHA256 checksums:

```bash
# scripts/setup/download_reference.sh
set -euo pipefail
DEST="${AGENTICCRE_REFERENCE_ROOT:-./reference}"
CKPT="${AGENTICCRE_CHECKPOINT_ROOT:-./checkpoints}"
mkdir -p "$DEST" "$CKPT"

# Zebrafish genome (~1 GB)
genomepy install GRCz11 --provider Ensembl --genomes-dir "$DEST/genomes"

# Decima zebrafish checkpoint (after upload)
huggingface-cli download czbiohub-sf/danioDecima-rep0 \
    --local-dir "$CKPT/decima"

# CODA Malinois — host on HF or S3 with public-read
curl -L "$CODA_URL" -o "$CKPT/coda/malinois.tar.gz"
tar -xzf "$CKPT/coda/malinois.tar.gz" -C "$CKPT/coda/"

# Checksum verification
python -m agenticcre.cli verify-checkpoints --root "$CKPT"
```

**Action items before container ships:**
- Upload Decima zebrafish checkpoint to a HuggingFace org (currently HPC-scratch-only).
- Upload AlphaGenome-zebrafish if you want others to reproduce that fine-tune.
- Add `configs/checkpoints.yaml` with SHA256 + size for each.
- Update `coda_tools.py` and `decima_tools.py` to read from `AGENTICCRE_CHECKPOINT_ROOT`.

### Singularity flavor

```bash
# Convert Docker → SIF
singularity build agenticcre_gpu.sif docker://ghcr.io/yangjun9095/agenticcre:gpu

# Run on a non-Biohub cluster
singularity run --nv \
    --bind /scratch/$USER/reference:/data/reference \
    --bind /scratch/$USER/checkpoints:/data/checkpoints \
    --bind /scratch/$USER/output:/work/output \
    --env ANTHROPIC_API_KEY="$ANTHROPIC_API_KEY" \
    agenticcre_gpu.sif stream "Design adaxial enhancer at 16hpf"
```

For HPC users who want SLURM-mode: keep `AGENTICCRE_EXECUTION_MODE=slurm` selectable
via env var; document that the host must have `sbatch` on `PATH`.

### CI gate

`.github/workflows/container-build.yaml`:

- Every PR: build `agenticcre:cpu`, smoke-test `agenticcre --version` and
  `agenticcre eval run --suite smoke` (CPU-only smoke task).
- Push to `main`: build `agenticcre:gpu`, push to GHCR, tag with commit SHA.
- Release tag: build `agenticcre:gpu-with-weights`, push with semver tag.

### Acceptance criteria

1. A collaborator with a single A100/H100, no HPC access, runs a complete design task
   in <2 hours from `docker pull` to design report.
2. Image is versioned (semver) and tagged with the git SHA.
3. README has a "Quick start (cloud GPU)" section with copy-pasteable invocation.
4. CI builds the CPU image on every PR; failure blocks merge.

### Effort estimate

- Dockerfile + env capture: 2 days
- Reference/checkpoint hosting + download script: 1 day
- CI integration + smoke test: 1 day
- Singularity validation on a non-Biohub cluster: 1 day
- Documentation + quick-start: 1 day

**Total: ~1 week of focused work.** Worth doing before NeurIPS submission so
reviewers can reproduce.

---

## Workstream 2 — Eval Harness

### Goal

Replace ad-hoc benchmark markdowns (`docs/research/MHB-benchmark.md` etc.) with a
programmatic harness:

- Fixed suites of design tasks run on demand and on every release.
- Each run produces a comparable artifact (metrics + cost + latency).
- Runs are diffed (regressions and improvements surfaced).
- Used for: paper figures, regression detection, model/prompt comparison.

### Why your current setup is 80% there

Already on disk per session:
- `tool_calls.jsonl` — every tool call with args, result, duration (M2 work).
- `observation_log.jsonl` — structured observation log.
- Optimization trajectory CSVs (`*_optimization.csv`).
- `DesignResult.scores`, `ReasoningTrace`.

Already documented:
- `docs/evaluation/scoring_rubric.md` (Likert + process-reward grounding).
- 8-way objective benchmark protocol (`MHB-benchmark.md`).
- Seed exploration baselines (`seed-exploration.md`).

What's missing is **a harness that consumes these and produces a structured comparison.**

### Layout

```
evals/
├── suites/
│   ├── smoke.yaml                       # 1 fast task for CI (~5 min CPU)
│   ├── zebrafish_canonical_v1.yaml      # 5 paper tissues × 1 task
│   ├── zebrafish_baselines_v1.yaml      # plain ISM, endogenous, agentic ablation
│   └── adversarial_v1.yaml              # prompt injection / tool abuse
├── tasks/
│   ├── mhb_specificity_basic.yaml
│   ├── adaxial_specificity_basic.yaml
│   └── ...
├── results/
│   └── run_2026-05-05_h100/
│       ├── metadata.json                # commit SHA, model, image tag, env
│       ├── per_task/
│       │   └── mhb_specificity_basic/
│       │       ├── design_result.json
│       │       ├── tool_calls.jsonl
│       │       ├── trajectory.csv
│       │       └── scores.json
│       └── summary.parquet              # one row per task
├── baselines/
│   └── zebrafish_canonical_v1/          # blessed run, checked into git
└── scorers/
    ├── quantitative.py                  # log_gap, motif count, off-target ratio
    ├── llm_judge.py                     # rubric-based qualitative scoring
    └── cost.py                          # tokens, GPU-minutes, wall-time
```

### Task spec

```yaml
# evals/tasks/mhb_specificity_basic.yaml
id: mhb_specificity_basic
version: 1
description: |
  Design a 200bp enhancer specific to the midbrain-hindbrain boundary at 16 hpf,
  insertion site pIGLET14a.
inputs:
  prompt: |
    Design an enhancer sequence specific to the midbrain-hindbrain boundary (MHB)
    at 16 hpf. Use insertion site pIGLET14a. Target sequence length 200bp. Run ISM
    optimization and return the best candidate with motif annotation.
  organism: zebrafish
  agent_options:
    confirm_design_plan: false       # eval mode: no human-in-the-loop
    max_tool_time: 1200
expected:
  log_gap_min: 1.0
  off_target_ratio_max: 0.3
  motif_count_min: 3
ground_truth:
  reference_seeds: [her5, en2a, pax2a]
  prior_best_log_gap: 2.184          # V8 record (en2a basin)
budget:
  max_wall_seconds: 7200
  max_tokens: 200000
  max_gpu_minutes: 60
scorers:
  - id: quant
    metrics: [log_gap, off_target_ratio, motif_count, length_compliance]
  - id: judge
    rubric: docs/evaluation/scoring_rubric.md
    judge_model: claude-opus-4-7
  - id: cost
    metrics: [input_tokens, output_tokens, wall_seconds, gpu_minutes]
```

### Suite spec

```yaml
# evals/suites/zebrafish_canonical_v1.yaml
id: zebrafish_canonical_v1
description: 5 paper tissue types, single task each, full ISM pipeline.
tasks:
  - mhb_specificity_basic
  - adaxial_specificity_basic
  - neuron_specificity_basic
  - lpm_specificity_basic
  - notochord_specificity_basic
defaults:
  organism: zebrafish
  insertion_site: pIGLET14a
  max_wall_seconds: 7200
```

### CLI

```bash
# Run a suite, write results under evals/results/<run_id>/
agenticcre eval run \
    --suite zebrafish_canonical_v1 \
    --output evals/results/run_2026-05-05_h100 \
    --concurrency 1                # single-GPU; bump on multi-GPU host

# Compare two runs
agenticcre eval compare \
    evals/baselines/zebrafish_canonical_v1 \
    evals/results/run_2026-05-05_h100 \
    --output evals/diffs/2026-05-05.md

# Summarize a single run (markdown table for paper / commit message)
agenticcre eval summarize evals/results/run_2026-05-05_h100
```

### Implementation sketch

New module: `src/agenticcre/eval/`

```python
# src/agenticcre/eval/runner.py
@dataclass
class TaskResult:
    task_id: str
    design_result: DesignResult
    scores: Dict[str, float]
    cost: CostBreakdown
    wall_seconds: float
    artifacts: Dict[str, Path]      # trajectory.csv, tool_calls.jsonl, ...
    passed: bool                    # all `expected.*` thresholds met

class EvalRunner:
    def __init__(self, suite: SuiteSpec, output_dir: Path):
        ...

    async def run(self) -> SuiteResult:
        results: list[TaskResult] = []
        for task in self.suite.tasks:
            r = await self._run_task(task)
            self._write_artifacts(task.id, r)
            results.append(r)
        self._write_summary_parquet(results)
        return SuiteResult(results=results, ...)

    async def _run_task(self, task: TaskSpec) -> TaskResult:
        # 1. Launch AgenticCREAgent with task.inputs
        # 2. Capture session dir; copy artifacts into per_task/<task_id>/
        # 3. Run scorers (quant, judge, cost)
        # 4. Check expected.* gates
        ...
```

Reuse what's already there:
- `AgenticCREAgent` for execution (no changes needed).
- `FileLoggingHooks` pointed at `evals/results/<run>/per_task/<task>/`.
- `DesignResult` schema for structured output.
- Scorers wrap existing tools (motif scanner, polygraph naturalness, decima predict).

### Comparison report format

`agenticcre eval compare` produces a markdown diff:

```
# Eval diff: baselines/zebrafish_canonical_v1 vs run_2026-05-05_h100

| Task                          | Δlog_gap | Δoff_target | Δjudge | Δcost  | Δwall  | Pass        |
|-------------------------------|----------|-------------|--------|--------|--------|-------------|
| mhb_specificity_basic         | +0.12    | -0.04       | +0.5   | +$0.31 | +2.1m  | PASS → PASS |
| adaxial_specificity_basic     | -0.34    | +0.08       | -1.0   | -$0.10 | -3.4m  | PASS → FAIL |
| neuron_specificity_basic      |  0.00    |  0.00       |  0.0   | +$0.02 | +0.5m  | PASS → PASS |
| ...

## Regressions (1)
- adaxial_specificity_basic: log_gap dropped 1.45 → 1.11; off_target_ratio 0.21 → 0.29.
  Trajectory: evals/results/run_2026-05-05_h100/per_task/adaxial_specificity_basic/trajectory.csv
  LLM judge note: agent stopped at round 60 instead of 100; fewer motifs preserved.

## Improvements (3)
- ...
```

PR CI integration (later): blessed baseline lives in `evals/baselines/`; PRs that
change >5% on any metric get an auto-comment with the diff.

### Cost & latency tracking

Currently no per-tool cost attribution. Add:

```python
# src/agenticcre/eval/cost.py
@dataclass
class CostBreakdown:
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    api_dollars: float                  # tokens × model rate
    gpu_minutes: float                  # SLURM seff or direct CUDA timer
    wall_seconds: float
    by_tool: Dict[str, ToolCost]        # per-tool breakdown
```

Sources already on disk:
- `tool_calls.jsonl`: `duration_ms` per tool.
- Anthropic SDK exposes per-message token usage via the response object — capture
  in `ReasoningCaptureHooks`.
- GPU minutes: `seff` for SLURM mode, direct `time.monotonic()` around tool call
  for `direct` mode.

### Initial suites — phased rollout

| Phase | Suite | Purpose | Week |
|-------|-------|---------|------|
| A | `smoke.yaml` | 1 task, 5-min budget, runs in CI on every PR | 1 |
| B | `zebrafish_canonical_v1.yaml` | Paper headline benchmark, 5 tissues | 2 |
| C | `zebrafish_baselines_v1.yaml` | Plain ISM (#67), endogenous (#68), agentic ablation (#69) | 3 |
| D | `cross_locus_v1.yaml`, `adversarial_v1.yaml` | Cross-locus, prompt injection, tool abuse | 4+ |

### Acceptance criteria

1. `agenticcre eval run --suite smoke` finishes in <10 min on a single GPU; exits 0.
2. CI runs `smoke` on every PR; failure blocks merge.
3. Paper figures (specificity tables, trajectory plots) regenerate from
   `evals/baselines/zebrafish_canonical_v1/` using the existing plotting scripts.
4. A new model or prompt change can be evaluated by running the suite twice and
   running `eval compare`.

### Effort estimate

- Eval runner + task loader + artifact capture: 3 days
- Scorers (quant, judge, cost): 2 days
- Compare/summarize CLI: 1 day
- Initial suites (smoke + zebrafish_canonical): 2 days
- CI integration: 1 day
- Backfill: re-run blessed baseline against current `main`: 1 day

**Total: ~2 weeks of focused work.**

---

## Joint deliverables

Both workstreams together unlock:

| Deliverable | Enabled by |
|---|---|
| Reproducible NeurIPS submission | Container + eval harness |
| External collaborator onboarding (Vera, others) | Container alone |
| Regression detection on prompt/model changes | Eval harness alone |
| "Production-grade" claim in CV / job apps | Both |
| Public demo (HF Spaces / Modal / Replicate) | Container + eval harness |

## Suggested order

1. **Week 1** — Container CPU + GPU images, weights uploaded to HF, smoke eval suite.
2. **Week 2** — `zebrafish_canonical_v1` suite + comparison CLI.
3. **Week 3** — Wire CI gates; backfill blessed baseline; write
   `docs/architecture/production-readiness.md` for the paper supplement.
4. **Week 4** (optional) — Public Modal or HF Spaces demo for the paper site.

This is roughly one calendar month of focused work. Doing it before NeurIPS
submission converts the perception of agenticCRE from "research prototype" to
"deployable, regression-tested system" — which is precisely the claim a reviewer
wants to verify.

---

## Open questions for follow-up

1. Where should the Decima zebrafish checkpoint live publicly? HF org `czbiohub-sf`?
2. Is the AlphaGenome-zebrafish fine-tune publishable under the same org, or is it
   tied to a separate license?
3. CODA Malinois is downloadable from `gs://tewhey-public-data/...` — re-host on HF
   for stability, or document the GCS path as canonical?
4. Eval harness LLM-judge model: `claude-opus-4-7` is the obvious default. Cap budget
   per judge call to avoid runaway cost on long trajectories?
5. Who pays for CI GPU time? GHCR builds are free; GPU smoke tests will need a
   self-hosted runner or a Modal/Lambda credit budget.

## Cross-references

- Prior production-readiness review: see conversation log on
  `feat/agent-stream-repl-logdir`, 2026-05-05.
- Competitive roadmap: `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`
  (P0.2 mentions skill matcher, observation log, synthesis MCP — those workstreams
  are complementary; this doc covers the deployment + eval gaps not addressed there).
- Architecture lessons: `docs/architecture/spatialagent-lessons.md`.
- Evaluation rubric (consumed by harness): `docs/evaluation/scoring_rubric.md`.
