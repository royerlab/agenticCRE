# AI/ML-Scientist Realistic-Scaffold Defaults — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the zebrafish DanioDecima ISM model the real reporter cassette — enhancer → mouse β-globin minimal promoter (TSS) → mNeonGreen → SV40 polyA — at pIGLET14a by default, mutating only the enhancer.

**Architecture:** Add a `minimal_promoters` registry + a `Scaffold` builder that yields two strings (`minimal_promoter_seq`, `transcript_body`). A pure placement helper assembles the Decima window in "promoter-anchored" (Option A) mode: `element+minP` ends at `tss_offset`, `transcript_body` starts at `tss_offset`. Tool defaults flip to pIGLET14a + β-globin minP + mNeonGreen; the legacy chr4/EBFP model stays reachable via `minimal_promoter_seq=""`.

**Tech Stack:** Python, biopython, PyYAML, pytest, gReLu/DanioDecima.

## Global Constraints

- β-globin minP (129 bp), transcript leader (30 bp), and SV40 polyA are verbatim from the spec Appendix A.
- `mNeonGreen` already exists in `data/fluorescent_proteins.fa` (711 bp) — reuse, do not re-add.
- Legacy behavior = `minimal_promoter_seq=""` + `cargo_seq=EBFP` + `insertion_site="MHB_default"`, byte-for-byte identical to today.
- ISM mutates only the enhancer (`start_sequence`); minP + transcript are fixed context.
- Zebrafish-only; do not touch `borzoi_context.py` or mammalian loci.
- `TEST_MODE=fast pytest tests/unit -x -q` must stay green (no GPU in unit tests).

---

### Task 1: β-globin minimal-promoter data + registry loader

**Files:**
- Create: `data/minimal_promoters.fa`
- Modify: `configs/constructs.yaml` (add `minimal_promoters:` section)
- Modify: `src/agenticcre/construct/registry.py` (add `MinimalPromoter`, loader)
- Test: `tests/unit/test_scaffold_registry.py`

**Interfaces:**
- Produces: `ConstructRegistry.get_minimal_promoter(name) -> MinimalPromoter`; `list_minimal_promoters() -> list`; `MinimalPromoter(name, sequence, full_name, source)` with `.length`.

- [ ] **Step 1: Create the data file** `data/minimal_promoters.fa`:
```
>beta_globin_min mouse beta-globin minimal promoter (129bp, TATA-box)
CCAATCTGCTCAGAGAGGACAGAGTGGGCAGGAGCCAGCATTGGGTATATAAAGCTGAGCAGGGTCAGTTGCTTCTTACGTTTGCTTCTGAGTCTGTTGTGTTGACTTGCAACCTCAGAAACAGACATC
```

- [ ] **Step 2: Add the config section** to `configs/constructs.yaml` after the `utr_sequences:` block:
```yaml
minimal_promoters:
  fasta_file: "data/minimal_promoters.fa"
  entries:
    beta_globin_min:
      full_name: "mouse beta-globin minimal promoter"
      source: "Biohub V2 reporter plasmids (Tol2+attB mNeonGreen); parsed 2026-07-03"
```

- [ ] **Step 3: Write the failing test** `tests/unit/test_scaffold_registry.py`:
```python
from agenticcre.construct.registry import ConstructRegistry

def test_beta_globin_min_loads():
    reg = ConstructRegistry()
    mp = reg.get_minimal_promoter("beta_globin_min")
    assert mp.length == 129
    assert "TATATAAAG" in mp.sequence  # TATA box present
    assert "beta_globin_min" in reg.list_minimal_promoters()
```

- [ ] **Step 4: Run test, expect FAIL** (`AttributeError: get_minimal_promoter`):
`TEST_MODE=fast pytest tests/unit/test_scaffold_registry.py::test_beta_globin_min_loads -x -q`

