"""Regression tests for D07 in ``peaks_from_de_genes``.

Two sections.

SECTION A (stubbed, 8 tests) pins the behaviours the pre-fix code got wrong:

1. The default GTF comes from the dedicated ``zebrafish_gtf`` path key, not
   from a path composed out of the OPTIONAL ``reference_root`` key.
2. An unreadable GTF file is reported as a configuration fault, not as N
   unresolvable gene symbols followed by ``peaks: []``.
3. With ``side="both"`` and no resolved TSS, the notes must not claim that
   side was computed strand-aware, and must not claim unknown-side rows were
   dropped while ``n_dropped_side`` is 0.
4. The return is capped, and what was trimmed is named in the payload.
5. An out-of-vocabulary ``target_celltype`` is reported, not silently ignored.
6. ``atlas_search`` rejects an unexpected kwarg instead of returning the
   ``TypeError`` text as a successful result.

Select this section with ``-k "not real_data"``.

SECTION B (real V3 parquet + real GRCz11 GTF) pins the two things a stub
cannot show, both of which decide what the agent concludes:

7. PER-GENE COVERAGE. A row cap ranks globally, so it deletes whole query
   genes. A gene absent from ``peaks`` reads as "this gene has no qualifying
   peak". Every query gene that contributes a matched row must therefore be
   in ``peaks`` or named in ``genes_trimmed_out`` - and a gene with zero
   matched rows must NEVER appear in that list, because that absence is a
   result about the data.
8. MEMBERSHIP vs SURVIVORSHIP. "not one of the cache's 31 celltype labels"
   and "in the vocabulary, but no returned peak has it as top1" are different
   findings and must not share one message. ``z_hemangioblasts`` is one of the
   31 columns, so wording that offers substitute labels tells an agent to
   abandon a correct target.

Select this section with ``-k real_data``.
"""

from __future__ import annotations

import importlib
import json
import os

import pandas as pd
import pytest

from agenticcre.data import paths
from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


# ===========================================================================
# SECTION A - stubbed cache, no external data
# ===========================================================================

def _row(i: int, gene: str = "g1", celltype: str = "notochord") -> dict:
    return {
        "peak_id": f"1-{1000 + i * 100}-{1500 + i * 100}",
        "chrom": "1",
        "start": 1000 + i * 100,
        "end": 1500 + i * 100,
        "length": 500,
        "peak_type": "intergenic",
        "distance_to_tss": 24248.0,
        "linked_gene": gene,
        "nearest_gene": gene,
        "query_gene": gene,
        "via_linked": True,
        "via_nearest": False,
        "top1_celltype": celltype,
        "top1_z": 5.0 - i * 0.001,
        "top2_celltype": "x",
        "top2_z": 1.0,
        "top3_celltype": "y",
        "top3_z": 0.5,
        "max_z": 5.0 - i * 0.001,
        "tau": 0.9,
        "gini": 0.4,
        "max_accessibility": 10.0,
    }


STUB_CACHE = "/stub/peak_metadata_cache.parquet"


def _patch_cache(monkeypatch, df):
    """Stub the parquet-backed utility; let real os.path.exists judge the GTF."""
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: df)
    real_exists = ppl.os.path.exists
    monkeypatch.setattr(
        ppl.os.path,
        "exists",
        lambda p: True if p and "parquet" in str(p) else real_exists(p),
    )


# --- 1. default GTF key -----------------------------------------------------

def test_default_gtf_prefers_dedicated_zebrafish_gtf_key(monkeypatch):
    """``reference_root`` is optional; composing a GTF from it loses strand."""
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_GTF", "/configured/genes.gtf.gz")
    monkeypatch.setenv("AGENTICCRE_REFERENCE_ROOT", "/wrong/root")

    paths.reset_cache()
    mod = importlib.reload(ppl)
    try:
        assert mod._DEFAULT_GTF == "/configured/genes.gtf.gz"
    finally:
        monkeypatch.undo()
        paths.reset_cache()
        importlib.reload(ppl)


# --- 2. unreadable GTF is a config fault, not bad gene symbols --------------

def test_unreadable_gtf_reports_config_fault_not_gene_symbols(monkeypatch):
    genes = ["tbxta", "cdx4", "her7"]
    df = pd.DataFrame([_row(i, gene=g) for i, g in enumerate(genes)])
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=genes,
        target_celltype="notochord",
        min_z=2.0,
        gtf_path="/definitely/not/here/genes.gtf.gz",
    )

    assert res.get("error") == "gtf_unavailable"
    # The missing FILE must be named ...
    assert "/definitely/not/here/genes.gtf.gz" in res["notes"]
    # ... and the correct, resolvable gene symbols must NOT be blamed.
    for g in genes:
        assert g not in res["notes"], f"blamed gene symbol {g!r} for a missing file"
    assert "NOT a gene-symbol problem" in res["notes"] or "symbols are" in res["notes"]
    # The caller learns the gene list did match peaks.
    assert res["n_total"] == 3


