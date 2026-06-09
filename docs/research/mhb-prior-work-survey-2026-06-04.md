# Prior Work Survey: Zebrafish MHB (~16hpf) Synthetic Enhancer Design

Repo: `royerlab/agenticCRE` (remote `git@github.com:royerlab/agenticCRE.git`)
Main worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE` (branch `main`, HEAD `60d19a9`)
Survey date: 2026-06-04. Read-only; nothing was modified.

---

## 1. Overview

The midbrain-hindbrain boundary (MHB) at 16hpf is the project's **anchor target** — the single most-studied tissue across the whole repo and the planned worked example for the NeurIPS 2026 manuscript (Figures 2/3). Across ~Feb–May 2026, MHB@16hpf was used to:

- establish the **canonical objective** (`log_gap`, best for lightsheet imaging) via an 8-way benchmark,
- run **seed exploration**, **multi-objective Pareto sweeps**, **cross-locus** comparison, **AutoDesign** (LLM-guided ISM), and **DanioCell temporal** designs,
- aggregate **146 candidate sequences** and select **3 wet-lab picks** (handoff to Vera Janssen), and
- demonstrate the **agent end-to-end** (M6 canonical demo) and the **biologist discovery** workflow.

**Canonical cell-type label as the predictor sees it:** `midbrain hindbrain boundary` (with a space, no hyphens) = DanioDecima/Zebrahub task id 71 at 16hpf, sample_count 667 (per `data/decima_all_tasks.csv`). The user-facing string "MHB" resolves to this; the agent self-corrects `MHB`→`midbrain hindbrain boundary` at runtime (proven in M6 demo). DanioCell checkpoint uses the hyphenated `midbrain-hindbrain boundary` and bins 16hpf into the 14–21hpf group.

**The single most complete run to reproduce:** the `pareto-master-mhb` branch (worktree `agenticCRE-pareto-mhb`, commit `ca0e247`, merged via PR #110, 2026-05-05). It has the 146-candidate master Pareto pipeline plus the 3 committed wet-lab picks with full sequences + scores.

---

## 2. Timeline of MHB work (PRs)

| PR | Date merged | Branch | What it did for MHB |
|----|-------------|--------|---------------------|
| #16 | 2026-02-26 | `feature/mathias-checkpoint-exploration` | Reproduced Mathias' greedy ISM for `midbrain_hindbrain_boundary` @16hpf, Hamming=0, 0.014% spec diff. **Canonical seed42/simple baseline: T=4.94, B=2.34, spec=2.60.** This is pick1's lineage. |
| #18 | 2026-02-28 | `seed-seq-init` | MHB seed exploration: 13 random + 3 endogenous (sox19a/mbd3b/si:ch211-212k18.5). seed=42 champion; MHB CV=21% (harder/higher-variance than adaxial 8.4%). Endogenous plateau early; random overtake by round 50–100. |
| #19 | 2026-02-28 | `obj-functions` | 5-way objective benchmark on MHB (simple/similarity_weighted/min_gap/hybrid_ratio/two_phase). |
| #24 | 2026-03-03 | `obj-functions` | **8-way MHB benchmark** (added bent_min_gap/bent_mean_gap/bent_offtarget_gap/log_gap). **log_gap wins for imaging** (4/24 off-targets >50%). `docs/research/MHB-benchmark.md`. Made per-celltype profile analysis mandatory. |
| #28 | — | `obj-functions` | Publication figures for the 8-way MHB benchmark (figures-only). |
| #43 | 2026-03-17 | `obj-functions` | **Flipped global default `objective_mode` simple→log_gap** as a direct consequence of the MHB benchmark. |
| #52/#72/#74/#82 | 2026-03-24 → 04-13 | `auto-design` | **AutoDesign V3–V9** (LLM outer loop + ISM inner). en2a/pax2a/her5 basins. V8 record log_spec=2.184 (en2a). **her5 basin → wet-lab pick3.** PR #82: AdaLead post-ISM is a NEGATIVE result. |
| #73/#87 | 2026-03-26 / 04-22 | `seed-exploration-pareto` | **Multi-objective Pareto sweep: 20 seeds × 4 objectives = 80 ISM runs** on MHB. log_gap reveals a genuine 2D Pareto front (~50% Pareto-optimal). Source of grammar-leader pick2 (ISMps-simple-seed_888). |
| #80 | 2026-04-06 | `cross-locus-comparison` | 8 seeds × 3 loci × 2 celltypes (MHB+adaxial) = 48 ISM runs. Scores consistent (~0.2 spread) but sequences diverge to ~54% identity; rankings don't transfer. **Always optimize at intended insertion site.** pIGLET log_gap is mechanically inflated — never compare cross-locus log_gap directly. |
| #101/#102 | 2026-05-04/05 | `peaks-parts-list` | 7-tissue ATAC→Decima validation. **MHB endogenous peaks near 0 (Zebrahub) to −0.6/−1.5 (DanioCell).** Confirms ATAC specificity ≠ Decima expression specificity. Establishes biological floor T≈0.2. |
| #108 | 2026-05-05 | `feat/m6-zebrafish-e2e-2026-05-04` | **Canonical MHB E2E agent demo (job 32058696, L40S, 2:04 wall).** Agent self-corrects MHB→"midbrain hindbrain boundary". Stopped at AskUserQuestion gate (pre-`--no-confirm`). |
| #110 | 2026-05-05 | `pareto-master-mhb` | **THE wet-lab handoff.** 146 candidates × 4 schemes, master Pareto + custom MHB-grammar score, **3 wet-lab picks.** `docs/analysis/pareto_master_mhb.md`. |
| #133 | 2026-05-10 | `docs/canonical-m6.3-bundle` | Committed the M6 reasoning-trace bundle (job 32058696). |
| #138 | 2026-05-17 | `ISM-design-daniocell` | **DanioCell temporal MHB design.** Added `temporal_log_gap` + `baseline_temporal_log_gap`. Two picks here optimize at **48–58hpf** (temporal sweet spot), NOT 16hpf. OTX2 confirmed. |
| #166 | 2026-05-27 | `biologist-peaks-distal` | **Biologist discovery workflow** on MHB. `peaks_from_de_genes` + `score_motif_windows`. Recovers the pax2a-anchored MHB panel (chr13 −4.1kb + −2.2kb), Jaccard 0.81/0.92. Most recent + most agent-native MHB run. |

No standalone "MHB" GitHub Issue exists — MHB is embedded inside scientific sprint issues #66 (wet-lab handoff), #68 (endogenous baseline), #79 (AdaLead). No OPEN PR concerns MHB (#178 is a stale-test fix).

---

## 3. Key docs (all on `main` unless noted)

- `docs/analysis/pareto_master_mhb.md` — master Pareto methodology (NOTE: describes method only; the realized 3 picks live in worktree artifacts, not in this .md).
- `docs/research/MHB-benchmark.md` — 8-way objective benchmark; **the reference for why log_gap.**
- `docs/lessons/objective-function-evaluation-protocol.md` — mandatory per-celltype profile rule (bent_mean_gap failure case).
- `docs/research/objective-function-for-lightsheet.md` — log_gap + 2–3× concatenation (600bp) recipe.
- `docs/design/pareto-analysis-mhb.md` (PR #73) — 20×4 sweep; bright-leaky vs dim-specific strategies.
- `docs/research/seed-exploration.md` (PR #18) — 16-condition MHB seed study.
- `docs/design/cross-locus-ism-comparison.md` (PR #80) — chr4 vs pIGLET14a/24b.
- `docs/research/motif-scan-mhb.md` — SOX 4.0x (8/8), HMX, TCF/LEF MHB grammar.
- `docs/design/ISM-design-daniocell.md` (PR #138) — temporal MHB.
- `docs/research/biologist-peaks-distal-{agent-trace,daniodecima-validation,mhb-validation,pareto-overlay}.md` (biologist worktree) — most recent MHB validation.
- `docs/auto-design/STATUS.md` (auto-design worktree) — AutoDesign V1–V9 findings.
- `_archive/scripts-2026-05/auto-design/task_mhb.txt` — AutoDesign strategy prompt + **best-known prior result table** (log_gap+seed42 → log_gap 1.18, T/B 3.0x, 3/24 off-targets >50%).
- `configs/eval_targets/01_mhb_16hpf.yaml` — **the machine-readable canonical MHB target spec** (see §4).
- `configs/constructs.yaml` lines 56–61, 98–100 — MHB_default insertion site + EBFP/UTR defaults.

---

## 4. Canonical MHB target spec (for reuse by a fresh run)

From `configs/eval_targets/01_mhb_16hpf.yaml` (verified verbatim) + `configs/constructs.yaml` + MHB-benchmark.md:

| Field | Canonical value | Notes |
|-------|-----------------|-------|
| celltype (predictor label) | **`midbrain hindbrain boundary`** | space, no hyphen; DanioDecima task id 71, 667 cells. User "MHB" resolves to this. DanioCell uses hyphenated form, 14–21hpf bin. |
| timepoint | **`16hpf`** | id71=16hpf; also id98=19hpf, id126=24hpf; no MHB-proper at 10hpf (id7 is "midbrain neural keel"). |
| insertion site | **`pIGLET14a` (chr14:32826253) preferred** in the eval spec; **`MHB_default` (chr4:29480218) is the actual locus of all 3 committed picks** and the registry default. | acceptable alts: pIGLET24b (chr24:26386749), MHB_default. **DISCREPANCY — must pick one explicitly; cross-locus seqs diverge ~54%.** |
| fluorescent protein / cargo | **EBFP** (registry default, 720bp cargo) | Not encoded in picked3.fasta — registry default applies. For EBFP pass neither `fp_name` nor `cargo_seq`. |
| objective mode | **`log_gap`** (ratio_epsilon = 0.1) | Proven best for lightsheet imaging. AutoDesign task used eps=0.01. |
| element length | **200bp** | |
| optimizer | **ISM** (greedy) | SA/AdaLead acceptable; AdaLead post-ISM is a negative result. |
| seed strategy | **random, n≥5**; seed=42 is the MHB champion | Endogenous seeds: sox19a, mbd3b, si:ch211-212k18.5 (+ her5/pax2a/en2a/fgf8a/gbx2/otx2b/pax5 in AutoDesign). |
| iterations | 100 (patience 50, min_improvement 0.001) | |
| QC | motif_scan + polygraph_ood | |
| checkpoint | Zebrahub-Decima `decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0`; window=524288, offset=163840 | DanioCell alt: `daniocell_experiments_20260406_114453` (needs V3-schema PYTHONPATH shadow). |

**Sanity-check numbers for a re-run:** seed42/simple optimum = T 4.94 / B 2.34 / spec 2.60. Expected neural off-target leakers: telencephalon (~88%), neural tube (~65%), spinal cord neural tube (~63%), trigeminal placode, diencephalon, rhombomere 1–4. **Endogenous T-ceiling ≈ 0.2; synthetic ISM/AutoDesign T ≈ 7.0 (~30×)** — do NOT flag low endogenous T as failure.

### The 3 wet-lab picks (verified verbatim from picked3.fasta / picked3_summary.csv)

All 200bp, locus=MHB_default (chr4:29480218):

- **pick1 ISM-random_seed42** (Pareto-optimal, T=4.9402, B=2.3430, simple_gap=2.5973, log_gap=0.7242, mhb_score=−2.5):
  `GGCCAAAGGCCGGAACTTTTCACTTCCTCCAGCCTATAAAAGCTTTTGGCGCCTTTGAGAGGAGATTGTCCCTCACCTTTGTCTTGCCTCTTGCAGCTCATCCTCCCGCGAACCGTAGTACACAATAATGCAAAGAAAGATAAAGGGGATGGAAGAGAACTATTCATCGATAGCGCGGACAGCACCCCTGGGACGCTTAG`
- **pick2 ISMps-simple-seed_888** (MHB-grammar leader, T=3.1160, B=1.4477, simple_gap=1.6683, log_gap=0.7314, mhb_score=22.5, 14 positive / 0 anti):
  `GTCCCTTGCAGCACAACAAAGAGGGTAACTGAGTAACCGGATGTGGGGCCCCCTGGACAGGGTCTCCTTTGTCCTAAGTAAGAGAGGAGGCCCATGCGAATTGAGTTAGCTGAAGCAAGGGTTGCACGCGTTGAATCCCTCCTTGAGCTCGTACTATGGAAAAGACTAATACAAACAGATGGTAAGATTGACTATACCTA`
- **pick3 AD-exploit-her5_c1_C** (AutoDesign her5 basin, T=2.8507, B=1.0334, simple_gap=1.8173, log_gap=0.9569, mhb_score=19.0, 12 positive / 0 anti):
  `ATTGGTCAAAGGTCGCGCGCCCGGAGACCCTCTTCTATTCATGTGGAATGTTGGGGCTAAGTGCTTCTATCATAGGACACATGAGCTCTCAAGTGATGCTCTACATCCCAGTTCTGGAGGAGGGCTTACCCACATTTAGCGCAGCATCTGCTGAGTCAACAATGGACCCAAGGACCACAAGAACGGTAAGAACCATGCGT`

Path: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-pareto-mhb/analysis/pareto_master_mhb/picked3/picked3.fasta` (also on `main` at `analysis/pareto_master_mhb/picked3/`). MHB-grammar score = positive MHB-activator motif families (PAX +3, MEIS/PKNOX +2, HES/BHLHE/HEY/NEUROD +2, LEF/TCF +1.5, etc.) minus anti (HOX/CDX, GATA, IRF/NFKB).