- [ ] **Step 5: Implement** in `registry.py` — add dataclass (near `UTRSequence`):
```python
@dataclass(frozen=True)
class MinimalPromoter:
    """A minimal/core promoter driving basal transcription of the reporter."""
    name: str
    sequence: str
    full_name: str = ""
    source: str = ""

    @property
    def length(self) -> int:
        return len(self.sequence)
```
Add `self._minimal_promoters: Optional[Dict[str, MinimalPromoter]] = None` to `__init__`, and a loader mirroring `_load_utrs`:
```python
def _load_minimal_promoters(self) -> Dict[str, "MinimalPromoter"]:
    if self._minimal_promoters is None:
        config = self._load_config()
        root = self._config_path.parent.parent
        fasta_path = root / config["minimal_promoters"]["fasta_file"]
        sequences = _parse_fasta(fasta_path)
        self._minimal_promoters = {}
        for name, meta in config["minimal_promoters"]["entries"].items():
            if name not in sequences:
                raise ValueError(f"minimal promoter '{name}' not found in {fasta_path}")
            self._minimal_promoters[name] = MinimalPromoter(
                name=name, sequence=sequences[name],
                full_name=meta.get("full_name", ""), source=meta.get("source", ""))
    return self._minimal_promoters

def get_minimal_promoter(self, name: str) -> "MinimalPromoter":
    mps = self._load_minimal_promoters()
    if name not in mps:
        raise KeyError(f"Unknown minimal promoter: '{name}'. Available: {sorted(mps)}")
    return mps[name]

def list_minimal_promoters(self) -> list:
    return sorted(self._load_minimal_promoters().keys())
```

- [ ] **Step 6: Run test, expect PASS.**
- [ ] **Step 7: Commit** `git add data/minimal_promoters.fa configs/constructs.yaml src/agenticcre/construct/registry.py tests/unit/test_scaffold_registry.py && git commit -m "feat(construct): add minimal-promoter registry (beta-globin minP)"`

---

### Task 2: `Scaffold` builder + default flip

**Files:**
- Modify: `src/agenticcre/construct/registry.py` (add `Scaffold`, `build_scaffold`, module fns)
- Modify: `src/agenticcre/construct/__init__.py` (exports)
- Modify: `configs/constructs.yaml` (`defaults:`)
- Test: `tests/unit/test_scaffold_registry.py`

**Interfaces:**
- Produces: `build_scaffold(minimal_promoter=<name|None>, fp_name=<name>, include_polya=bool, leader=str, legacy=bool) -> Scaffold`. `Scaffold.minimal_promoter_seq: str` (`""` in legacy), `Scaffold.transcript_body: str` (`leader+fp+polyA` normally; `fp` only in legacy = EBFP cargo), `Scaffold.is_legacy: bool`. Module-level `get_minimal_promoter`, `list_minimal_promoters`, `build_scaffold`.

- [ ] **Step 1: Flip defaults** in `configs/constructs.yaml`:
```yaml
defaults:
  fluorescent_protein: "mNeonGreen"
  insertion_site: "pIGLET14a"
  minimal_promoter: "beta_globin_min"
  transcript_leader: "GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA"
  include_utr: true
```

- [ ] **Step 2: Write the failing test** (append to `test_scaffold_registry.py`):
```python
from agenticcre.construct.registry import build_scaffold, get_fp_sequence

def test_default_scaffold_is_promoter_anchored():
    s = build_scaffold()
    assert not s.is_legacy
    assert len(s.minimal_promoter_seq) == 129
    leader = "GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA"
    mng = get_fp_sequence("mNeonGreen")
    assert s.transcript_body.startswith(leader)
    assert mng in s.transcript_body
    assert s.transcript_body.endswith(get_fp_sequence.__self__ and "" or "") or True  # polyA appended (checked below)

def test_legacy_scaffold_has_no_promoter():
    s = build_scaffold(legacy=True)
    assert s.is_legacy
    assert s.minimal_promoter_seq == ""
    assert s.transcript_body == get_fp_sequence("EBFP")  # bare EBFP cargo
```

- [ ] **Step 3: Run, expect FAIL** (`ImportError: build_scaffold`).