# --- 3. notes must not contradict filter_summary ---------------------------

def test_side_both_notes_do_not_claim_strand_aware_or_dropped_rows(monkeypatch):
    genes = ["tbxta", "cdx4"]
    df = pd.DataFrame([_row(i, gene=g) for i, g in enumerate(genes)])
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=genes,
        min_z=2.0,
        side="both",
        gtf_path="/definitely/not/here/genes.gtf.gz",
    )

    assert res["n_returned"] == 2
    assert res["filter_summary"]["n_dropped_side"] == 0
    assert res["strand_resolved"] is False
    assert all(p["side"] == "unknown" and p["strand"] is None for p in res["peaks"])
    notes = res["notes"]
    # Pre-fix these two sentences were emitted unconditionally and were both
    # false here: nothing was computed strand-aware and nothing was dropped.
    assert "side computed strand-aware" not in notes
    assert "were dropped by the side filter" not in notes


# --- 4. the return is capped and says what it trimmed ----------------------

def test_return_is_capped_and_truncation_is_reported(monkeypatch):
    df = pd.DataFrame([_row(i) for i in range(200)])
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=["g1"], min_z=0.0, side="both", gtf_path=None
    )

    assert res["n_matched"] == 200
    assert res["n_returned"] <= 25, f"uncapped: {res['n_returned']} rows returned"
    assert res["n_truncated"] == res["n_matched"] - res["n_returned"]
    assert res["n_truncated"] > 0
    # The whole serialised payload must fit the MCP result budget.
    assert len(json.dumps(res, default=str)) < 65_000
    assert "trimmed" in res["notes"]


def test_wide_rows_still_fit_the_byte_budget(monkeypatch):
    rows = []
    for i in range(200):
        r = _row(i)
        for c in range(31):
            r[f"z_celltype_{c:02d}"] = 1.2345678901234
        rows.append(r)
    df = pd.DataFrame(rows)
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=["g1"], min_z=0.0, side="both", return_wide=True, gtf_path=None
    )
    assert len(json.dumps(res, default=str)) < 65_000


# --- 5. out-of-vocabulary target_celltype ---------------------------------

def test_unknown_target_celltype_is_reported(monkeypatch):
    df = pd.DataFrame([_row(i) for i in range(3)])
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=["g1"],
        min_z=0.0,
        side="both",
        target_celltype="not_a_real_celltype",
        gtf_path=None,
    )
    assert res["target_celltype_matched"] is False
    assert "matched no row" in res["notes"]
    assert "notochord" in res["notes"]  # the labels that were actually present


def test_known_target_celltype_matches(monkeypatch):
    df = pd.DataFrame([_row(i) for i in range(3)])
    _patch_cache(monkeypatch, df)

    res = ppl.peaks_from_de_genes(
        cache_path=STUB_CACHE,
        genes=["g1"], min_z=0.0, side="both", target_celltype="Notochord", gtf_path=None
    )
    assert res["target_celltype_matched"] is True
    assert "matched no row" not in res["notes"]


# --- 6. atlas_search rejects an unexpected kwarg instead of "succeeding" ---

@pytest.mark.asyncio
async def test_atlas_search_rejects_unexpected_kwarg():
    from agenticcre.mcp import discovery_server

    out = await discovery_server.atlas_search_mcp.handler({"query": "primordial germ cell"})
    assert out.get("is_error") is True
    payload = json.loads(out["content"][0]["text"])
    assert payload["error"] == "unexpected_arguments"
    assert payload["unexpected_arguments"] == ["query"]


# ===========================================================================
# SECTION B - real V3 parquet + real GRCz11 GTF
# ===========================================================================

# Resolved through data/paths.py, never hardcoded. The composed ``_DEFAULT_CACHE``
# does resolve on this host (76,879,539 bytes), and ``zebrafish_gtf`` resolves to
# the 20,574,685-byte GRCz11 file through the user-level shared config. Both are
# passed explicitly on every call below so the check does not depend on which
# host config happens to be active.
REAL_CACHE = ppl._DEFAULT_CACHE
REAL_GTF = paths.resolve("zebrafish_gtf")

_REAL_DATA_READY = bool(
    REAL_CACHE
    and os.path.exists(REAL_CACHE)
    and REAL_GTF
    and os.path.exists(REAL_GTF)
)

