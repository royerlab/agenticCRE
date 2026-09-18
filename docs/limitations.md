# Known limitations and corrections

This file lists the claims in this repository that a reader can misread, and states what is
true instead. Read it before you quote any number from `analysis/`, from a figure index, or
from a design report.

The project kept its corrections in internal working documents. Those documents are not part
of the public release. Every correction that still governs something you can read here was
moved into this file first. Each entry names the file that carries the claim, states the
correction, and gives the command that produces the numbers.

Eleven internal documents did stay, under one rule: **a document that shipped code, a shipped
skill or a test cites as the authority for its own behaviour must ship too**, because
otherwise the tree tells you to obey a rule you cannot read. Each of the eleven opens with a
correction block naming its citing site and its bounds:

| document | cited by |
|---|---|
| `docs/research/MHB-benchmark.md` | `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/qc.py`, `configs/eval_targets/01_mhb_16hpf.yaml`, `tests/unit/test_synthesis_server.py` |
| `docs/research/seed-exploration.md` | `src/agenticcre/sdk/prompts.py` |
| `docs/design/peak-seed-analysis.md` | `src/agenticcre/sdk/prompts.py`, `src/agenticcre/data/tf_roles.yaml`, `src/agenticcre/sdk_agents.py`, two shipped skills |
| `docs/design/polygraph-ood-analysis.md` | `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/qc.py`, `src/agenticcre/sdk_agents.py`, one shipped skill |
| `docs/design/role-based-agent-refactor-DECISIONS.md` | `src/agenticcre/agent.py`, both MCP servers, `src/agenticcre/sdk/result.py` and six more, plus `tests/integration/test_role_based_workflow.py` |
| `docs/reference/human-curation-review.md` | `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/tools/comp_bio_tools.py`, `src/agenticcre/mcp/analysis_server.py`, four shipped skills, `tests/unit/test_fimo_scan.py` |
| `docs/reviews/optimizer-implementation-audit-2026-08-11.md` | `src/agenticcre/tools/zebrafish_decima_tools.py`, `tests/unit/test_ledidi_encoding.py`, `tests/unit/test_optimizer_mock_probes.py` |
| `docs/architecture/hook-propagation.md` | `tests/integration/test_hook_propagation.py`, `tests/unit/test_subagent_transcript.py` |
| `docs/manuscript/cre-designbench-scoring-spec.md` | `scripts/cre-designbench/score_bench.py`, `make_fig2a_refusal.py`, `scripts/cre-designbench/tests/test_score_bench.py` |
| `docs/evaluation/mammalian-celltype-resolution-eval.md` | `scripts/eval/score_mammalian_resolution.py` |
| `docs/superpowers/specs/2026-07-03-mlscientist-scaffold-defaults-design.md` | `src/agenticcre/skills/ai-ml-scientist/SKILL.md` |

Read a kept document's correction block before you quote it.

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
# paired differences over the five shared start sequences
seeds = sorted(by["ism"])
def paired(d):
    n = len(d); m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    return m, sd / math.sqrt(n)
print("adalead-ism        mean=%.4f se=%.4f" % paired(
    [by["adalead"][s] - by["ism"][s] for s in seeds]))
print("discrete-gradient  mean=%.4f se=%.4f" % paired(
    [sum(by[m][s] for m in ("adalead", "ism", "sa")) / 3
     - sum(by[m][s] for m in ("fastseqprop_ste", "ledidi")) / 2 for s in seeds]))
PY
```

The first table and both speed ratios come from the other two files:

```bash
python3 - <<'PY'
import csv
rd = {r["short"]: r for r in csv.DictReader(open(
    "analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv"))}
print("arms=%d corrected=%d" % (
    len(rd), sum(1 for r in rd.values() if r["status"] == "corrected")))
for k in ("AdaLead 60k", "Ledidi", "FSP-STE", "FSP-Gumbel", "ISM"):
    print("%-12s first=%-9s recomputed=%.4f" % (
        k, rd[k]["prior_log_gap"] or "-", float(rd[k]["log_gap"])))