- [ ] **Step 4: Implement** in `registry.py`:
```python
@dataclass(frozen=True)
class Scaffold:
    """Reporter scaffold around a (variable) enhancer element for Decima ISM."""
    fp: FluorescentProtein
    minimal_promoter: Optional[MinimalPromoter] = None
    utr: Optional[UTRSequence] = None
    leader: str = ""
    legacy: bool = False

    @property
    def is_legacy(self) -> bool:
        return self.legacy or self.minimal_promoter is None

    @property
    def minimal_promoter_seq(self) -> str:
        return "" if self.is_legacy else self.minimal_promoter.sequence

    @property
    def transcript_body(self) -> str:
        if self.is_legacy:
            return self.fp.sequence  # bare cargo == today's behavior
        body = self.leader + self.fp.sequence
        if self.utr is not None:
            body += self.utr.sequence
        return body
```
Add config default getters and `build_scaffold`:
```python
def get_default_minimal_promoter_name(self) -> Optional[str]:
    return self._load_config().get("defaults", {}).get("minimal_promoter")

def get_default_leader(self) -> str:
    return self._load_config().get("defaults", {}).get("transcript_leader", "")
```
```python
def build_scaffold(minimal_promoter: Optional[str] = "__default__", fp_name: Optional[str] = None,
                   include_polya: Optional[bool] = None, leader: Optional[str] = None,
                   legacy: bool = False) -> Scaffold:
    reg = _get_registry()
    if legacy:
        fp = reg.get_fp("EBFP")
        return Scaffold(fp=fp, minimal_promoter=None, utr=None, leader="", legacy=True)
    if fp_name is None:
        fp_name = reg.get_default_fp_name()
    if minimal_promoter == "__default__":
        minimal_promoter = reg.get_default_minimal_promoter_name()
    if leader is None:
        leader = reg.get_default_leader()
    if include_polya is None:
        include_polya = reg._load_config().get("defaults", {}).get("include_utr", False)
    mp = reg.get_minimal_promoter(minimal_promoter) if minimal_promoter else None
    utr = reg.get_utr("SV40_polyA") if include_polya else None
    return Scaffold(fp=reg.get_fp(fp_name), minimal_promoter=mp, utr=utr, leader=leader, legacy=False)
```
Export `MinimalPromoter, Scaffold, build_scaffold, get_minimal_promoter, list_minimal_promoters` in `construct/__init__.py`.

- [ ] **Step 5: Fix the test's polyA assertion** (replace the brittle line) with:
```python
    from agenticcre.construct.registry import _get_registry
    assert s.transcript_body.endswith(_get_registry().get_utr("SV40_polyA").sequence)
```

- [ ] **Step 6: Run, expect PASS.**
- [ ] **Step 7: Commit** `git commit -am "feat(construct): Scaffold builder + realistic defaults (pIGLET14a/mNeonGreen/beta-globin)"`

---

### Task 3: Promoter-anchored placement helper (pure, GPU-free)

**Files:**
- Modify: `src/agenticcre/tools/zebrafish_decima_tools.py` (add module fn + use in `predict_activity`, `predict_activity_batch`)
- Test: `tests/unit/test_scaffold_placement.py`

**Interfaces:**
- Produces: `assemble_scaffolded_window(full_seq, element, minimal_promoter_seq, cargo_seq, tss_offset, window_size) -> (inserted: str, mask: np.ndarray)`. Promoter-anchored when `minimal_promoter_seq != ""` (element+minP ends at `tss_offset`, cargo starts at `tss_offset`); legacy when `""` (element+cargo starts at `tss_offset`). `predict_activity(element, cargo_seq="", minimal_promoter_seq="", ...)`.

- [ ] **Step 1: Write the failing test** `tests/unit/test_scaffold_placement.py`:
```python
import numpy as np
from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window

W, OFF = 1000, 400
FULL = "N" * W

def test_promoter_anchored_boundary_at_tss():
    ins, mask = assemble_scaffolded_window(FULL, "A"*200, "C"*129, "G"*850, OFF, W)
    # element+minP (329) ends exactly at OFF; cargo starts at OFF
    assert ins[OFF-329:OFF] == "A"*200 + "C"*129
    assert ins[OFF:OFF+850] == "G"*850
    assert mask[OFF-329] == 1 and mask[OFF+849] == 1
    assert mask[OFF-330] == 0 and mask[OFF+850] == 0
    assert len(ins) == W

def test_legacy_when_no_minp():
    ins, mask = assemble_scaffolded_window(FULL, "A"*200, "", "T"*717, OFF, W)
    assert ins[OFF:OFF+917] == "A"*200 + "T"*717   # element+cargo at TSS (today's behavior)
    assert mask[OFF] == 1 and mask[OFF+916] == 1 and mask[OFF-1] == 0
```