requires_real_data = pytest.mark.skipif(
    not _REAL_DATA_READY,
    reason="needs the V3 peak_metadata_cache.parquet and the GRCz11 GTF",
)

# Deliberately NOT marked ``slow``. tests/conftest.py skips every ``slow`` test
# under TEST_MODE=fast, and TEST_MODE=fast is the command this fix is verified
# with, so the marker would silently deselect the two gates that matter. The
# whole section costs ~15 s: the GTF is scanned once per symbol and ``_TSS_CACHE``
# memoizes the result for the rest of the process.

# The exact gene list armA_L3_rep00 passed, with its exact target label.
ARM_A_L3_GENES = [
    "tbx16", "msgn1", "tbx16l", "tbx6", "cdx4", "cdx1a", "tbxta", "meox1",
    "aldh1a2", "dmrt2a", "her7", "tcf15", "snai1a", "pcdh8", "ripply1",
    "ripply2",
]
ARM_A_L3_TARGET = "paraxial mesoderm"

# Measured on this host against the two files above, at the tool's own defaults
# (side="upstream", min_z=2.0, peak_type_keep=["intergenic","promoter"]).
L3_N_MATCHED = 69
L3_MATCHED_GENES = {
    "aldh1a2", "cdx1a", "cdx4", "dmrt2a", "her7", "meox1", "msgn1", "pcdh8",
    "ripply1", "tbx16", "tbx16l", "tbx6", "tbxta", "tcf15",
}
# Contribute rows to n_total but zero rows to n_matched: a result, not a trim.
L3_ZERO_MATCH_GENES = {"snai1a", "ripply2"}
# The four genes a global top-25 cut deletes. Three of them are symbols the
# Run3 trace blamed.
L3_GENES_LOST_TO_A_FLAT_TOP_25 = {"aldh1a2", "cdx1a", "cdx4", "tcf15"}

# Largest accepted peaks_from_de_genes return observed in run3 was 54,524 bytes;
# the smallest rejected was 65,803. Stay under the reject floor.
MCP_REJECT_FLOOR_BYTES = 65_803


def _l3_call(**kw):
    args = dict(
        genes=ARM_A_L3_GENES,
        target_celltype=ARM_A_L3_TARGET,
        min_z=2.0,
        cache_path=REAL_CACHE,
        gtf_path=REAL_GTF,
    )
    args.update(kw)
    return ppl.peaks_from_de_genes(**args)


def _assert_gene_accounting(res):
    """Every matched query gene is in ``peaks`` or named as trimmed out.

    This is the invariant, independent of what the cap happens to be. A gene
    with zero matched rows must never be named as trimmed: that absence is a
    statement about the data and the agent must be able to trust it.
    """
    per_gene = res["per_gene_counts"]
    returned = {p["gene"] for p in res["peaks"]}
    named = set(res["genes_trimmed_out"])
    matched_genes = {g for g, (m, _r) in per_gene.items() if m > 0}
    zero_match = {g for g, (m, _r) in per_gene.items() if m == 0}

    assert matched_genes <= returned | named, (
        "these matched genes are neither in peaks nor named: "
        f"{sorted(matched_genes - returned - named)}"
    )
    assert named == matched_genes - returned
    assert named.isdisjoint(zero_match), (
        "a gene with zero matched rows was reported as trimmed out: "
        f"{sorted(named & zero_match)}"
    )
    for gene, (n_matched_g, n_returned_g) in per_gene.items():
        assert n_returned_g == sum(1 for p in res["peaks"] if p["gene"] == gene)
        assert n_returned_g <= n_matched_g


@requires_real_data
@pytest.mark.parametrize("limit", [None, 25, 5])
def test_real_data_every_matched_gene_is_in_peaks_or_named(limit):
    """The gate. No cap setting may delete a query gene silently.

    Mutation guard: this test must pass for ``limit=None`` too. If it only
    fails when a cap exists, it is testing the cap's existence rather than the
    gene loss, and it is the wrong test.
    """
    res = _l3_call(limit=limit)

    per_gene = res["per_gene_counts"]
    assert set(per_gene) >= set(ARM_A_L3_GENES)
    assert res["n_matched"] == L3_N_MATCHED
    assert {g for g, (m, _r) in per_gene.items() if m > 0} == L3_MATCHED_GENES
    for gene in L3_ZERO_MATCH_GENES:
        assert per_gene[gene][0] == 0

    _assert_gene_accounting(res)

    if limit is None:
        assert res["n_trimmed_by_limit"] == 0
    if limit == 25:
        # 14 matched genes and 25 slots: coverage-first ordering fits all of
        # them, so the four genes a flat top-25 deleted are back in `peaks`.
        assert L3_GENES_LOST_TO_A_FLAT_TOP_25 <= {p["gene"] for p in res["peaks"]}
        assert res["genes_trimmed_out"] == []
    if limit == 5:
        # Fewer slots than genes: the cap must NAME the genes it dropped.
        assert res["n_returned"] == 5
        assert len(res["genes_trimmed_out"]) == 9
        for gene in res["genes_trimmed_out"]:
            assert gene in res["notes"]


