"""Paging and per-gene coverage for ``peaks_from_de_genes``.

The return was unbounded in rows and reported nothing per gene, so a cap --
whether a row cap or the MCP result-size cap -- deleted whole query genes with
nothing in the payload saying so. Measured on one earlier 16-gene call: 69 rows
pass every filter and cover 14 of the 16 query genes, while a flat top-25 covers
10. aldh1a2, cdx1a, cdx4 and tcf15 contributed matched rows and zero returned
rows, and the agent read their absence as "this gene has no qualifying peak".

Three mechanisms are pinned here.

* Paging runs in a COVERAGE-FIRST order, so a cap drops a gene's second peak
  before it drops a gene.
* ``per_gene_counts`` and ``genes_trimmed_out`` make the cut auditable, and
  ``genes_with_no_qualifying_peak`` states the other case directly, so the two
  are never confused.
* ``strand_resolved`` says whether any TSS resolved at all. The notes used to
  claim "side computed strand-aware" unconditionally, including when every row
  carried ``side="unknown"``.

The guard is asserted to fire and to not fire: ``genes_trimmed_out`` must name
genes at a small limit and must be empty at ``limit=None`` on the same data.
"""

from __future__ import annotations

import pandas as pd
import pytest

from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


@pytest.fixture(autouse=True)
def local_reference_files(monkeypatch, tmp_path):
    """Pin both reference paths to this file, never to the host config."""
    cache = tmp_path / "fixture.parquet"
    cache.touch()
    monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", str(cache))
    gtf = tmp_path / "fixture.gtf"
    gtf.touch()
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_GTF", str(gtf))


# Four genes with a deliberately lopsided peak count, and max_z chosen so a
# flat rank order puts every one of gene "a"'s peaks ahead of the single peaks
# belonging to "c" and "d". That is the shape of that earlier call in miniature: a flat
# top-N keeps one gene's tail and drops two genes entirely.
_GENE_PEAKS = {
    "a": [9.0, 8.5, 8.0, 7.5, 7.0],
    "b": [6.5, 6.0],
    "c": [5.5],
    "d": [5.0],
}


def _make_df():
    rows = []
    position = 10_000
    for gene, zs in _GENE_PEAKS.items():
        for z in zs:
            position += 1_000
            rows.append(
                {
                    "peak_id": f"1-{position}-{position + 400}",
                    "chrom": "1",
                    "start": position,
                    "end": position + 400,
                    "length": 400,
                    "peak_type": "intergenic",
                    "distance_to_tss": 3_000,
                    "linked_gene": gene,
                    "nearest_gene": gene,
                    "query_gene": gene,
                    "via_linked": True,
                    "via_nearest": False,
                    "top1_celltype": "midbrain_hindbrain_boundary",
                    "top1_z": z,
                    "top2_celltype": "hindbrain",
                    "top2_z": z - 1.0,
                    "top3_celltype": "optic_cup",
                    "top3_z": z - 2.0,
                    "max_z": z,
                    "tau": 0.7,
                    "gini": 0.6,
                    "max_accessibility": 10.0,
                }
            )
    return pd.DataFrame(rows)


def _patch_utility(monkeypatch, df):
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: df)


def _patch_tss(monkeypatch, tss):
    """Stub the GTF scan at ``_lookup_gene_loci``, the one function that reads it."""

    def fake_loci(genes, gtf_path=None):
        if tss is None:
            return {gene: [] for gene in genes}
        chrom, position, strand = tss
        return {
            gene: [
                {
                    "gene_id": f"ENS-{gene}",
                    "chrom": chrom,
                    "start": position,
                    "end": position,
                    "strand": strand,
                    "tss_position": position,
                }
            ]
            for gene in genes
        }

    monkeypatch.setattr(ppl, "_lookup_gene_loci", fake_loci)


def _call(monkeypatch, **kwargs):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, ("1", 5_000, "+"))
    params = dict(
        genes=list(_GENE_PEAKS),
        side="both",
        min_z=0.0,
        max_distance_bp=1_000_000,
    )
    params.update(kwargs)
    return ppl.peaks_from_de_genes(**params)