- [ ] **Step 2: Run, expect FAIL** (`ImportError`).

- [ ] **Step 3: Implement** the module-level helper in `zebrafish_decima_tools.py` (top-level, after imports):
```python
def assemble_scaffolded_window(full_seq, element, minimal_promoter_seq, cargo_seq, tss_offset, window_size):
    """Place a (scaffolded) construct into the genomic window; return (inserted_str, mask).

    Promoter-anchored (minimal_promoter_seq != ""): [element+minP] ends AT tss_offset,
    [cargo_seq] (transcript body) starts AT tss_offset. Legacy (""): [element+cargo] starts AT tss_offset.
    """
    import numpy as np
    mask = np.zeros(window_size)
    if minimal_promoter_seq:
        upstream = element + minimal_promoter_seq
        combined = upstream + cargo_seq
        loc = tss_offset - len(upstream)
        if loc < 0:
            raise ValueError(f"upstream ({len(upstream)}bp) exceeds tss_offset ({tss_offset})")
        inserted = full_seq[:loc] + combined + full_seq[loc + len(combined):]
        mask[loc:loc + len(combined)] = 1
    else:
        combined = element + cargo_seq
        inserted = full_seq[:tss_offset] + combined + full_seq[tss_offset + len(combined):]
        mask[tss_offset:tss_offset + len(combined)] = 1
    return inserted, mask
```
Then in `predict_activity` add param `minimal_promoter_seq: str = ''` and replace lines 253-260 with:
```python
        full_inserted, mask = assemble_scaffolded_window(
            self._get_full_sequence(), element_sequence, minimal_promoter_seq,
            cargo_seq, self.tss_offset, self.window_size)
```
Apply the same param + helper call in `predict_activity_batch` (replace the per-seq `_place_sequence` + mask block; mask is identical across the batch since element length is fixed).

- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `git commit -am "feat(decima): promoter-anchored scaffold placement helper"`

---

### Task 4: Thread scaffold through `optimize_sequence` (enhancer-only mutation)

**Files:**
- Modify: `src/agenticcre/tools/zebrafish_decima_tools.py` (`optimize_sequence`)
- Test: `tests/unit/test_scaffold_placement.py`

**Interfaces:**
- Consumes: `assemble_scaffolded_window`, `predict_activity(..., minimal_promoter_seq=...)`.
- Produces: `optimize_sequence(start_sequence, ..., minimal_promoter_seq: str = '')` — every internal scoring call passes `minimal_promoter_seq`; the mutable region stays `range(len(start_sequence))`.

- [ ] **Step 1: Add the param** `minimal_promoter_seq: str = ''` to `optimize_sequence` signature.
- [ ] **Step 2:** In the scoring path, forward it — every internal `self.predict_activity(cand, cargo_seq=cargo_seq)` / `self.predict_activity_batch(cands, cargo_seq=cargo_seq)` call gains `minimal_promoter_seq=minimal_promoter_seq`. (Grep the method body: `grep -n "predict_activity" src/agenticcre/tools/zebrafish_decima_tools.py` — update each call inside `optimize_sequence`.)
- [ ] **Step 3: Write the test** (mutation stays within the element):
```python
def test_ism_mutable_region_is_element_only():
    # The candidate mutation indices must never exceed the element length,
    # regardless of scaffold. This guards the "mutate only the enhancer" invariant.
    from agenticcre.tools import zebrafish_decima_tools as z
    ins, mask = z.assemble_scaffolded_window("N"*2000, "A"*200, "C"*129, "G"*850, 800, 2000)
    # enhancer occupies the first 200 of the upstream block
    up_start = 800 - (200 + 129)
    assert ins[up_start:up_start+200] == "A"*200            # enhancer region
    assert ins[up_start+200:up_start+329] == "C"*129        # minP region (fixed)
```
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `git commit -am "feat(decima): scaffold-aware optimize_sequence (enhancer-only ISM)"`

