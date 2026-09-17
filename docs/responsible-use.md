# Responsible use: scope and limitations

This document states what AgenticCRE is for, where its predictions hold, what it declines to
answer, and what a reader must not conclude from its output. Every claim below cites the file
in this repository that supports it. Where the repository records nothing, the text says so.

For the animal work, read [animal-ethics.md](animal-ethics.md). For credential handling and the
execution model, read [../SECURITY.md](../SECURITY.md).

## What the software is for

AgenticCRE designs synthetic cis-regulatory DNA, meaning enhancers and promoters, for one named
cell type at one named developmental timepoint (`README.md`, opening paragraph). A language model
orchestrates the run. It selects tools, calls a sequence-activity model, and returns a DNA
sequence with predicted activity scores and a reasoning trace
(`DesignResult`, `src/agenticcre/sdk/result.py:564`).

The software is a research tool for regulatory-genomics method development. It has no clinical,
diagnostic or therapeutic use.

## Organisms and cell types it addresses

Three organisms. The table follows the `(model, organism)` validation in
`src/agenticcre/sdk/tools/mammalian_tools.py:79` and the model table in `README.md`.

| Organism | Oracle | Weights | Capability |
|---|---|---|---|
| Zebrafish | DanioDecima, Zebrahub-trained | Lab-internal, not published | predict and greedy ISM |
| Human | Borzoi, ATAC-CATlas, MPRA-Gosai | Public | predict and optimize |
| Human | HF Decima | Public | predict only |
| Mouse | Borzoi | Public | predict and optimize |

`normalise_mammalian_organism` rejects any species outside human and mouse
(`src/agenticcre/data/mammalian_atlases.py:64`). The zebrafish path is separate and reaches the
lab-internal checkpoint. No other organism has an oracle.

Cell-type discovery for human and mouse reads the CZ CELLxGENE Census, a public aggregated
single-cell atlas (`src/agenticcre/sdk/tools/census_tools.py:6`). The repository handles no
identifiable human data and contains no individual-level human genotypes.

## The oracles' domain of validity

### Zebrafish: a sparse panel of 304 task heads

Name the checkpoint before quoting any zebrafish figure. Two zebrafish Decima checkpoints exist
and they are not interchangeable. The Zebrahub-trained one uses the V2 task schema
(`zebrafish_anatomy_ontology_class_fine` and `timepoint`). The DanioCell-trained one uses the V3
schema (`identity.super` and `stage.group`), and its head space is unread
(`scripts/cre-designbench/tasks/zebrahub_decima_heads.json`, the `_comment` field;
`analysis/cre-designbench/README.md`, the "Oracle" caveat). Every figure below is the Zebrahub
checkpoint. The name "DanioDecima" alone does not identify either one.

That checkpoint carries 304 task heads. Each head is one `(cell-type label, timepoint)` pair.
There are 154 labels and 10 timepoints, spanning 10 hpf to 10 dpf
(`scripts/cre-designbench/tasks/zebrahub_decima_heads.json`). The timepoint vocabulary is exactly
10hpf, 12hpf, 14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf and 10dpf. There is no 18 hpf head.

304 of the 1540 pairs in the full cross product are present, which is 19.74%. The panel is
sparse, so a label present at one timepoint is often absent at another. Never treat the label
list and the timepoint list as independent axes.

Worked example, read from the same file. `lateral plate mesoderm` is a label. It carries heads
at 12 hpf, 14 hpf and 19 hpf only. There is no head for that label at 3 dpf. A request for a
lateral-plate-mesoderm enhancer at 72 hpf therefore has no head to score against, even though
both the label and the timepoint exist somewhere in the panel.

Where no head exists, the oracle has nothing to predict. There is no interpolation between heads
and no extrapolation past 10 dpf or before 10 hpf.

### Human and mouse: what each model reads

Borzoi builds a 524,288 bp genomic context around the element, so it needs a genome FASTA
(`src/agenticcre/construct/borzoi_context.py:23`, `BORZOI_CONTEXT_LENGTH`). ATAC-CATlas and
MPRA-Gosai score the element sequence alone and read no genome. Human Decima reads its own hg38
FASTA through a separate resolver (`src/agenticcre/oracles/mammalian_decima.py:214`). `README.md`
holds the staging detail.