_N_PEAKS = sum(len(v) for v in _GENE_PEAKS.values())


def test_the_fixture_is_lopsided_enough_to_measure_the_defect(monkeypatch):
    """The precondition, asserted rather than assumed.

    A flat rank cut at 5 rows must lose at least one gene, or this file
    measures nothing. Gene "a" holds the top 5 max_z values by construction.
    """
    res = _call(monkeypatch, limit=None)
    ranked = [p["gene"] for p in res["peaks"]]
    assert len(ranked) == _N_PEAKS
    assert set(ranked[:5]) == {"a"}, ranked[:5]


class TestPagingDoesNotSilentlyDeleteGenes:
    def test_limit_pages_and_n_matched_counts_the_whole_result(self, monkeypatch):
        res = _call(monkeypatch, limit=4)
        assert res["n_matched"] == _N_PEAKS
        assert res["n_returned"] == 4
        assert res["n_trimmed_by_limit"] == _N_PEAKS - 4
        assert res["limit"] == 4
        assert res["offset"] == 0

    def test_coverage_first_keeps_every_gene_that_fits(self, monkeypatch):
        """At limit=4 a flat rank order returns gene "a" four times.

        Coverage-first must return each of the four genes once instead, so no
        gene disappears while another gene's fourth-best peak survives.
        """
        res = _call(monkeypatch, limit=4)
        assert sorted({p["gene"] for p in res["peaks"]}) == ["a", "b", "c", "d"]
        assert res["genes_trimmed_out"] == []

    def test_rows_come_back_in_rank_order_not_paging_order(self, monkeypatch):
        res = _call(monkeypatch, limit=4)
        zs = [p["max_z"] for p in res["peaks"]]
        assert zs == sorted(zs, reverse=True), zs

    def test_offset_reaches_the_rows_the_page_does_not_carry(self, monkeypatch):
        first = _call(monkeypatch, limit=4, offset=0)
        second = _call(monkeypatch, limit=4, offset=4)
        assert second["n_skipped_by_offset"] == 4
        ids = {p["peak_id"] for p in first["peaks"]}
        assert ids.isdisjoint({p["peak_id"] for p in second["peaks"]})

    def test_paging_the_whole_way_returns_every_matched_row_once(self, monkeypatch):
        seen = []
        for offset in range(0, _N_PEAKS, 3):
            seen += [p["peak_id"] for p in _call(monkeypatch, limit=3, offset=offset)["peaks"]]
        assert len(seen) == _N_PEAKS
        assert len(set(seen)) == _N_PEAKS

    def test_limit_none_is_unbounded(self, monkeypatch):
        res = _call(monkeypatch, limit=None)
        assert res["n_returned"] == _N_PEAKS
        assert res["n_trimmed_by_limit"] == 0
        assert res["limit"] is None

    def test_an_offset_past_the_end_still_carries_a_zero_reason(self, monkeypatch):
        """The zero-result contract: an empty `peaks` always says why.

        Nothing failed here, so `error` stays None and `reference_ok` stays
        True; the rows are simply not on this page.
        """
        res = _call(monkeypatch, limit=5, offset=_N_PEAKS + 10)
        assert res["peaks"] == []
        assert res["status"] == "empty"
        assert res["zero_reason"] == "trimmed_off_this_page"
        assert res["error"] is None
        assert res["reference_ok"] is True
        assert res["n_matched"] == _N_PEAKS


