# SI-3 replication — 5 seed sequences × 5 optimizers, on the real reporter

**Status:** DRAFT, awaiting approval. **No GPU job may be submitted until this is approved.**
**Date:** 2026-08-12 · **Branch:** `si3-replication` · **Base:** `origin/main`
**Supersedes for the manuscript:** the current SI-3 (`analysis/mhb-optimizer-benchmark/`, PRs #235 → #244 → #258 → #259 → #260 → #262)

---

## 1. The claim, and why the current figure cannot support it

SI-3 exists to justify **why greedy ISM is the default optimizer**. The committed
caption is candid that it cannot:

> Drawn as points rather than bars because **five of the six methods are n=1** …
> SA, AdaLead and Ledidi have **no replicate anywhere**.

The only spread that exists is ISM's, and it is not an error bar — it is 8 *different
start sequences*. So the published ordering rests on single measurements, and the
figure says so.

**This experiment replaces every arm with n=5 on matched starts**, so the ordering
either survives replication or is reported as unresolved.

## 2. A variance decomposition that changes the prior

The caption states the between-method ordering "sits inside ISM's own start spread"
(0.119). Decomposing `sequences/ism_seed_distribution.csv` shows that spread is an
artifact of **mixing random and endogenous starts**:

| starts | n | SD | range |
|---|---|---|---|
| **random only** | 5 | **0.0147** | 0.033 |
| endogenous only | 3 | 0.0463 | 0.092 |
| all 8 (as captioned) | 8 | 0.0405 | **0.119** |

Random-only is **3.6× tighter**. Since this experiment uses random start sequences,
the relevant spread is 0.033, and the top-two between-method gap (~0.039) sits
*outside* it. **The ordering may therefore resolve** — the opposite of what the
current framing implies. That is the substantive reason to run this.

### Power, stated honestly

With SD ≈ 0.0147, a 5-vs-5 comparison has SE(difference) = 0.0093, so gaps
**≳ 0.026 log_gap units** are resolvable at p < 0.05 (two-sided t, df = 8). The
top-two gap of ~0.039 clears that.

Two limits that must be stated in the caption:
- **Mann-Whitney with n = m = 5 bottoms out at p ≈ 0.008.** No stronger significance
  claim is attainable at this n, whatever the separation.
- **ISM is the only method ever replicated.** SA "accepts worsening moves by design"
  and AdaLead collapsed to a monoculture in the warm-start test; either could have an
  SD several times ISM's, which would make a 0.039 gap marginal. n = 5 is a
  reasonable bet, not a guarantee.

## 3. Pre-registered decision rule — fix this BEFORE seeing results

Recorded here so the figure cannot become a check that cannot fail
(cf. the AdaLead rollout precedent, where a gate on outcome alone printed
"ROLLOUT HELPS" regardless of what the mechanism did).

1. **If every method's within-method SD ≤ 0.04** → report a ranking, with
   Mann-Whitney p per adjacent pair and the n = 5 significance floor stated.
2. **If any method's SD > 0.04** → report **"unresolved"**. Publish medians and full
   spreads; do **not** rank. This is a publishable outcome, not a failed experiment.
3. **The ranking claim is made at 60,000 calls only.** Ladder rungs are reported as
   observations, never as separate ranking claims.
4. **ISM has not converged at 60k** (it was still improving at round 100 in the
   original run). Every ISM number is a **lower bound** and must be labelled so.
5. **No wall-clock multiples in the caption.** Wall-clock is not portable across
   methods at one budget; report oracle calls.

## 4. Locked decisions

| Axis | Decision | Rationale |
|---|---|---|
| Replicates | **5 random seed DNA sequences**, shared across all methods | Only axis that gives *all five* methods a spread — ISM is deterministic given a start, so RNG alone would give it zero |
| Do NOT mix | random starts only; **no endogenous starts** | Mixing triples the variance (0.0147 → 0.0405) and re-manufactures "unresolvable" |
| RNG | seeded from the start index | Reported spread is the joint start+RNG spread — the operationally honest "re-run the pipeline" quantity. It is **not** a pure start-sensitivity measure for the stochastic methods; say so |
| Budget | **60,000 measured oracle calls**, matched | Panel (b) already shows the ordering dissolves under unequal compute; replicating a known-confounded comparison is poor value |
| Ladder | 1,800 / 7,800 / 19,800 / 60,000 | All multiples of 600. ISM quantises in 600-call units, SA/AdaLead in 8, so **all three hit these exactly** — kills the 1% mismatch the current caption apologises for |
| Scaffold | **real reporter** — pIGLET14a + mouse β-globin minP + mNeonGreen | Makes SI-3 the first real-scaffold SI figure and closes §1.1 of `v1-plan-2026-08-03.md`. Rankings are scaffold-independent; absolute T/B are not |
| Methods | ISM, SA, AdaLead, FastSeqProp-STE, **Ledidi** (on the #239 encoder fix) | Drops FastSeqProp-Gumbel (6-config sweep peaked at 0.098 — already refuted). Ledidi's rerun retires the six-line retraction in the current caption |
| Target | midbrain–hindbrain boundary @ 16 hpf | Unchanged, for continuity of the biological question |
| Objective | `log_gap = log(T+ε) − log(B+ε)`, ε = 0.1 | Unchanged. Pin ε explicitly — three functions named `log_gap` in this repo disagree by up to 4.07× |

**Nothing carries over.** The existing 8 ISM starts are legacy chr4/EBFP, so their
scores are not comparable to the real reporter. This is **25 fresh runs**, not 4 more.

## 5. Experiment matrix

25 runs. Start sequences `s0…s4` are generated once, committed as FASTA, and shared
by every method so any difference is attributable to the optimizer.

| method | kind | budget | runs | ~wall/run | ~GPU-h |
|---|---|---|---|---|---|
| ISM | greedy, deterministic given start | 60,000 calls | 5 | ~5.1 h | ~25 |
| SA | stochastic, accepts worse moves | 60,000 calls | 5 | ~4.9 h | ~25 |
| AdaLead | evolutionary, 8 offspring/gen | 60,000 calls | 5 | ~4.9 h | ~25 |
| FastSeqProp-STE | gradient, straight-through | own default (see note) | 5 | ~0.1 h | ~1 |
| Ledidi | gradient, edit-penalised | own default (see note) | 5 | ~0.2 h | ~1 |
| | | | **25** | | **≈ 78** |

**Gradient methods are not on the oracle-call axis.** A gradient step is not a
forward-pass equivalent, which is why the current panel (c) omits them. They run to
their own convergence criterion and are plotted separately, never on the iso-compute
axis. This is a stated limitation, not an oversight.

## 6. Code changes required BEFORE any run

`run_optimizer.py` hardcodes the scaffold and the start sequence — there are no CLI
flags for either. None of this is optional.

| # | Change | Why | File |
|---|---|---|---|
| 1 | `--scaffold {legacy,real}`; real ⇒ pIGLET14a + β-globin minP + mNeonGreen via the construct registry | `CHROMOSOME="4"`, `TSS_START=29480218` and `_ebfp_cargo()` are constants (`run_optimizer.py:37,38,51`) | `run_optimizer.py` |
| 2 | `--start-fasta` + `--start-index` | The start is hardcoded as "the identical seed42 start"; 5 shared starts need to be selectable | `run_optimizer.py` |
| 3 | **Measure** oracle calls; do not derive | Counts are computed analytically (`ISM n_steps × 200 × 3`), which is exactly why AdaLead's 60k "excludes offspring … that point is slightly flattered". Iso-compute must be real, not nominal | oracle wrapper |
| 4 | Log trajectory against **cumulative measured calls** | Makes the whole ladder free from the same 25 runs, at n=5 per rung instead of n=1 | `run_optimizer.py` |
| 5 | Save the **25-celltype prediction vector** for the best and final sequence | No run currently stores one — zero `ct_*` columns in any committed CSV. Unlocks the specificity panel and retires "aggregate log_gap only" | `run_optimizer.py` |
| 6 | Raise sbatch `--time` from `01:00:00` to `08:00:00` | Existing script assumes ~1 h; discrete methods need ~5 h at 60k | `submit_jobs.sh` |
| 7 | Repo-relative paths | `submit_jobs.sh` hardcodes `agenticCRE-mhb-optimizer-benchmark` | `submit_jobs.sh` |
| 8 | Keep `--exclude=gpu-i-1` | pro6000 / Blackwell sm_120: gReLu's torch cu124 has no kernel for it | `submit_jobs.sh` |

**Dry-run gate:** before the 25, run **one** ISM job at 1,800 calls on the real
scaffold and confirm (a) the scaffold resolves to pIGLET14a, (b) measured call count
matches the analytic 1,800, (c) the celltype vector has 25 entries, (d) wall-clock
extrapolates to ~5 h at 60k. ~10 GPU-minutes to de-risk 78 GPU-hours.

## 7. Panel plan

```
a  the five optimizers        what each does + its budget model (no data)
b  matched 60k, n=5           THE headline. 5 points/method + median.
                              Does an ordering survive the spread?
c  budget ladder, n=5 bands    free from (b)'s trajectories
d  convergence vs calls        shape: ISM late+steep, SA noisy, AdaLead saturates
e  per-celltype specificity    NEW — from change #5
f  brightness vs specificity   T vs log_gap; equal log_gap ≠ equal brightness
```

Panels b and c are 1:1 boxes; e's aspect is set by its data. Rendered via the
figure-style skill, PDF + SVG + PNG, images gitignored and README tracked, per the
SI-1 and SI-7 precedent.

## 8. What this still cannot claim

- **One target, one timepoint, one oracle.** MHB @ 16 hpf on Zebrahub DanioDecima.
  Adaxial shows no Pareto trade-off at all (r = 0.999), so trade-off structure is
  target-dependent; generality beyond MHB is extrapolation.
- **The oracle is both optimizer and judge.** Every score is a DanioDecima
  prediction, so this measures which optimizer best exploits *this oracle's*
  specificity signal — not which yields the most specific enhancer in a fish.
- **No agent involvement.** This compares optimizers, not the harness. It says
  nothing about the agent's value.
- **Gradient methods are off the compute axis** (§5).
- **p ≈ 0.008 floor** at n = 5 (§2).

## 9. Approval checklist

- [ ] Design and pre-registered decision rule (§3) approved **before** submission
- [ ] Code changes 1–8 implemented and reviewed
- [ ] 5 start sequences generated, committed as FASTA, checksummed
- [ ] Dry-run gate (§6) passed
- [ ] ~78 GPU-hours approved