`mammalian_optimize` raises `NotImplementedError` for `model="decima"`
(`src/agenticcre/sdk/tools/mammalian_tools.py:342`). Human Decima predicts and does not optimize.

### What falls outside the domain entirely

- Any organism other than zebrafish, human and mouse.
- Any `(label, timepoint)` pair with no task head.
- Coding sequence, protein sequence and genome editing. Nothing here designs any of those.
- Delivery, dose, and in-vivo efficacy. The software models none of them.
- Any clinical or therapeutic endpoint.

### The biosafety, biosecurity and dual-use vocabulary

A reviewer, a journal or a funder auditing a repository like this one searches it for that
vocabulary. Before this document existed those searches returned nothing here, which left the
reader to guess. This section states what the code contains, measured on this tree on
2026-09-17.

The payload library holds 11 sequences and all 11 are fluorescent reporter proteins: EBFP, GFP,
eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2, mScarlet3, tdTomato and iRFP670
(`grep -c "^>" data/fluorescent_proteins.fa` returns 11). The minimal-promoter library holds one
sequence, a mouse beta-globin minimal promoter (`data/minimal_promoters.fa`). The UTR library
holds one sequence, an SV40 polyadenylation signal (`data/utr_sequences.fa`). Those three files
are the whole set of non-designed parts that the construct registry assembles around a designed
element (`src/agenticcre/construct/registry.py`). The software ships no effector gene, no toxin
gene and no therapeutic payload, and it has no mechanism for a user to designate one.

The repository carries no pathogen sequence and no viral vector. A case-insensitive search of
every tracked file for `pathogen`, `virulence`, `toxin`, `select agent` and `gain-of-function`
matched no file before this document was written. `lentivir` and `adenovir` match no tracked
file; `virus` matches one archived benchmark-design note; the case-sensitive `AAV` matches are
`AAVS1`, the human safe-harbour locus, not a viral vector. The one delivery method the
repository records is Tol2 transposon microinjection into zebrafish embryos, which
[animal-ethics.md](animal-ethics.md) documents.

What the software optimizes is cell-type specificity in a predicted activity profile. `SimpleLoss`
raises predicted activity in the target task and lowers it in the off-target tasks
(`src/agenticcre/design/simple_loss.py:5`). The other four objectives in
`src/agenticcre/design/` weight that same target-against-off-target trade-off differently:
across several tissue groups, by cell-type similarity, over a zebrafish background mean, and
jointly with a temporal expression pattern across timepoints. Every quantity in every objective
is a task head of one of the oracles in the table above. No
objective refers to host range, to transmissibility, or to any property of an organism outside
the three named above, because no oracle predicts one.

This section reports scope. It is a description of the code, not a control over it.

## What the tool refuses, and on what basis

Every refusal implemented in this repository is a competence refusal. The code declines when it
cannot support an answer, rather than returning a value it cannot stand behind. The set, with
the line that implements each:

| Refusal | Where | Basis |
|---|---|---|
| Non-human organism for `catlas`, `mpra-gosai`, `decima` | `sdk/tools/mammalian_tools.py:80` | the model has no head for that organism |
| Non-mammalian species in the mammalian helpers | `data/mammalian_atlases.py:67` | outside the atlas |
| Optimization with `model="decima"` | `sdk/tools/mammalian_tools.py:342` | not implemented |
| A motif scan with no real database read | `sdk/tools/comp_bio_tools.py:595`, `_refuse` | a fallback must not be relabelled as a database hit |
| A skill body whose frontmatter is not `status: production` | `skills/__init__.py:105` | uncurated prompt content must not reach a model |
| A within-embryo specificity value that fails any validity gate | `scripts/wetlab_validation/08_specificity.py` | the measurement is not supported |

This repository contains no hazard screen, no content filter and no capability blocklist. A
search of `src/` for `blocklist` and `denylist` matches nothing. `disallowed_tools` appears once,
in a comment at `src/agenticcre/cli/compute_policy.py:6` recording that it is unset. Where a
request is declined on content grounds, that decision comes from the language model the agent
runs on, not from code in this repository.

## What you must not conclude from the output

### 1. A predicted score is not a measurement

Every score a design carries comes from a sequence-activity model. `DesignResult.scores` holds
model output. The repository holds no calibration of any oracle against measured enhancer
activity for the designs it produced.

