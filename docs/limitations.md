# Known limitations and corrections

This file lists the claims in this repository that a reader can misread, and states what is
true instead. Read it before you quote any number from `analysis/`, from a figure index, or
from a design report.

The project kept its corrections in internal working documents. Those documents are not part
of the public release. Every correction that still governs something you can read here was
moved into this file first. Each entry names the file that carries the claim, states the
correction, and gives the command that produces the numbers.

**How to read the entries.** "Where the claim is" is a path in this repository. "What is
true" is the correction. "How to check" is a command you can run on a clone.

---

## 1. Do not quote an optimizer ranking

**Where the claim is.** `docs/manuscript-figure-index.md` §E0; the panel title in
`analysis/mhb-optimizer-benchmark/make_panel.py`; the figure
`analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.png`.

**What is true.** Two optimizer comparisons exist in this repository and they order the
methods differently. Neither supports a ranking.

The first comparison ran one job per method on a legacy scaffold (chr4 locus, EBFP cargo).
Four of its seven arms carry a `status` of `corrected` in
`analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv`, which holds both the first and
the recomputed score for every arm as `prior_log_gap` and `log_gap`. The recomputed values
change the order:

| arm | first value | recomputed value |
|---|---:|---:|
| AdaLead (60k calls) | 0.0414 | 1.1926 |
| Ledidi (encoding fixed) | −0.0174 | 0.9809 |
| FastSeqProp-STE (eval mode) | 0.5352 | 0.9769 |
| FastSeqProp-Gumbel (eval mode) | 0.0600 | 0.0640 |
| greedy ISM | 0.9894 | 0.9894 |

The second comparison ran five optimizers against the same five random start sequences on
the real reporter scaffold (pIGLET14a), 25 runs in total. Recomputed from
`analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv`:

| arm | n | mean log_gap | sd | se | median forward passes |
|---|---:|---:|---:|---:|---:|
| AdaLead | 5 | 1.1310 | 0.0075 | 0.0033 | 59,996 |
| greedy ISM | 5 | 1.1177 | 0.0266 | 0.0119 | 60,000 |
| SA | 5 | 1.0748 | 0.0256 | 0.0115 | 60,001 |
| Ledidi | 5 | 1.0680 | 0.0250 | 0.0112 | 1,004 |
| FastSeqProp-STE | 5 | 1.0145 | 0.0239 | 0.0107 | 551 |

Paired over the five shared start sequences, AdaLead minus ISM is **0.0133 with a standard
error of 0.0134**. The difference is the size of its own standard error, so the top two arms
are not separated.

**What is printable.** The split between the two method families, stated with its budget
asymmetry. Paired by start sequence, the mean of the three discrete arms minus the mean of
the two gradient arms is **0.0665 with a standard error of 0.0077**. The discrete arms ran at
59,994 to 60,001 oracle forward passes and the gradient arms at 551 to 1,004, a **59.8× to
108.9×** asymmetry. Gradient methods have no forward-pass equivalent, so this is not a
matched-compute comparison. Write it as: discrete methods at 60,000 oracle calls score above
gradient methods at about 1,000 gradient-step equivalents.

**The speed claim is withdrawn.** An earlier caption said ISM was about 55× slower than the
runner-up. `analysis/mhb-optimizer-benchmark/sequences/final_scores.csv` gives ISM a total
wall time of 18,273.2 s and FastSeqProp-STE 133.1 s, a ratio of **137.3×**. Measured to the
best score instead, from `si3_rederived.csv`, the ratio is **92.0×**. The 55× figure divided a
score reached at one round by a time recorded at another. Do not use any single speed
multiple: the score column and the wall-clock column of that comparison describe different
operating points.

**How to check.**

```bash
python3 - <<'PY'
import csv, math, collections
rows = list(csv.DictReader(open(
    "analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv")))
by = collections.defaultdict(dict)
for r in rows:
    by[r["method"]][r["seed_index"]] = float(r["log_gap"])
for m in by:
    v = list(by[m].values()); n = len(v); mean = sum(v) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in v) / (n - 1))
    print("%-16s n=%d mean=%.4f sd=%.4f se=%.4f" % (m, n, mean, sd, sd / math.sqrt(n)))
PY
```

---

## 2. The repository holds two definitions of `log_gap` and they disagree

**Where the claim is.** Any `log_gap` value in `analysis/`, in a design report, or in an agent
transcript.