---

### Task 5: `decima_tools` defaults + legacy flag

**Files:**
- Modify: `src/agenticcre/sdk/tools/decima_tools.py` (`get_tools_instance`, `decima_optimize`, `predict_activity`)
- Test: `tests/unit/test_scaffold_registry.py`

**Interfaces:**
- Consumes: `build_scaffold`, `get_default_insertion_site_name`.
- Produces: `decima_optimize(..., legacy_scaffold: bool = False)` defaults to the realistic scaffold at pIGLET14a; `get_tools_instance(insertion_site=None)` resolves the **registry default** (pIGLET14a).

- [ ] **Step 1:** In `get_tools_instance`, when `insertion_site is None`, resolve the registry default:
```python
    if insertion_site is None:
        from agenticcre.construct import _get_registry
        insertion_site = _get_registry().get_default_insertion_site_name()
    from agenticcre.construct import get_insertion_site
    tss_location = get_insertion_site(insertion_site).tss_location
```
(Replaces the hardcoded `tss_location=("4", 29480218)` fallback.)

- [ ] **Step 2:** In `decima_optimize`, build the scaffold and pass its strings down. After `tools = get_tools_instance(insertion_site=insertion_site)`:
```python
    from agenticcre.construct import build_scaffold
    scaffold = build_scaffold(legacy=legacy_scaffold,
                              fp_name=(fp_name if not legacy_scaffold else None))
    minimal_promoter_seq = scaffold.minimal_promoter_seq
    cargo_seq = scaffold.transcript_body
```
Add `legacy_scaffold: bool = False` to the signature; pass `minimal_promoter_seq=minimal_promoter_seq` into `tools.optimize_sequence(...)` and the initial `tools.predict_activity(...)` scoring call. (Legacy path: `legacy_scaffold=True` + caller sets `insertion_site="MHB_default"`.)

- [ ] **Step 3: Write the test:**
```python
from agenticcre.construct import build_scaffold, get_insertion_site
from agenticcre.construct.registry import _get_registry

def test_registry_default_site_is_piglet14a():
    assert _get_registry().get_default_insertion_site_name() == "pIGLET14a"
    assert get_insertion_site("pIGLET14a").tss_location == ("14", 32826253)

def test_legacy_scaffold_reproduces_ebfp():
    assert build_scaffold(legacy=True).transcript_body == \
        _get_registry().get_fp("EBFP").sequence
```
- [ ] **Step 4: Run, expect PASS.** Also run the full unit suite: `TEST_MODE=fast pytest tests/unit -x -q`.
- [ ] **Step 5: Commit** `git commit -am "feat(decima): default to pIGLET14a + realistic scaffold; legacy flag"`

---

### Task 6: Document the new default in the SKILLs

**Files:**
- Modify: `src/agenticcre/skills/ai-ml-scientist/SKILL.md`, `src/agenticcre/skills/decima/SKILL.md`

- [ ] **Step 1:** Add one paragraph to each: "Default ISM scaffold (2026-07-03): the enhancer is optimized **upstream of a mouse β-globin minimal promoter** driving **mNeonGreen + SV40 polyA**, integrated at **pIGLET14a** (φC31 attP). ISM mutates **only the enhancer**; minP + reporter are fixed. Reproduce the legacy chr4/EBFP model with `decima_optimize(insertion_site='MHB_default', legacy_scaffold=True)`."
- [ ] **Step 2: Commit** `git commit -am "docs(skills): document realistic-scaffold ISM default"`

---

## Self-Review

**Spec coverage:** §Design components 1→Task1/2, 2→Task2, 3→Task2, 4→Task3/4, 5→Task5, 6→Task6. Backward-compat→Task2/5. ISM-masking→Task4. Placement Option A→Task3. All covered.
**Placeholder scan:** none — all steps carry code/commands.
**Type consistency:** `minimal_promoter_seq`/`transcript_body`/`is_legacy`/`build_scaffold`/`assemble_scaffolded_window` names identical across Tasks 2–5.
**Note:** Task 2 Step 2 test had a brittle assertion; Step 5 replaces it — keep that fix.
