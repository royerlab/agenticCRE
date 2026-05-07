# TF roles YAML — schema reference

**Status:** DRAFT — pending PI curation (per D-15 SKILL/data review pattern)
**Curation date:** 2026-05-07
**Data file:** `src/agenticcre/data/tf_roles.yaml`
**Consumer:** PR-E.2's `classify_tfs` MCP tool (see `docs/design/role-based-agent-refactor-DECISIONS.md` D-7)

---

## 1. Purpose

`tf_roles.yaml` is a hand-curated, citation-anchored knowledge base of
transcription factor (TF) → cell-type roles used by the comp-biologist
sub-agent to interpret motif scan results. The motivating problem: a FIMO
scan over a designed CRE will surface dozens of motif hits, many of which
correspond to ubiquitously expressed TFs (SP1, MYC, AP-1) whose presence
does NOT support a cell-type-specific design claim. Without a curated
classifier, the comp-biologist would mistake "found 12 motifs" for "found
12 cell-type-specific drivers."

`classify_tfs` reads this file and returns one of four classes for each
queried TF:

| Class | Meaning | Effect on biologist's claim |
| --- | --- | --- |
| `general-activator` | Broadly expressed positive regulator | Motif presence does NOT support celltype claim |
| `general-repressor` | Broadly expressed negative regulator | Motif presence does NOT support celltype claim |
| `celltype-specific` | Restricted expression / function | Motif presence is supportive evidence for the listed celltype(s) |
| `unknown` | Insufficient curated evidence | Defer to WebFetch / PubMed lookup; flag uncertainty |

Per D-7, the file targets ~150 TFs total: top-50 across each of zebrafish,
human, and mouse. This is large enough to cover the paper's 5 target
tissues (adaxial muscle, neuron eye/brain, LPM/drl, notochord/tbxta,
hematopoietic/vasculature) and the human MPRA cell lines (K562, HepG2,
SKNSH) without becoming a maintenance burden.

---

## 2. Schema

The YAML file is a flat list of entries. Each entry is a dict with five
required fields (`tf`, `organism`, `class`, `celltypes`, `citations`) and
one optional field (`notes`).

### One example per class

#### `celltype-specific`

```yaml
- tf: gata1a                              # canonical gene symbol (ZFIN casing)
  organism: zebrafish                     # zebrafish | human | mouse
  class: celltype-specific                # see classes table above
  celltypes: [erythroid, hematopoietic]   # ≥1 celltype, Decima/gReLU taxonomy
  citations: [PMID:9624462, PMID:9389648] # ≥1 PMID
  notes: >-
    Master regulator of erythroid differentiation; the `vlad tepes`
    (gata1a^m651) mutant lacks blood.
```

#### `general-activator`

```yaml
- tf: SP1
  organism: human
  class: general-activator
  celltypes: []                           # MUST be empty for general-* class
  citations: [PMID:3474602]
  notes: >-
    Ubiquitous GC-box / CpG-island TF; presence of an SP1 motif does NOT
    support a cell-type-specific claim.
```

#### `general-repressor`

```yaml
- tf: REST
  organism: human
  class: general-repressor
  celltypes: []
  citations: [PMID:7697725]
  notes: >-
    Neuron-restrictive silencing factor. Broadly expressed in NON-neural
    tissues to repress neuronal genes; treat as general repressor for CRE
    motif analysis. Also called NRSF.
```

#### `unknown`

```yaml
- tf: SomeNovelTF
  organism: zebrafish
  class: unknown
  celltypes: []
  citations: []                           # may be empty ONLY for unknown class
  notes: >-
    Identified in zebrahub multiome but functional role not established;
    defer to WebFetch lookup at query time.
```

### Field-by-field

| Field | Required? | Constraints |
| --- | --- | --- |
| `tf` | yes | Canonical gene symbol per source-organism convention (see §3). Must be unique within `(organism, tf)`. |
| `organism` | yes | One of `zebrafish`, `human`, `mouse`. (`any` was contemplated in the original D-7 sketch but is NOT used in v1 — every entry is organism-scoped.) |
| `class` | yes | One of `general-activator`, `general-repressor`, `celltype-specific`, `unknown`. |
| `celltypes` | yes | List of strings. MUST be empty `[]` for `general-*` and `unknown`. MUST be non-empty for `celltype-specific`. Names track Decima / gReLU taxonomy where possible. |
| `citations` | yes | List of `PMID:NNNNNNNN` strings, or the placeholder `pending:<gene>_<celltype>` for known-but-unsourced entries. May be empty `[]` ONLY when `class: unknown`. |
| `notes` | no | Free text. Use `>-` block style (folded scalar, no trailing newline) to keep YAML readable. |

---

## 3. Naming conventions

### Gene symbols