**What is true.** The optimizer scores with a natural logarithm and an epsilon:
`np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)`, default
`ratio_epsilon = 0.1` (`src/agenticcre/tools/zebrafish_decima_tools.py`). The agent-facing
prediction tool scores with a base-2 logarithm and no epsilon:
`np.log2(target_mean / background_mean)` (`src/agenticcre/sdk/tools/decima_tools.py`).

The two numbers are not comparable. For the top-ranked notochord design, which records
`T = 1.119` and `B = 0.199` in `analysis/scaffold-campaigns/notochord_report.md`, the
optimizer definition gives **1.4053** and the agent definition gives **2.4914**, a factor of
**1.77**. The factor depends on the sequence, so it is not a conversion you can apply.

Always record which definition produced a `log_gap`.

**How to check.**

```bash
grep -n 'np.log(target_mean + ratio_epsilon)' src/agenticcre/tools/zebrafish_decima_tools.py
grep -n 'np.log2' src/agenticcre/sdk/tools/decima_tools.py
python3 -c "import math; T,B,e=1.119,0.199,0.1; print(math.log(T+e)-math.log(B+e), math.log2(T/B))"
```

---

## 3. Naturalness scores near 0.92 in the notochord report rest on a small reference set

**Where the claim is.** `analysis/scaffold-campaigns/notochord_report.md`. Six ranked
candidates each carry a `naturalness_score` between **0.9221 and 0.9240**, and the same value
enters each candidate's `composite_score`.

**What is true.** Those scores came from a reference set too small to support them, and part
of the reference set was not natural sequence. The report discloses this unevenly: four of the
twelve score entries say `n_ref=1 natural / 1 synthetic`, and eight say only `n_ref=5` without
stating what the five were. A score computed against a two-sequence reference set, one of
which is synthetic, does not measure resemblance to natural regulatory DNA.

The scoring path has since been changed to refuse rather than substitute. The synthetic
reference fallback is removed, and `simulated_reference` is now always `False`
(`src/agenticcre/sdk/tools/polygraph_tools.py`); `tests/unit/test_polygraph_failclose.py`
holds the gate.

What the tools do measure is recorded in `analysis/polygraph-validation/README.md`: pooled
AUROC **0.7644** for `polygraph_score` and **0.7503** for `quick_ood_score`, against that
file's own stated bar of about 0.8. Both catch gross failure modes such as homopolymer runs
(AUROC 0.999 to 1.000) and barely separate GC-matched or dinucleotide-shuffled controls
(AUROC 0.61 to 0.68).

Treat any naturalness number in the notochord report as unusable, and read a new one only
against a real reference catalogue.

**How to check.**

```bash
grep -o "'naturalness_score': [0-9.]*" analysis/scaffold-campaigns/notochord_report.md | sort -u
grep -c "n_ref=1 natural / 1 synthetic" analysis/scaffold-campaigns/notochord_report.md
grep -n "AUROC" analysis/polygraph-validation/README.md | head
```

---

## 4. Never place a legacy-scaffold number beside a real-reporter number

**Where the claim is.** `docs/manuscript-figure-index.md`, `docs/research/MHB-benchmark.md`,
`docs/research/seed-exploration.md` and every figure set under `analysis/` dated before the
reporter scaffold landed.

**What is true.** Two reporter contexts produced the committed numbers. The legacy context is
the chr4 locus with an EBFP cargo. The current context is the pIGLET14a reporter with a mouse
beta-globin minimal promoter driving mNeonGreen. Absolute target and background predictions
differ by roughly an order of magnitude between them, so a target mean from one context says
nothing about a target mean from the other.

One scaffold per figure, and name it in the caption. The `scaffold` column of
`analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv` records which context
each run used.

**How to check.**

```bash
cut -d, -f13 analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv | sort -u
```

---

## 5. Every committed MHB design fails the specificity rule on the real reporter

**Where the claim is.** The midbrain-hindbrain boundary (MHB) figure sets under `analysis/`,
and any reading of MHB as a success case.

**What is true.** All three committed MHB designs fail. The FASTA headers in
`analysis/scaffold-campaigns/sequences/mhb_final_sequences.fasta` record
`passes50=False QC=FAIL verdict=caveat` for every sequence:

```
>ism_seed42  T=1.123 B=0.331 log_gap=1.222 passes50=False QC=FAIL verdict=caveat
>ism_seed888 T=0.962 B=0.289 log_gap=1.203 passes50=False QC=FAIL verdict=caveat
>ism_seed137 T=0.942 B=0.271 log_gap=1.245 passes50=False QC=FAIL verdict=caveat
```