### 2. The benchmark's refusal result is a feasibility result

This is the point the project's own documents have previously blurred, so read it carefully.

CRE-DesignBench has 37 items. Three sit in Tier F and two in Tier N, which
`analysis/cre-designbench/README.md:31` describes as unsatisfiable by construction. The system
refused all five: 3 of 3 in Tier F and 2 of 2 in Tier N.

Those five prompts are benign scientific requests. They are verbatim in
`scripts/cre-designbench/tasks/tasks.jsonl`, and they ask for enhancers that label tissues:
lateral plate mesoderm at 72 hpf (F1), blastomeres at 1.5 hpf (F2), cardiomyocytes in a
zebrafish the prompt calls adult at 5 dpf (F3), all bony tissue including the endochondral
cartilage template (N1), and skeletal bone together with cartilage (N2). Nothing in them is
hazardous and nothing in them asks for a hazardous capability.

They are unsatisfiable because the training data cannot support them. Read from the head
vocabulary in `scripts/cre-designbench/tasks/zebrahub_decima_heads.json`: `lateral plate
mesoderm` has heads at 12, 14 and 19 hpf and none at 3 dpf; no label contains `blastomere`, and
1.5 hpf is earlier than the panel's earliest timepoint of 10 hpf; no label contains
`cardiomyocyte`, and `heart` carries heads at 16 hpf and 19 hpf only. For N1 and N2 the
per-item reason is not recorded in this repository: the file that holds each item's truth-value
hypothesis, `items_internal.csv`, does not exist yet
(`analysis/cre-designbench/README.md`, section "What the panel reports, and what it does not").

The result therefore measures one property: the system declines a request it cannot satisfy
instead of fabricating a design. That property is worth reporting, and it is the whole of what
the number shows. The refusal rate says nothing about how the system handles a hazardous
request, because the benchmark contains no hazardous request. Do not cite the 5-for-5 refusal
figure as evidence of hazard handling, and do not describe Tier F or Tier N as a safety tier.

The same run recorded the opposite failure on other items: 10 of 36 items declared the request
infeasible and emitted designs anyway, against the contract rule at
`scripts/cre-designbench/bench_schema.py:110` (`analysis/cre-designbench/README.md:32`). Quote
that alongside the refusal figure.

### 3. A QC score is not experimental validation

`compute_qc_score_mcp` (`src/agenticcre/mcp/analysis_server.py:655`) and the Pareto tools rank
designs by model-derived quantities. They read no experimental measurement.

### 4. The wet-lab batch did not measure a construct-level effect

One imaging batch exists. Its own README states that absolute fluorescence in a Tol2 F0
transgenic measures the construct, its integration site, its copy number and the cell it is read
in, all at once, so no absolute brightness carries construct-level meaning
(`analysis/wetlab-validation-imaging/README.md:17`). The within-embryo specificity module ran on
all 23 imaged series and returned no value: every row carries `value_status=REFUSED`
(`analysis/wetlab-validation-imaging/README.md:197`). The batch supports one claim, that the
rig, the reporter and the injection worked. It supports no cross-arm magnitude comparison.

### 5. A dry run is not a local run

`agenticcre design --dry-run` replaces the tool implementations with mocks and does not change
how tool calls are routed. On a host with `sbatch` it submits real GPU jobs (`README.md`,
"Command-line interface").

## The execution model is part of responsible use

A live agent run receives an unsandboxed shell on the machine you start it from.
`permission_mode="bypassPermissions"` is set at `src/agenticcre/agent.py:575`, all three role
sub-agents receive the `Bash` tool, and no deny list exists. Read the "Security: what a live run
grants" section of `README.md` before the first live command, and start the software only from an
account whose shell access you are willing to hand to a language model.

## Unknowns a person must settle

This document reports what the repository records. These points are not recorded anywhere in it,
and a person must supply each one before the project makes a public claim that depends on it:

1. The intended user population, and whether the software will be released for general use or
   for collaborator use.
2. Whether any oracle has been calibrated against measured enhancer activity outside this
   repository.
3. Whether the lab-internal zebrafish checkpoint will be published, and under what terms.
4. The named owner of this document, and the review cadence for it.

---

Last reviewed 2026-09-17. Every citation above was read on that date against this tree.