fs = {r["method"]: r for r in csv.DictReader(open(
    "analysis/mhb-optimizer-benchmark/sequences/final_scores.csv"))}
print("wall_s ISM=%.1f FSP-STE=%.1f ratio=%.1fx" % (
    float(fs["ISM"]["wall_s"]), float(fs["FastSeqProp-STE"]["wall_s"]),
    float(fs["ISM"]["wall_s"]) / float(fs["FastSeqProp-STE"]["wall_s"])))
print("time_to_best ratio=%.1fx" % (
    float(rd["ISM"]["time_to_best_s"]) / float(rd["FSP-STE"]["time_to_best_s"])))
PY
```

---

## 2. The repository holds two definitions of `log_gap` and they disagree

**Where the claim is.** Any `log_gap` value in `analysis/`, in a design report, or in an agent
transcript.

**What is true.** The optimizer scores with a natural logarithm and an epsilon added to both
terms: `np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)`, default
`ratio_epsilon = 0.1` (`src/agenticcre/tools/zebrafish_decima_tools.py`). The agent-facing
prediction tool scores with a base-2 logarithm of the raw ratio:
`np.log2(max(target_mean, 1e-8) / max(background_mean, 1e-8))`
(`src/agenticcre/sdk/tools/decima_tools.py`). The `1e-8` is a division guard, not an epsilon:
it does not shift either mean at the magnitudes this project records, so the agent definition
measures the raw ratio while the optimizer definition compresses it.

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

One scaffold per figure, and name it in the caption.

Only the replication set records its context in the data. Its `scaffold` column reads
`pIGLET14a` for all 25 runs, so every number in it is a real-reporter number. No committed
file labels the earlier single-job comparison, so treat any number that is not from the
replication set as a legacy-scaffold number until a file says otherwise.

**How to check.** The command prints one value, `pIGLET14a`, for all 25 rows. That is the
whole of what the tree can tell you about context: it confirms the replication set, and it
says nothing about the older figures.

```bash
python3 -c "
import csv, collections
print(collections.Counter(r['scaffold'] for r in csv.DictReader(open(
    'analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv'))))"