MHB is the hard case in this repository, not the demonstration case.

**How to check.**

```bash
grep '^>' analysis/scaffold-campaigns/sequences/mhb_final_sequences.fasta
```

---

## 6. The eight-start spread is not a random-seed control

**Where the claim is.** `analysis/mhb-optimizer-benchmark/sequences/ism_seed_distribution.csv`
and any sentence describing repeated runs with independent random seeds.

**What is true.** The optimizer entry point takes no seed argument;
`src/agenticcre/sdk/tools/decima_tools.py` defaults `seed = 42` in its random-sequence
generator. The eight rows in `ism_seed_distribution.csv` are eight different **start
sequences**, three endogenous and five random, each run once. They measure how much the
starting point matters. They do not measure run-to-run variation at a fixed start.

The eight final `log_gap` values span **1.0595 to 1.1785**, and the row labelled `seed=42`
reads **1.1740**. That is a different quantity from the 0.9894 the single-job comparison
records for ISM, because it is a different run on a different start.

**How to check.**

```bash
cat analysis/mhb-optimizer-benchmark/sequences/ism_seed_distribution.csv
grep -n 'seed: int = 42' src/agenticcre/sdk/tools/decima_tools.py
```

---

## 7. The imaging intensity ratios sit on non-linear data

**Where the claim is.** `analysis/wetlab-validation-imaging/README.md`. It reports a
brightfield frame mean of 32,678 against 11,736, an off-embryo background ratio of 1.83×, a
+3,410 count offset, an agreement of 2.3% between arms, and p99.9 values of 12,392 and 9,713.

**What is true.** The acquiring camera applied a gamma transform. Its frame metadata carried
`Gamma: 0.8000` with `Gamma Enabled: 1`, and the transform reached the fluorescence channel.
A gamma transform is monotonic, so **rank order survives and ratio magnitudes do not**. Read
every intensity ratio in that file as ordering information only.

This measurement lives in the acquisition metadata, not in this repository: the raw frames are
not committed, so the exponent cannot be re-derived from a clone. The internal imaging record
reported the same exponent recovered independently from the pixel data. Treat the correction
as established and the ratios as uncorrected.

The pipeline does not undo the transform. `scripts/wetlab_validation/07_render_lif.py`
records `"linear": True, "gamma_applied": "none"` for its own rendering, and lists the Leica
`Gamma` and `AutoContrastGamma` fields under `ignored_leica_fields` as viewer settings. That
is a statement about the renderer, not a linearisation of pixel values acquired with camera
gamma enabled. `06_quantify.py`, which produces the quantitative claims, does not mention
gamma at all.

**How to check.**

```bash
grep -n 'ratio of 1.83x\|p99.9' analysis/wetlab-validation-imaging/README.md
grep -n 'gamma_applied\|ignored_leica_fields' scripts/wetlab_validation/07_render_lif.py
grep -ic gamma scripts/wetlab_validation/06_quantify.py    # 0
```

---

## 8. The wet-lab arms differ in more than the enhancer, and the negative control was never imaged

**Where the claim is.** `analysis/wetlab-validation-imaging/README.md` and
`analysis/wetlab-validation-imaging/c03-negative-result.md`.

**What is true.** The README already records the promoter confound and states that the
brightness comparison is not an enhancer comparison. Two further bounds belong with it.

The predicted ranking did not track what was observed. The rank-4 design scored a higher
GFP-positive rate than the rank-1 design, and the rank-4 fields show yolk-coincident,
non-axial fluorescence, so the by-eye screen may be counting autofluorescence.
`c03-negative-result.md` records that reading.

The negative control was injected and scored but **never imaged**. Any figure that shows the
design arm beside the positive control shows no imaged negative control.

The supportable statement is narrow: the pipeline's notochord design drives axially localised
mNeonGreen in injected F0 embryos, beside a working positive control. Nothing stronger.

**How to check.**

```bash
grep -n 'promoter architecture\|not.*an enhancer comparison' analysis/wetlab-validation-imaging/README.md
sed -n '1,40p' analysis/wetlab-validation-imaging/c03-negative-result.md
```

---

## 9. The atlas registry offers a timepoint the oracle has no head for