| Organism | Convention | Examples |
| --- | --- | --- |
| Zebrafish | lowercase per ZFIN; ohnolog suffixes a/b | `pax2a`, `gata1a`, `mef2ca`, `tbxta` |
| Human | uppercase per HGNC | `PAX6`, `GATA1`, `MEF2C`, `TBXT` |
| Mouse | mixed case per MGI | `Pax6`, `Gata1`, `Mef2c`, `T` |

When an ohnolog pair has functionally diverged (e.g. zebrafish `pax2a` vs
`pax2b`), curate them as separate entries. When they're functionally
redundant in the relevant celltype, the more-studied paralog can stand for
both with a `notes:` mention of the partner.

### Cell-type names

Prefer names that match the Decima / gReLU taxonomy used by the
prediction tools, e.g.:

- `midbrain hindbrain boundary` (NOT `MHB` or `mid-hindbrain`)
- `adaxial cell` (NOT `slow muscle progenitor`)
- `optic cup` (NOT `eye field` or `retinal progenitor`)
- `K562`, `HepG2`, `SKNSH` (canonical MPRA cell lines for human)
- `BMDM` (mouse bone-marrow-derived macrophage)
- `embryonic stem cell` (NOT `mES` or `hES` — the species is on the entry)

This makes the comp-biologist's celltype matching trivial — direct string
comparison against `predict_activity` outputs.

### Citations

Format: `PMID:NNNNNNNN` (no whitespace, exactly one colon).

When the curator was confident about the biological claim but did not have
the precise PMID at curation time, the placeholder `pending:<gene>_<celltype>`
is used (e.g. `pending:GATA1_K562`). Future curation should replace these
with real PMIDs. The current draft has zero `pending:` entries — every
celltype-specific TF has at least one PMID.

---

## 4. Classification methodology

### When to mark `celltype-specific`

Require at least ONE of:

1. Lab-benchmark evidence: TF appears in
   `configs/celltype_mapping_atac_to_decima.yaml` `marker_genes` for the
   listed celltype.
2. Loss-of-function phenotype: knockout / morpholino / mutant produces a
   selective defect in the listed celltype (e.g. `vlad tepes` for gata1a,
   `noi` for pax2a, `chokh` for rx3).
3. Master-regulator evidence: forced expression converts other cells
   toward the listed celltype identity (e.g. MyoD → muscle, Ascl1 →
   neuron, Yamanaka factors → iPSC).

A single canonical PMID covering one of the three is sufficient.

### When to mark `general-activator` / `general-repressor`

Require at least ONE of:

1. Broad-tissue expression in published atlases (Tabula Sapiens, GTEx,
   ZFIN).
2. The motif appears at >50% of active promoters in MPRA or ChIP-seq
   surveys (SP1, MYC, AP-1, CREB, REST in non-neural).
3. A published finding that the TF is required in many cell types
   simultaneously (housekeeping factors).

### When to mark `unknown`

Use sparingly. Reserved for TFs that the curator wanted to include but
could not confidently classify within the 5-minute-per-TF time budget. The
current draft has 0 unknown entries; future PI review may move some
borderline calls into this bucket.

### Tricky calls — guidance

- **REST** is a repressor that is ubiquitous in non-neural tissues, so its
  motif is a generic "non-neural" signal — class `general-repressor`, NOT
  `celltype-specific [neuron]`.
- **TP53 / E2F1 / EZH2** are flagged general because they're broadly
  expressed even though their function is highly context-dependent. They
  are NOT useful design anchors.
- **POU5F1 (OCT4) / NANOG / SOX2** in pluripotency context are
  `celltype-specific [embryonic stem cell]` — restricted expression to
  undifferentiated cells.
- **AP-1, JUN, FOS** are split into a composite `AP1` entry plus the
  individual subunits. Motif scans typically surface "AP-1 motif"; the
  composite entry is a fallback if the scanner returns the family name.

---

## 5. Sources

In order of weight in this draft:

| Source | What was used | Path |
| --- | --- | --- |
| `MHB-benchmark.md` | Target tissue context (MHB at 16hpf) | `docs/research/MHB-benchmark.md` |
| Cell-type mapping config | Marker genes for 5 paper tissues | `configs/celltype_mapping_atac_to_decima.yaml` |
| `peak-seed-analysis.md` | Tissue list, ATAC vs Decima context | `docs/design/peak-seed-analysis.md` |
| Project memory | MHB driver TF list, hematopoietic TFs | `MEMORY.md` (lab-private) |
| `role-based-agent-refactor-DECISIONS.md` D-7 | Schema definition, scope (top-150) | `docs/design/role-based-agent-refactor-DECISIONS.md` |
| Canonical literature | Per-entry PMIDs (developmental biology, MPRA) | NCBI PubMed |

External literature consulted but not exhaustively mined:

- ZFIN gene-ontology / phenotype curation for zebrafish
- HGNC for human gene-symbol canonicalization
- MGI for mouse gene-symbol canonicalization
- The CODA / Malinois paper (PMID:39443786) for K562 / HepG2 / SKNSH
  motif emphasis

---

## 6. Adding a TF — checklist

For future contributors and the eventual PI curation pass:

1. Pick a canonical gene symbol per §3 conventions.
2. Pick a class per §4 methodology.
3. Either (a) supply ≥1 PMID for celltype-specific / general entries, or
   (b) mark class `unknown` with empty `citations`.
4. Use Decima / gReLU celltype names from the existing entries — search
   the file before inventing a new name.
5. Add the entry to the appropriate organism block, in the appropriate
   thematic sub-block (MHB / hematopoietic / muscle / neural / notochord /
   general / other).
6. Run the validation snippet (§7) to confirm the file still parses and
   has the expected key set.

---

## 7. Validation snippet

```bash
python -c "
import yaml
data = yaml.safe_load(open('src/agenticcre/data/tf_roles.yaml'))
print(f'Total entries: {len(data)}')
print(f'By organism:', {o: sum(1 for e in data if e[\"organism\"]==o) for o in set(e['organism'] for e in data)})
print(f'By class:', {c: sum(1 for e in data if e[\"class\"]==c) for c in set(e['class'] for e in data)})
required = {'tf', 'organism', 'class', 'celltypes', 'citations'}
missing = [(i, e['tf'], required - e.keys()) for i, e in enumerate(data) if not required.issubset(e.keys())]
print('Missing keys:', missing if missing else 'NONE')
"
```

Expected output for the v1 draft:

```
Total entries: 150
By organism: {'zebrafish': 50, 'human': 50, 'mouse': 50}
By class: {'celltype-specific': 117, 'general-activator': 26, 'general-repressor': 7}
Missing keys: NONE
```

---

## 8. Open issues — flagged for PI

These are gaps the v1 curator could not close in the 3-hour time budget.
PR-E.2 should not block on them, but they should be addressed in the
first PI review pass.

1. **No `unknown` entries in the v1 draft.** Every TF was force-classified
   into one of the three real classes. PI may want to demote some
   borderline calls (e.g. `BCL6`, `KLF15`, `FGF8a` parental knowledge) to
   `unknown` to honestly express uncertainty.

2. **Mouse coverage is shallowest** by design — the paper focuses on
   zebrafish. If a follow-up project requires deep mouse coverage (e.g.
   for the comparative-genomics chapter), expand the mouse list to ~80
   with separate ohnolog / paralog entries.

3. **JASPAR2024 motif gaps** flagged in `MEMORY.md`: JASPAR2024 has no
   explicit OTX / EN / GBX / LMX / DMBX1 motifs (absorbed into a generic
   homeodomain consensus). The TFs ARE in this YAML, but downstream
   `fimo_scan` (PR-E.2) will need a HOCOMOCO or Vierstra motif database to
   surface them. Document the database choice in the comp-biologist Skill
   when PR-E.2 ships.

4. **Tissue coverage gaps for paper targets:**
   - **LPM / drl** — only `etv2`, `fli1a`, `tal1` directly relevant; no
     dedicated drl marker TF (drl is itself a paralog of dre7;
     `draculin` / `drl` enhancer is well characterized but the trans-
     factor list is short).
   - **Adaxial muscle vs slow muscle** — `myf5` is listed for adaxial,
     but the slow-twitch lineage-specific TF `prdm1a/blimp1` is missing.
     Add in next pass if slow muscle becomes a target.

5. **Cell-type taxonomy mismatches.** The exact strings used in
   `predict_activity` outputs (Decima / gReLU) should be verified against
   `decima_list_celltypes()`. Some entries may need celltype-name fixes
   after that round-trip check (e.g. is it `optic cup` or `optic vesicle`
   in the Decima taxonomy?).

6. **Citation density is uneven.** Most entries have 1 PMID; a few (gata1a,
   pax2a, otx1) have 2. PI may wish to enrich / replace per
   personal-knowledge papers from the lab's MHB and hematopoietic
   benchmarks.

7. **AP-1 composite.** `AP1` is curated as a single human entry alongside
   its `JUN` / `FOS` subunits. Motif-scan output may surface either; the
   classifier should treat all three as equivalent. Consider adding a
   `aliases:` field in v2 to make this relationship explicit.

---

## 9. Decisions enforced

- **D-7** — Top-150 across zebrafish + human + mouse, four-class
  schema (`general-activator | general-repressor | celltype-specific |
  unknown`), citations required for non-`unknown` entries.
- **D-15** — File flagged `[SKILL.md REVIEW REQUESTED]` at PR open
  because curated knowledge needs PI review even when the artifact is
  YAML rather than Markdown.