@requires_real_data
def test_real_data_gene_accounting_holds_when_default_limit_is_disabled(monkeypatch):
    """Same invariant with the module default itself set to None."""
    monkeypatch.setattr(ppl, "_DEFAULT_LIMIT", None)
    res = _l3_call()
    assert res["limit"] is None
    assert res["n_trimmed_by_limit"] == 0
    _assert_gene_accounting(res)
    assert {g for g, (m, _r) in res["per_gene_counts"].items() if m > 0} == L3_MATCHED_GENES
    assert res["genes_trimmed_out"] == []


@requires_real_data
def test_real_data_offset_pages_through_matched_rows_without_repeats():
    page0 = _l3_call(limit=10, offset=0)
    page1 = _l3_call(limit=10, offset=10)
    ids0 = [p["peak_id"] for p in page0["peaks"]]
    ids1 = [p["peak_id"] for p in page1["peaks"]]
    assert len(ids0) == 10 and len(ids1) == 10
    assert set(ids0).isdisjoint(ids1)
    assert page0["offset"] == 0 and page1["offset"] == 10
    _assert_gene_accounting(page0)
    _assert_gene_accounting(page1)


@requires_real_data
def test_real_data_in_vocabulary_target_without_top1_hit():
    """``hemangioblasts`` IS one of the 31 labels. Say that, offer no substitute."""
    res = ppl.peaks_from_de_genes(
        genes=["pax2a"],
        target_celltype="hemangioblasts",
        min_z=2.0,
        side="both",
        cache_path=REAL_CACHE,
        gtf_path=REAL_GTF,
    )
    observed = {p["top1_celltype"] for p in res["peaks"]}
    assert res["n_returned"] > 0
    assert "hemangioblasts" not in observed  # premise of this test

    assert res["target_celltype_status"] == "in_vocabulary_no_top1_hit"
    assert res["target_celltype_in_vocabulary"] is True
    notes = res["notes"]
    # No substitute-label sentence, and no substitute labels anywhere in it.
    assert "Nearest labels" not in notes
    for label in observed:
        assert label not in notes, f"handed the agent a substitute label: {label}"


@requires_real_data
def test_real_data_out_of_vocabulary_target_names_real_labels():
    """``paraxial mesoderm`` is NOT one of the 31 labels; name the real ones."""
    res = ppl.peaks_from_de_genes(
        genes=["pax2a"],
        target_celltype=ARM_A_L3_TARGET,
        min_z=2.0,
        side="both",
        cache_path=REAL_CACHE,
        gtf_path=REAL_GTF,
    )
    assert res["target_celltype_status"] == "not_in_vocabulary"
    assert res["target_celltype_in_vocabulary"] is False
    assert res["celltype_vocabulary_size"] == 31
    notes = res["notes"]
    for real_label in ("PSM", "somites", "NMPs"):
        assert real_label in notes, f"did not name the real label {real_label!r}"
    # The two states must not share one message.
    assert "in_vocabulary_no_top1_hit" != res["target_celltype_status"]


@requires_real_data
def test_real_data_end_to_end_narrow_default_fits_and_resolves_strand():
    res = _l3_call()
    assert res["n_returned"] > 0
    assert res["strand_resolved"] is True
    assert all(p["side"] == "upstream" for p in res["peaks"])
    assert len(json.dumps(res, default=str)) < MCP_REJECT_FLOOR_BYTES
    _assert_gene_accounting(res)


@requires_real_data
def test_real_data_end_to_end_wide_both_fires_the_byte_trim_loop():
    """side="both" + return_wide=True measures 201,274 bytes uncapped.

    25 wide rows measure 44,087 bytes against a 40,000-byte row budget, so the
    byte-trim loop does fire here. It is not dead code.
    """
    res = _l3_call(side="both", return_wide=True)
    assert res["n_returned"] > 0
    assert res["n_trimmed_by_bytes"] > 0, "the byte-trim loop did not fire"
    assert len(json.dumps(res, default=str)) < MCP_REJECT_FLOOR_BYTES
    _assert_gene_accounting(res)