class TestPerGeneCountsSeparateTrimmingFromAbsence:
    def test_every_gene_with_a_matched_row_is_in_peaks_or_trimmed_out(self, monkeypatch):
        res = _call(monkeypatch, limit=2)
        returned = {p["gene"] for p in res["peaks"]}
        for gene, (matched, _returned) in res["per_gene_counts"].items():
            if matched:
                assert gene in returned or gene in res["genes_trimmed_out"], (
                    f"{gene!r} has {matched} matched peak(s) and is in neither "
                    "`peaks` nor `genes_trimmed_out`, so its absence reads as "
                    "'no qualifying peak'"
                )

    def test_a_gene_with_no_matched_row_is_never_trimmed_out(self, monkeypatch):
        res = _call(monkeypatch, genes=list(_GENE_PEAKS) + ["absent"], limit=2)
        assert res["per_gene_counts"]["absent"] == [0, 0]
        assert "absent" not in res["genes_trimmed_out"]
        assert "absent" in res["genes_with_no_qualifying_peak"]

    def test_counts_add_up_to_the_page_and_to_the_match(self, monkeypatch):
        res = _call(monkeypatch, limit=3)
        assert sum(m for m, _ in res["per_gene_counts"].values()) == res["n_matched"]
        assert sum(r for _, r in res["per_gene_counts"].values()) == res["n_returned"]

    def test_the_trim_guard_fires_and_does_not_fire_on_the_same_data(self, monkeypatch):
        """A list that is always empty, or always full, guards nothing."""
        tight = _call(monkeypatch, limit=1)
        assert tight["genes_trimmed_out"], (
            "limit=1 returns one gene's peak and must name the other three as "
            "trimmed; an always-empty list cannot report a loss"
        )
        assert "d" in tight["genes_trimmed_out"]

        loose = _call(monkeypatch, limit=None)
        assert loose["genes_trimmed_out"] == [], (
            "nothing was trimmed, so the list must be empty; an always-full "
            "list cannot distinguish a loss from a complete answer"
        )

    def test_the_notes_say_the_rows_are_paged_not_filtered(self, monkeypatch):
        res = _call(monkeypatch, limit=1)
        assert "trimmed by limit=1" in res["notes"]
        assert "paging artefact" in res["notes"]


class TestStrandResolvedIsReported:
    def test_true_when_a_tss_resolves(self, monkeypatch):
        res = _call(monkeypatch, limit=None)
        assert res["strand_resolved"] is True
        assert "side computed strand-aware" in res["notes"]

    def test_false_when_no_tss_resolves(self, monkeypatch):
        _patch_utility(monkeypatch, _make_df())
        _patch_tss(monkeypatch, None)
        res = ppl.peaks_from_de_genes(
            genes=list(_GENE_PEAKS),
            side="both",
            min_z=0.0,
            max_distance_bp=1_000_000,
            limit=None,
        )
        assert res["strand_resolved"] is False
        assert {p["side"] for p in res["peaks"]} == {"unknown"}
        assert "side could NOT be computed" in res["notes"]
        assert "side computed strand-aware" not in res["notes"]


class TestEveryReturnCarriesTheSameKeys:
    """An early exit that omits a key makes the caller branch on the path."""

    _PAGING_KEYS = (
        "strand_resolved",
        "n_matched",
        "n_trimmed_by_limit",
        "n_trimmed_by_bytes",
        "n_skipped_by_offset",
        "limit",
        "offset",
        "per_gene_counts",
        "genes_trimmed_out",
        "genes_with_no_qualifying_peak",
    )

    def test_full_path(self, monkeypatch):
        res = _call(monkeypatch, limit=2)
        for key in self._PAGING_KEYS:
            assert key in res, key

    def test_no_rows_for_genes_path(self, monkeypatch):
        _patch_utility(monkeypatch, _make_df().iloc[0:0])
        _patch_tss(monkeypatch, ("1", 5_000, "+"))
        res = ppl.peaks_from_de_genes(genes=["a", "b"])
        assert res["zero_reason"] == "no_rows_for_genes"
        for key in self._PAGING_KEYS:
            assert key in res, key
        assert res["per_gene_counts"] == {"a": [0, 0], "b": [0, 0]}
        assert res["genes_with_no_qualifying_peak"] == ["a", "b"]

    def test_cache_not_found_path(self, monkeypatch, tmp_path):
        monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", str(tmp_path / "absent.parquet"))
        res = ppl.peaks_from_de_genes(genes=["a"], cache_path=str(tmp_path / "absent.parquet"))
        assert res["error"] == "cache_not_found"
        for key in self._PAGING_KEYS:
            assert key in res, key