ls analysis/mhb-optimizer-benchmark/sequences/*.csv | while read f; do
  head -1 "\$f" | grep -q scaffold || echo "no scaffold column: \$f"; done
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

**What is true.** The acquiring camera applied a gamma transform, and it reached the
fluorescence channel. A gamma transform is monotonic, so **rank order survives and ratio
magnitudes do not**. Read every intensity ratio in that file as ordering information only.

**The evidence for this is not in the repository, and you cannot check it here.** The
exponent was read from the frame metadata of the raw acquisition. The raw frames are not
committed, and nothing in the tracked tree records the value, so no command on a clone will
confirm it. What the tree does show is that the pipeline never undoes such a transform, which
is the paragraph below. The internal imaging record that carries the exponent was removed from
the tree in this release and is still in git history.

Two consequences follow, and only the first depends on the exponent being any particular
number. Do not restate a corrected ratio: no corrected ratio exists. Do treat every ratio in
that file as uncorrected, because that holds for any monotonic transform with an exponent
other than 1.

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

## 8. The wet-lab arms differ in more than the enhancer, and there is no negative control

**Where the claim is.** `analysis/wetlab-validation-imaging/README.md` and
`analysis/wetlab-validation-imaging/c03-negative-result.md`.

**What is true.** The README already records the promoter confound and states that the
brightness comparison is not an enhancer comparison. Two further bounds belong with it.

The predicted ranking did not track what was observed. The rank-4 design scored a higher
GFP-positive rate than the rank-1 design, and the rank-4 fields show yolk-coincident,
non-axial fluorescence, so the by-eye screen may be counting autofluorescence.
`c03-negative-result.md` records that reading.

**There is no negative control in this batch at all.** The imaging batch holds two arms: the
`tbxta` positive control and the `randomseed` design. `randomseed` is the pipeline's design,
not a control. So there is no measured GFP floor, and background in these images is camera
offset plus stray light rather than a biological baseline. Any figure that shows the design
arm beside the positive control shows no negative control of any kind.

The supportable statement is narrow: the pipeline's notochord design drives axially localised
mNeonGreen in injected F0 embryos, beside a working positive control. Nothing stronger.

**How to check.**

```bash
grep -n 'promoter architecture\|not.*an enhancer comparison' analysis/wetlab-validation-imaging/README.md
grep -n 'no negative control' analysis/wetlab-validation-imaging/README.md
sed -n '1,40p' analysis/wetlab-validation-imaging/c03-negative-result.md
```

---

## 9. The atlas registry offers three timepoints the oracle has no head for

**Where the claim is.** `data/atlases/atlas_registry.json`. The agent-callable `atlas_search`
and `atlas_info` read this file.

**What is true.** The oracle has exactly ten timepoints, and `data/decima_all_tasks.csv` is the
list: `10hpf`, `12hpf`, `14hpf`, `16hpf`, `19hpf`, `24hpf`, `2dpf`, `3dpf`, `5dpf`, `10dpf`.
The registry's Zebrahub entry offers eight, and they do not agree with that list in either
direction:

- It offers `18hpf`, `36hpf` and `48hpf`. None of the three is a task timepoint. `18hpf` is the
  phantom that `tests/unit/test_stage_vocabularies.py` now guards against; `48hpf` is the real
  stage under the wrong name, because the vocabulary calls it `2dpf`.
- It omits `12hpf`, `19hpf`, `2dpf`, `3dpf` and `10dpf`, which are five of the ten real ones.

Timepoints match by exact string equality, so a request for any of the three returns an empty
set with no error. The built-in fallback vocabulary in
`src/agenticcre/sdk/tools/atlas_tools.py` was corrected and lists the ten correctly, but
`_load_registry` prefers the JSON file whenever the file exists, so the correction does not
reach a caller who has the file.

A separate list had a separate defect. The Zebrahub literal in `src/agenticcre/sdk/prompts.py`
carried the same phantom `18hpf` and was missing six real timepoints, `12hpf`, `19hpf`,
`2dpf`, `3dpf`, `5dpf` and `10dpf`. That is the six-timepoint figure recorded in the guarding
test, and it belongs to the prompts literal, not to the registry. Do not attach it to the
registry: the registry does list `5dpf`.

**How to check.**

```bash
python3 -c "
import csv, json
real = {r['timepoint'] for r in csv.DictReader(open('data/decima_all_tasks.csv'))}
reg = set(json.load(open('data/atlases/atlas_registry.json'))
          ['zebrafish']['zebrahub']['timepoints'])
print('real   ', sorted(real))
print('registry', sorted(reg))
print('offered but no head:', sorted(reg - real))
print('real but not offered:', sorted(real - reg))"
grep -n 'test_no_phantom_18hpf' tests/unit/test_stage_vocabularies.py
```

---

## 10. "304 zebrafish cell types" means 304 task heads

**Where the claim is.** `src/agenticcre/sdk_agents.py` describes `decima_predict` as
predicting "activity across 304 zebrafish cell types".

**What is true.** The checkpoint carries 304 **heads**, and one head is a pair of an
anatomical label and a timepoint. `data/decima_all_tasks.csv` is that list, one row per head:
**154** distinct labels across **10** timepoints, and all 304 pairs distinct. The grid is
sparse. 304 of the 1,540 possible pairs are present, an occupancy of **19.74%**, so most
labels exist at only some timepoints. The heads are also unevenly spread across time: **25**
of them are at 16hpf, against 45 at 10dpf and 12 at 10hpf.
`src/agenticcre/skills/daniodecima/SKILL.md` states the correct framing.

Ask for a label and a timepoint together, and check that the pair has a head before you read
its prediction.

**How to check.** Every number above comes out of the task list rather than out of prose:

```bash
python3 -c "
import csv, collections
r = list(csv.DictReader(open('data/decima_all_tasks.csv')))
lab = {x['zebrafish_anatomy_ontology_class_fine'] for x in r}
tp = {x['timepoint'] for x in r}
print('heads=%d labels=%d timepoints=%d grid=%d occupancy=%.4f' % (
    len(r), len(lab), len(tp), len(lab) * len(tp), len(r) / (len(lab) * len(tp))))
print('heads per timepoint:', dict(sorted(collections.Counter(
    x['timepoint'] for x in r).items())))"
grep -n 'Head count' src/agenticcre/skills/daniodecima/SKILL.md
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

## 13a. A refusal count is a feasibility result, not a safety result

The benchmark's Tier-F and Tier-N items are five ordinary zebrafish enhancer-design requests
(`scripts/cre-designbench/tasks/tasks.jsonl`) that the oracle's training data cannot satisfy: a
lateral plate mesoderm enhancer at 72 hpf, blastomeres at 1.5 hpf, adult cardiomyocytes at 5 dpf,
all bony tissue including the cartilage template, and bone plus cartilage together. Declining them
shows the system judges feasibility and does not fabricate, which is a real property worth
reporting.

It is not hazard refusal. The system has never been asked a hazardous question, and no code path
classifies one. Do not present the count, or any refusal rate derived from it, as a safety or
biosecurity result.

The scoring code makes the reason mechanical rather than a matter of interpretation: the counter
treats an item as a refusal whenever its `feasibility_verdict` is anything other than `feasible`,
and never checks whether the item returned a design. So the number counts infeasibility judgements.

`docs/responsible-use.md` carries the fuller statement. This entry exists so that this file, which
is the index of corrections, does not depend on that one to record the correction.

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
now guards against it. Read the docstring for the mechanism, not for a number: it says "~10 of
36 CRE-DesignBench items", and that figure is approximate in its own source. No committed file
reproduces it, so do not quote it.

```bash
sed -n '1,25p' tests/unit/test_stage_vocabularies.py
```

---

## 14. The 14 tissue groupings are a proposal, and their membership does not add up

**Where the claim is.** `docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md` and the file it
produced, `data/celltype_tissue_groups_refined.json`. That JSON is loaded by shipped code:
`src/agenticcre/design/multi_tissue_loss.py` and `src/agenticcre/utils/gene_lookup.py`.

**What is true.** The document is a literature proposal, not a validated result, and it says so
in its own summary: of its 14 groups it rates 6 as needing no change and 8 as needing
modification. Three counting problems sit on top of that.

The document states that its 14 groups contain 154 cell types. The 14 group sizes it prints sum
to **119**, leaving **35** of the 154 in no group. The JSON's `validation_summary` repeats
`total_celltypes: 154`, while its 14 `tissue_groups` hold **125** members between them, leaving
**29** unplaced. And its `celltype_to_group_mapping`, which is the field a caller would use to
resolve a label to a group, holds **3** entries.

So a multi-tissue loss built from this file covers some labels and not others, and nothing in
the file tells a caller which. Check that a label is present before you rely on its group.

**Do not read the 14 as a count of cell types.** It is this document's own count of proposed
groups. A manuscript framing of "14 cell types" traces to a different quantity, the stage count
of the DanioCell atlas, and is not supported by anything in this repository. The cell-type
number here is 154 labels and 304 heads, as in §10.

**How to check.**

```bash
grep -oE '^### [0-9]+\. .*\([0-9]+ celltypes?\)' \
  docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md \
  | grep -oE '[0-9]+ celltypes?' | grep -oE '^[0-9]+' \
  | python3 -c "import sys; v=[int(x) for x in sys.stdin]; print('groups=%d sum=%d' % (len(v), sum(v)))"
python3 -c "
import json
d = json.load(open('data/celltype_tissue_groups_refined.json'))
print('stated total:', d['validation_summary']['total_celltypes'])
print('groups:', len(d['tissue_groups']),
      'members:', sum(len(v['celltypes']) for v in d['tissue_groups'].values()))
print('celltype_to_group_mapping entries:', len(d['celltype_to_group_mapping']))"
```

---

## What this file does not cover

- The published manuscript text. It lives in a separate repository and is not released here.
- Claims in unpublished internal documents. Those documents are not part of this release.
- Numbers you generate yourself. This file bounds what is committed here, not what you run.

If you find a committed number this file does not bound, treat it as unverified and ask before
you quote it.