---

## 5. Branches / Worktrees (MHB-relevant; all checked out at sibling paths)

| Worktree | Branch | HEAD | Status / MHB content |
|----------|--------|------|----------------------|
| `agenticCRE-pareto-mhb` | `pareto-master-mhb` | `ca0e247` | **Master Pareto, 146 candidates, 3 picks.** Merged (PR #110). 3 UNTRACKED files: `master_pareto_picked3.{png,pdf}` + `scripts/pareto_master_mhb/08_master_scatter_picked3.py`. |
| `agenticCRE-auto-design` | `wip/v9-archive` | `8c967ae` | AutoDesign V5–V9, her5/en2a/pax2a basins. 1 unique commit (V9 archive). `auto_design/v9/phase1/her5/summary.json` = pick3 lineage. |
| `agenticCRE-seed-exploration` | `seed-exploration-pareto` | `4d4a8ab` | 16-condition seeds + 80-task sweep. Merged (#73/#87). `scripts/seed_exploration/endogenous_sequences.json`. |
| `agenticCRE-biologist-peaks-distal` | `biologist-peaks-distal` | `71d8b14` | **Most recent MHB run (2026-05-27).** 4 unique post-merge commits. Live biologist agent + DanioDecima validation + reasoning-trace HTML. |
| `agenticCRE-ISM-design-daniocell` | `ISM-design-daniocell` | `328c595` | Temporal MHB (48–58hpf picks), HOCOMOCO rescore, MHB PPTX deck. 1 unique commit (PPTX). |
| `agenticCRE-design-seq-examples` | `design-seq-examples` | `eb94cec` | Holds canonical MHB E2E agent driver. Merged, clean. |
| `agenticCRE-m6.3-canonical` | `chore/m6.3-canonical-run` | `7c2aa13` | **Most polished agent launcher** (`scripts/m6_canonical/{run_canonical_demo.py,submit_m6.sh}`). |
| `agenticCRE-m6.3-bundle` | `docs/canonical-m6.3-bundle` | `7ebddbe` | Recorded MHB agent reasoning-trace bundle `examples/canonical_mhb_3seeds/m6_run_32058696/`. |
| `agenticCRE-eval-v2` | `docs/eval-v2-hard-benchmark` | `fba4817` | `scripts/mhb_design_fixed_v2.sh` — clean direct-tool SLURM runner with checkpoint + libstdc++ fix baked in. |
| `agenticCRE-eval-plan-quality` | `eval-plan-quality` | `01e698a` | AdaLead 80-seed MHB benchmark (negative result, Issue #79); `program_mhb.md`. |
| `agenticCRE-peaks-parts-list` | `peaks-parts-list` | `f29e9ea` | MHB ATAC→Decima negative result. |
| `agenticCRE-manuscript-drafts` | `manuscript-drafts` | `3892e5e` | MHB as paper Figure 2/3. (Separate `agenticCRE-manuscript` LaTeX repo is NOT in `git worktree list`.) |

`obj-functions` (origin of MHB-benchmark.md) is merged with no live worktree.

---

## 6. Designed sequences & wet-lab picks (artifact inventory)

- **3 final picks** + motif maps: `agenticCRE-pareto-mhb/analysis/pareto_master_mhb/picked3/` (picked3.fasta, picked3_summary.csv, per-pick motif_map PNG/PDF). Mirrored on `main`.
- **146-candidate master set**: `agenticCRE-pareto-mhb/analysis/pareto_master_mhb/` — manifest.csv (146 rows), metrics.csv (simple_gap/log_gap/Pareto flags), all_seqs.fasta, top5_log_gap.fasta, top5_simple_gap.fasta. Scheme split: 57 AutoDesign / 80 ISM-pareto-sweep / 16 ISM-locus / 8 ISM. Highest raw T=7.22 (ISMps-target_only-seed_42). **Caveat: background means are NOT 16hpf-only (mean over ~28 ct × timepoints).**
- **AutoDesign per-gene seeds**: `agenticCRE-auto-design/auto_design/v9/{phase1,exploit,exploit2}/<gene>/summary.json` + trajectory.csv. her5/pax2a/en2a/fgf8a/gbx2/otx2b/pax5/wnt1. V5–V8 best in `auto_design/v{5..8}/best_sequence.fasta`.
- **Plain ISM trajectories** (pick1 source): `agenticCRE/results/seed-exploration-mhb/{random_seed42,...,endogenous_sox19a,...}/`.
- **AdaLead benchmark**: `agenticCRE-pareto-mhb/auto_design/benchmark/ism_adalead_mhb/pareto80_sequences.json` (80 seqs, negative result).
- **Endogenous baseline** (14 candidates, DanioDecima-scored, T-ceiling ~0.2): `agenticCRE-biologist-peaks-distal/analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/decima_candidates_daniocell.csv`; pax2a report `biologist_report_mhb_pax2a_validation.json`.

---

## 7. How the agent was run for MHB design

There are three layers, in increasing autonomy:

**(a) Direct tool call (no LLM)** — `scripts/mhb_design_fixed_v2.sh` (on `main` and `eval-v2`): inline python `handle_tool_call('decima_optimize', {target_celltype:'midbrain hindbrain boundary', timepoint:'16hpf', objective_mode:'log_gap', element_length:200, max_iterations:100})` then `decima_predict`. SLURM: gpu/1/4cpu/32G/4h. Sets `DECIMA_CHECKPOINT_DIR` to the Zebrahub checkpoint; `module load anaconda` (NOT data.science) + `LD_LIBRARY_PATH=$CONDA_PREFIX/lib`. Output: `results/mhb_design_session_<jobid>/`.

**(b) AgenticCREAgent end-to-end** — two drivers:
- `scripts/e2e-tests/mhb_design_agent.py` (main): GOAL prescribes `decima_filter_tasks → decima_optimize_seeds(target_celltype='midbrain-hindbrain boundary', timepoint='16hpf', objective_mode='log_gap', seeds=[{max_iterations:100},{max_iterations:50},{max_iterations:50}]) → motif analysis → decima_predict → report`. SLURM wrapper `run_mhb_e2e.sh` (cpu coordinator 2cpu/8G/10h; AGENTICCRE_EXECUTION_MODE=slurm; AGENTICCRE_SLURM_OUTPUT_DIR=shared NFS; unset CLAUDECODE).
- **`agenticCRE-m6.3-canonical/scripts/m6_canonical/run_canonical_demo.py` + `submit_m6.sh` (cleanest/most reusable).** DEFAULT_PROMPT (verified): *"Design a midbrain-hindbrain-boundary (MHB) enhancer for zebrafish at 16 hours post fertilization. Target ~200bp. Use whichever objective and seed strategy you judge most appropriate, citing the domain context for your reasoning. After optimization, validate with motif scanning + Polygraph OOD + the QC framework, then call report_subagent and verification_subagent..."*. `submit_m6.sh`: gpu/1/4cpu/32G/8h, **AGENTICCRE_EXECUTION_MODE=direct** (already on GPU), env knobs `M6_ISM_ROUNDS` (1 smoke / 100 paper / 0 skip), `M6_CONFIRM=0`, `M6_CLARIFY=0`, `M6_MODEL=claude-sonnet-4-5`. Does NOT `module load data.science` (avoids GLIBCXX clash).
- CLI equivalent: `agenticcre design "Design a midbrain-hindbrain-boundary (MHB) enhancer for zebrafish at 16hpf, ~200bp" -o zebrafish -e direct`.

**CRITICAL gotcha:** in `query()` one-shot/batch mode, `AskUserQuestion` returns empty, so the DESIGN_PLAN_CONFIRMATION / clarification gates halt the agent before ISM (proven by job 32058696, which called only ToolSearch/decima_filter_tasks/decima_list_celltypes/decima_filter_tasks). You MUST pass `--no-confirm --no-clarify` (i.e. `AgenticCREAgent.run(confirm_design_plan=False, clarify_at_start=False)`).

`AgenticCREAgent.run` signature: `run(goal, organism='zebrafish', model='claude-opus-4-7', verbose=True, log_dir=None, max_turns=50, cli_path=None, confirm_design_plan=True, clarify_at_start=True)`. `decima_optimize` defaults (`src/agenticcre/sdk/tools/decima_tools.py:289`) are already MHB-appropriate: timepoint='16hpf', element_length=200, max_iterations=100, objective_mode='log_gap', cargo=EBFP, patience=50.

**(c) Biologist sub-agent discovery (pre-ISM)** — `agenticCRE-biologist-peaks-distal/scripts/biologist_peaks_distal/02_run_biologist_only.py`: `AgenticCREAgent.run(model='claude-sonnet-4-6', max_turns=12, confirm_design_plan=False, clarify_at_start=False)`. Biologist sub-agent is hard-wired to opus-4-7 in `sdk_agents.py`. Produces a BiologistReport of 10–20 endogenous-anchored candidates via `peaks_from_de_genes` + `score_motif_windows`. Deliberately stops before ISM.

**(d) AutoDesign (LLM proposes a STRATEGY, not a sequence)** — `agenticCRE-auto-design/scripts/auto-design/` (fanout_run.sh, agent_loop.py); task spec `_archive/scripts-2026-05/auto-design/task_mhb.txt`. Requires `OPENROUTER_API_KEY`.

---

## 8. How reasoning traces are captured & rendered

**Pipeline (`src/agenticcre/hooks.py`):** `FileLoggingHooks.start_session()` (line 487) creates `<log_dir>/session_YYYYMMDD_HHMMSS_<id>/`, writes metadata.json, and sets `os.environ['AGENTICCRE_SESSION_DIR']` (line 507) so the in-process `record_step` MCP tool writes into the same dir. `end_session()` (line 620) saves the trace, finalizes per-role logs, and **auto-runs `agenticcre review`** (`review_session`, line 672).

**Two trace formats coexist:**
1. **`observation_log.jsonl` (the primary substrate)** — one record per tool call: `{step, timestamp, tool, args_summary, reasoning, risk_tier, success, duration_s, result_summary, artifacts, agent_role, agent_id}`. The `reasoning` field is the LLM's verbatim text/thinking captured from the AssistantMessage TextBlock/ThinkingBlock preceding the ToolUseBlock (`agent.py` `_process_message`).
2. **`ReasoningTrace` (legacy)** — ReasoningStep dataclasses → `reasoning_trace.json`, `transcript.md`, `methods_summary.md`. Partly degraded in `query()` mode (transcript shows "Reconstructed from message stream (IPC hooks inactive)"); `rebuild_from_tool_calls()` is the IPC-free fallback.

**Sub-agent reasoning** — the SDK strips text/thinking from sub-agent messages, so each sub-agent's prompt MANDATES `record_step(role, reasoning, intended_tool, intended_args_summary)` before every non-trivial tool call (`mcp/synthesis_server.py:583`). This appends to `{role}_reasoning.jsonl` (the authoritative untruncated reasoning), which `end_session` splices into `{role}_observation_log.jsonl` matched by `intended_tool`.

**`agenticcre review` (`cli/review.py`)** turns the per-role JSONL into a human-readable narrative: `{role}_reasoning_review.md` (per-call Reasoning blockquote + Args + Result + 5-axis Likert grading), `reasoning_summary.md` (coverage table + "Scientific output" section, prints "Visibility != scientific performance"), `reasoning_grading.csv`. Tight-loop collapse lets one leader cover identical repeated calls. Standalone: `agenticcre review <session_dir> --role biologist`.

**Live terminal rendering** — `cli/stream.py` StreamingUI (bidirectional, shows latest reasoning block live, spawns ISMViewer for trajectory CSVs); `cli/ism_viewer.py` (renders optimization trajectories, not reasoning).

**HTML rendering** — bespoke e2e scripts (NOT core library): `scripts/e2e-tests/render_mammalian_traces_html.py` and `scripts/e2e-tests/zebrafish_multi_celltype_pre_ism.py` read observation_log.jsonl + metadata.json + tool_calls.jsonl and emit a styled `biologist_reasoning_trace.html` (risk badges, collapsible args/results, amber reasoning callouts). The zebrafish script is the closest existing HTML renderer for an MHB run.

**Reference layouts to reuse:**
- Verified MHB biologist session: `agenticCRE-biologist-peaks-distal/analysis/biologist_peaks_distal_mhb/agent_run_v2_with_de/session_20260527_134804_134ad056/` (full role-based artifact set; goal = MHB@16hpf biologist-only).
- M6 agent bundle (5-step analysis demo, stopped pre-ISM): `agenticCRE-m6.3-bundle/examples/canonical_mhb_3seeds/m6_run_32058696/` (metadata.json, observation_log.jsonl, tool_calls.jsonl, reasoning_trace.json, transcript.md, methods_summary.md, result_summary.txt, slurm.out).

---

## 9. Recommended test-run setup

Env (always first): `source scripts/activate_grelu.sh` (module load anaconda + conda activate gReLu + LD_LIBRARY_PATH=$CONDA_PREFIX/lib + PYTHONPATH shadow + unset CLAUDECODE). Set `ANTHROPIC_API_KEY`. See §10 for the test-run options.

---

## 10. Open gaps / uncertainties

- **No prior AgenticCREAgent run reached `decima_optimize` end-to-end with a persisted final MHB sequence inside a git worktree.** The 3 picks were produced by plain-ISM + AutoDesign-fanout, not the agent; the agent path is the orchestration wrapper. A full agent→ISM→report MHB run, if it exists, lives in scratch (`logs/agent_sessions/` or `/hpc/scratch/.../m6/run_<jobid>/`), not enumerated here.
- **Insertion-site discrepancy:** eval spec prefers pIGLET14a; all 3 committed picks are at MHB_default (chr4). Cross-locus seqs diverge ~54% — choose one explicitly. No confirmed pIGLET14a re-optimization of the picks.
- **Background means in the 146-candidate master set are NOT 16hpf-restricted** (mean over ~28 ct × timepoints) — cross-scheme comparisons are approximate.
- PR #138's two best picks optimize at **48–58hpf**, not 16hpf.
- HTML reasoning rendering is bespoke (no `agenticcre`-level HTML command; only Markdown/CSV via `agenticcre review`).
- AutoDesign exploit-basin summary.json files were largely absent; exploit T/B came from manifest fallback.
- PR numbers in finder #1 were derived from local merge commits, not cross-checked against the live GitHub API (slug confirmed `royerlab/agenticCRE`).
- The untracked picked3 figure + `08_master_scatter_picked3.py` (pareto-mhb worktree) and `scripts/e2e-tests/zebrafish_multi_celltype_pre_ism.py` (main) were never committed.