class TestTheSchemaDisclosesTheCap:
    """A cap the agent cannot see is a silent truncation.

    `limit` defaults to 25 where the return used to be unbounded, and 5 of the
    23 accepted calls of an earlier benchmark returned more than 25 rows. An agent reads the tool
    schema before it reads a payload field it has never seen, so the schema has
    to say that the list is a page and how to ask for the whole thing. The
    payload fields `n_matched`, `per_gene_counts` and `genes_trimmed_out` only
    work as mitigations if the agent knows to look at them.
    """

    @staticmethod
    def _schema_and_description():
        from agenticcre.mcp import discovery_server as ds

        tool = ds.peaks_from_de_genes_mcp
        for attr in ("input_schema", "inputSchema", "schema"):
            schema = getattr(tool, attr, None)
            if isinstance(schema, dict) and "properties" in schema:
                break
        else:  # pragma: no cover - the decorator shape changed
            raise AssertionError(
                f"no input schema on peaks_from_de_genes_mcp; attrs: {dir(tool)}"
            )
        description = ""
        for attr in ("description", "__doc__"):
            value = getattr(tool, attr, None)
            if isinstance(value, str) and value:
                description = value
                break
        return schema, description

    def test_limit_is_published_with_its_default(self):
        schema, _ = self._schema_and_description()
        assert "limit" in schema["properties"], sorted(schema["properties"])
        assert schema["properties"]["limit"]["default"] == 25

    def test_the_declared_type_can_express_the_escape_hatch(self):
        """`"type": "integer"` alone cannot carry null, so limit=None is unaskable."""
        schema, _ = self._schema_and_description()
        declared = schema["properties"]["limit"]["type"]
        types = [declared] if isinstance(declared, str) else list(declared)
        assert "null" in types, (
            f"limit declares type {declared!r}; the documented way to remove the "
            "cap is limit=None, and this schema cannot express it"
        )

    def test_the_text_says_the_list_is_a_page_and_how_to_widen_it(self):
        schema, description = self._schema_and_description()
        text = (description + " " + schema["properties"]["limit"]["description"]).lower()
        assert "25" in text, text
        assert "null" in text, "the schema never tells the agent how to lift the cap"
        assert "per_gene_counts" in text
        assert "genes_trimmed_out" in text

    def test_offset_is_published(self):
        schema, _ = self._schema_and_description()
        assert "offset" in schema["properties"]
        assert schema["properties"]["offset"]["default"] == 0


class TestTheEscapeHatchActuallyWorks:
    """The schema's promise has to hold through the MCP call path.

    A JSON `null` arrives as Python `None`, which must mean "no row cap" and
    not "use the default" -- the two are distinguished by a sentinel in the
    signature, so this is worth pinning rather than assuming.
    """

    def test_limit_null_through_the_mcp_wrapper_returns_every_row(self, monkeypatch):
        import asyncio
        import json as _json

        from agenticcre.mcp import discovery_server as ds

        _patch_utility(monkeypatch, _make_df())
        _patch_tss(monkeypatch, ("1", 5_000, "+"))
        monkeypatch.setattr(ds, "_get_peaks_parts_list", lambda: ppl)

        out = asyncio.run(
            ds.peaks_from_de_genes_mcp.handler(
                {
                    "genes": list(_GENE_PEAKS),
                    "side": "both",
                    "min_z": 0.0,
                    "max_distance_bp": 1_000_000,
                    "limit": None,
                }
            )
        )
        payload = _json.loads(out["content"][0]["text"])
        assert payload["limit"] is None
        assert payload["n_returned"] == _N_PEAKS
        assert payload["n_trimmed_by_limit"] == 0

    def test_omitting_limit_through_the_wrapper_applies_the_default(self, monkeypatch):
        import asyncio
        import json as _json

        from agenticcre.mcp import discovery_server as ds

        _patch_utility(monkeypatch, _make_df())
        _patch_tss(monkeypatch, ("1", 5_000, "+"))
        monkeypatch.setattr(ds, "_get_peaks_parts_list", lambda: ppl)

        out = asyncio.run(
            ds.peaks_from_de_genes_mcp.handler(
                {
                    "genes": list(_GENE_PEAKS),
                    "side": "both",
                    "min_z": 0.0,
                    "max_distance_bp": 1_000_000,
                }
            )
        )
        payload = _json.loads(out["content"][0]["text"])
        assert payload["limit"] == ppl._DEFAULT_LIMIT == 25