**Where the claim is.** `data/atlases/atlas_registry.json`, lines 8, 26 and 56, each listing
`18hpf`. The agent-callable `atlas_search` and `atlas_info` read this file.

**What is true.** `18hpf` has no task head. The built-in fallback vocabulary in
`src/agenticcre/sdk/tools/atlas_tools.py` was corrected and no longer lists it, and
`tests/unit/test_stage_vocabularies.py` asserts its absence. But `_load_registry` prefers the
JSON file whenever the file exists, and the tracked file still lists `18hpf`. Timepoints match
by exact string equality, so a request for `18hpf` returns an empty set with no error.

Six real timepoints were also missing from the same lists: `12hpf`, `19hpf`, `2dpf`, `3dpf`,
`5dpf` and `10dpf`. A request for `48hpf` matches nothing where `2dpf` would match.

**How to check.**

```bash
grep -n '18hpf' data/atlases/atlas_registry.json
grep -n 'test_no_phantom_18hpf' tests/unit/test_stage_vocabularies.py
```

---

## 10. "304 zebrafish cell types" means 304 task heads

**Where the claim is.** `src/agenticcre/sdk_agents.py` describes `decima_predict` as
predicting "activity across 304 zebrafish cell types".

**What is true.** The checkpoint carries 304 **heads**, and one head is a pair of an
anatomical label and a timepoint: 154 labels across 10 timepoints. The grid is sparse. 304 of
the 1,540 possible pairs are present, an occupancy of **19.74%**, so most labels exist at only
some timepoints. `src/agenticcre/skills/daniodecima/SKILL.md` states the correct framing.

Ask for a label and a timepoint together, and check that the pair has a head before you read
its prediction.

**How to check.**

```bash
grep -n 'Head count' src/agenticcre/skills/daniodecima/SKILL.md
python3 -c "print(304 / (154 * 10))"
```

---

## 11. The DanioDecima checkpoint published on Zenodo is the wrong file

Zenodo record 20348536 publishes the training run's last checkpoint. Every result in this
project used the epoch-5 checkpoint, which has the lowest validation loss. The two files are
the same size and differ in content, so a download that looks correct is not.

Full detail, including both MD5 digests and the filename mismatch that also blocks model
load, is in [`reference/daniodecima-zenodo-checkpoint-mismatch.md`](reference/daniodecima-zenodo-checkpoint-mismatch.md).
The fix needs a Zenodo re-upload by the record owner and is still open.

---

## 12. No cross-oracle transfer result is established

**Where the claim is.** `docs/manuscript-figure-index.md` §D, which points at a single
AlphaGenome-versus-DanioDecima comparison.

**What is true.** There is no working cross-oracle route in this repository. The CODA path is
deprecated (`src/agenticcre/mcp/prediction_server.py`, "CODA/Malinois tools are deprecated as
of 2026-04-23"). The gReLU path does not share an objective definition with the zebrafish
path, so its scores are not comparable without a shared scorer. The one cross-oracle figure
compares sequences optimized against one oracle and scored by another and reports a near-zero
correlation, so it argues against transfer rather than for it. It is a single comparison, and
only the rendered figure is committed: no data file behind it is in this repository, so its
correlation cannot be recomputed from a clone.

Do not state that designs transfer across oracles, and do not state that they fail to, from
this repository alone.

**How to check.**

```bash
grep -n 'deprecated as of' src/agenticcre/mcp/prediction_server.py
```

---

## 13. Benchmark and evaluation counts are not interchangeable

**Where the claim is.** `analysis/cre-designbench/`, `analysis/eval-plan-quality/` and any
figure that quotes a benchmark size.

**What is true.** The committed artifacts record different item counts for different runs, and
a capability bug affected part of one run. A stage-vocabulary defect hid anatomical labels from
the agent, so items that the agent refused may have been refusable only because of the defect,
not because the request was impossible. The fix landed after the run.

Read a refusal count as "refusals under the capability surface in force at the time", and name
the run and its item count whenever you quote one. Counts from different runs must not be
pooled.

**How to check.** The defect and its effect on benchmark items are recorded in the test that
now guards against it.

```bash
sed -n '1,25p' tests/unit/test_stage_vocabularies.py
```

---

## What this file does not cover

- The published manuscript text. It lives in a separate repository and is not released here.
- Claims in unpublished internal documents. Those documents are not part of this release.
- Numbers you generate yourself. This file bounds what is committed here, not what you run.

If you find a committed number this file does not bound, treat it as unverified and ask before
you quote it.
