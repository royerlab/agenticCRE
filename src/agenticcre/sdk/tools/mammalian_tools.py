"""Mammalian design tool wrappers.

Thin SDK-facing dispatch layer for human/mouse CRE design. The implementation is
intentionally isolated from the zebrafish agent orchestration hotspots and
reuses already-merged gReLU, Census, construct-registry, annotation, and Decima
oracle adapters.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Union

import random

import pandas as pd

from agenticcre.annotations import PARTIAL_COVERAGE_PREFIX, fetch_known_cres
from agenticcre.data.mammalian_atlases import (
    normalise_mammalian_organism,
    tissue_to_celltypes,
    to_grelu_organism,
)
from agenticcre.oracles import MammalianDecimaLoader
from agenticcre.sdk.tools.census_tools import census_browse
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations
from agenticcre.sdk.tools.grelu_tools import (
    grelu_list_celltypes,
    grelu_optimize,
    grelu_predict,
)

MAMMALIAN_MODELS = frozenset({"borzoi", "catlas", "mpra-gosai", "decima"})
GRELU_MODELS = frozenset({"borzoi", "catlas", "mpra-gosai"})
CENSUS_LIST_MODELS = frozenset({"census", "cellxgene", "cellxgene-census", "atlas"})

_MODEL_ALIASES = {
    "grelu-borzoi": "borzoi",
    "borzoi": "borzoi",
    "grelu-catlas": "catlas",
    "catlas": "catlas",
    "atac-catlas": "catlas",
    "grelu-mpra-gosai": "mpra-gosai",
    "mpra-gosai": "mpra-gosai",
    "mpra_gosai": "mpra-gosai",
    "gosai": "mpra-gosai",
    "decima": "decima",
    "human-decima": "decima",
    "mammalian-decima": "decima",
    "census": "census",
    "cellxgene": "cellxgene",
    "cellxgene-census": "cellxgene-census",
    "atlas": "atlas",
}

# Mouse defaults to the mm10 Rosa26 coordinate, for two independent reasons:
#   1. Borzoi's mouse head was trained on mm10, and Borzoi is the only mouse
#      oracle. Feeding GRCm39 flanks put the input off the training build.
#   2. Rosa26_mouse carries the canonical published coordinate (Zambrowicz et al.
#      1997 PNAS), whereas Rosa26_mouse_GRCm39 is self-declared in
#      configs/constructs.yaml as a GTF-derived "TSS proxy; verify canonical
#      cut-site before production".
# The mm10 genome is staged via `agenticcre fetch-data --artifact mouse_mm10_fasta`.
# Pass insertion_site="Rosa26_mouse_GRCm39" explicitly for a GRCm39-only host --
# resolution is assembly-keyed, so the flanks follow the site automatically.
_DEFAULT_INSERTION_SITE = {"human": "AAVS1_human", "mouse": "Rosa26_mouse"}


def _normalise_model(model: str) -> str:
    key = model.strip().lower().replace("_", "-")
    normalised = _MODEL_ALIASES.get(key, key)
    if normalised not in MAMMALIAN_MODELS and normalised not in CENSUS_LIST_MODELS:
        raise ValueError(
            f"Unsupported mammalian model {model!r}. Supported: "
            f"{sorted(MAMMALIAN_MODELS | CENSUS_LIST_MODELS)}"
        )
    return normalised


def _validate_model_organism(model: str, organism: str) -> None:
    if model in {"catlas", "mpra-gosai", "decima"} and organism != "human":
        raise ValueError(
            f"model={model!r} currently supports only organism='human'; "
            f"got organism={organism!r}. Use model='borzoi' for mouse."
        )


def _as_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    safe = frame.where(pd.notnull(frame), None)
    return safe.to_dict(orient="records")


def _json_safe(value: Any) -> Any:
    """Best-effort conversion of model-native outputs into JSON-ish objects."""
    if isinstance(value, pd.DataFrame):
        return _as_records(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return value


def _resolve_borzoi_construct_metadata(
    organism: str,
    insertion_site: Optional[str] = None,
    fp_name: Optional[str] = None,
    include_utr: bool = False,
) -> dict[str, Any]:
    """Resolve construct-registry metadata for Borzoi safe-harbor context.

    gReLU's Borzoi wrapper still expects a pre-built 524kb sequence. This helper
    validates/reports the intended safe-harbor site but deliberately does not
    synthesize genomic flanks in Phase 4.
    """
    from agenticcre.construct import build_construct

    site_name = insertion_site or _DEFAULT_INSERTION_SITE[organism]
    construct = build_construct(
        fp_name=fp_name,
        insertion_site=site_name,
        include_utr=include_utr,
    )
    site = construct.insertion_site
    if site.species != organism:
        raise ValueError(
            f"Insertion site {site.name!r} is species={site.species!r}, "
            f"but organism={organism!r}."
        )
    return {
        "insertion_site": site.name,
        "insertion_site_species": site.species,
        "assembly": site.assembly,
        "chromosome": site.chromosome,
        "position": site.position,
        "fp_name": construct.fp.name,
        "cargo_length": len(construct.cargo_sequence),
        "borzoi_context_note": (
            "Borzoi requires a 524kb sequence. The mammalian wrapper will "
            "materialize safe-harbor flanks automatically when only a 200bp "
            "element (or no start sequence) is supplied, provided the matching "
            "FASTA is available."
        ),
    }


def _random_dna(length: int, seed: Optional[int] = None) -> str:
    rng = random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(int(length)))


def _prepare_borzoi_context_kwargs(
    organism: str,
    *,
    start_sequence: Optional[str] = None,
    element_length: int = 200,
    element_window: Optional[List[int]] = None,
    insertion_site: Optional[str] = None,
    seed: Optional[int] = None,
    fp_name: Optional[str] = None,
    include_utr: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return gReLU kwargs + metadata for a Borzoi full-context call.

    If ``start_sequence`` is already 524,288 bp, it is treated as a fully
    materialized context.  If it is shorter, it is treated as the mutable
    element and spliced into AAVS1/Rosa26 flanks.  If omitted, a random element
    of ``element_length`` is generated and then flanked.
    """
    from agenticcre.construct import BORZOI_CONTEXT_LENGTH, build_borzoi_context

    metadata = _resolve_borzoi_construct_metadata(
        organism,
        insertion_site=insertion_site,
        fp_name=fp_name,
        include_utr=include_utr,
    )
    context_kwargs: dict[str, Any] = {}

    if start_sequence is not None and len(start_sequence) == BORZOI_CONTEXT_LENGTH:
        context_kwargs["start_sequence"] = start_sequence
        if element_window is not None:
            context_kwargs["element_window"] = element_window
        else:
            center = BORZOI_CONTEXT_LENGTH // 2
            half = int(element_length) // 2
            context_kwargs["element_window"] = [center - half, center - half + int(element_length)]
        metadata.update({
            "borzoi_context_length": BORZOI_CONTEXT_LENGTH,
            "element_window": context_kwargs["element_window"],
            "element_length": context_kwargs["element_window"][1] - context_kwargs["element_window"][0],
            "context_note": "Caller supplied a full 524,288 bp Borzoi context.",
        })
        return context_kwargs, metadata

    element_sequence = start_sequence or _random_dna(int(element_length), seed=seed)
    context = build_borzoi_context(
        element_sequence=element_sequence,
        insertion_site=metadata["insertion_site"],
        organism=organism,
    )
    context_kwargs["start_sequence"] = context.sequence
    context_kwargs["element_window"] = list(context.element_window)
    metadata.update(context.to_metadata())
    metadata["input_element_length"] = len(element_sequence)
    metadata["auto_borzoi_context"] = True
    return context_kwargs, metadata


def mammalian_predict(
    sequence: str,
    organism: str = "human",
    model: str = "mpra-gosai",
    celltypes: Optional[List[Union[str, int]]] = None,
    aggregate_length: str = "sum",
    checkpoint: str = "Genentech/decima-model",
    insertion_site: Optional[str] = None,
    anchor_gene: Optional[str] = None,
    insert_offset_bp: int = -10_000,
    device: Optional[Union[str, int]] = None,
    checkpoint_filename: Optional[str] = None,
    include_reference_delta: bool = False,
) -> Dict[str, Any]:
    """Predict mammalian regulatory activity with gReLU or human Decima.

    ``model='decima'`` runs the human Decima oracle. Decima is **gene-anchored**:
    it consumes a 524,288 bp, 5-channel (4 one-hot + gene mask) window centred on
    a named gene and predicts *that gene's* pseudobulk expression across 8,856
    cell-type tracks. A bare ~200 bp enhancer is therefore not a valid input --
    ``sequence`` is spliced into ``anchor_gene``'s locus at ``insert_offset_bp``
    from the TSS (negative = upstream), mirroring the zebrafish reporter
    semantics. ``anchor_gene`` is required for ``model='decima'``.

    The forward pass runs in the isolated ``gReLu-decima-hf`` env via a
    subprocess bridge, so this works from the default ``gReLu`` env.
    """
    org = normalise_mammalian_organism(organism)
    mdl = _normalise_model(model)
    if mdl in CENSUS_LIST_MODELS:
        raise ValueError("mammalian_predict requires a sequence model, not Census/atlas.")
    _validate_model_organism(mdl, org)

    if mdl == "decima":
        device = "cpu" if device is None else device
        if not anchor_gene:
            raise ValueError(
                "mammalian_predict(model='decima') requires anchor_gene=. Decima "
                "predicts the pseudobulk expression of a named gene from its "
                "524,288 bp genomic window, so a candidate element must be "
                "spliced into a chosen locus (e.g. anchor_gene='ALB', "
                "insert_offset_bp=-10000). Use mammalian_list_celltypes to see "
                "Decima's own cell-type vocabulary, which is NOT the Census CL "
                "vocabulary."
            )
        loader = MammalianDecimaLoader(
            organism=org,
            checkpoint=checkpoint,
            filename=checkpoint_filename,
            device=device,
        )
        predictions = loader.predict(
            sequence,
            celltypes=celltypes,
            anchor_gene=anchor_gene,
            insert_offset_bp=insert_offset_bp,
            include_reference_delta=include_reference_delta,
        )
        return {
            "model": "decima",
            "organism": org,
            "checkpoint": checkpoint,
            "checkpoint_filename": loader.checkpoint_filename,
            "anchor_gene": anchor_gene,
            "insert_offset_bp": insert_offset_bp,
            "device": device,
            "celltypes": list(celltypes or []),
            "predictions": _json_safe(predictions),
        }

    metadata: dict[str, Any] = {}
    if mdl == "borzoi" and len(sequence) != 524_288:
        context_kwargs, metadata = _prepare_borzoi_context_kwargs(
            org,
            start_sequence=sequence,
            insertion_site=insertion_site,
            element_length=len(sequence),
        )
        sequence = context_kwargs["start_sequence"]

    result = grelu_predict(
        sequence=sequence,
        organism=to_grelu_organism(org),
        model=mdl,
        celltypes=celltypes,
        aggregate_length=aggregate_length,
        device=device,
    )
    if metadata:
        result = dict(result)
        result["construct"] = metadata
    return result


def mammalian_optimize(
    target_celltype: Union[str, int, List[Union[str, int]]],
    organism: str = "human",
    model: str = "mpra-gosai",
    off_target_celltypes: Optional[List[Union[str, int]]] = None,
    start_sequence: Optional[str] = None,
    element_length: int = 200,
    element_window: Optional[List[int]] = None,
    max_iterations: int = 100,
    objective: str = "difference",
    seed: Optional[int] = None,
    output_csv: Optional[str] = None,
    batch_size: int = 64,
    num_workers: int = 2,
    verbose: bool = True,
    insertion_site: Optional[str] = None,
    fp_name: Optional[str] = None,
    include_utr: bool = False,
    device: Optional[Union[str, int]] = None,
) -> Dict[str, Any]:
    """Optimize a mammalian CRE with gReLU ISM.

    Human Decima optimization is out of scope for Phase 4; use Decima as a
    prediction oracle only once the HF env is available.
    """
    max_iterations = clamp_opt_iterations(max_iterations)
    org = normalise_mammalian_organism(organism)
    mdl = _normalise_model(model)
    if mdl in CENSUS_LIST_MODELS:
        raise ValueError("mammalian_optimize requires a sequence model, not Census/atlas.")
    _validate_model_organism(mdl, org)

    if mdl == "decima":
        raise NotImplementedError(
            "Human Decima optimization is not implemented in mammalian v1. "
            "Use model='borzoi', 'catlas', or 'mpra-gosai' for optimization, "
            "or model='decima' only for prediction in the gReLu-decima-hf env."
        )

    metadata: dict[str, Any] = {}
    if mdl == "borzoi":
        context_kwargs, metadata = _prepare_borzoi_context_kwargs(
            org,
            start_sequence=start_sequence,
            element_length=element_length,
            element_window=element_window,
            insertion_site=insertion_site,
            seed=seed,
            fp_name=fp_name,
            include_utr=include_utr,
        )
        start_sequence = context_kwargs["start_sequence"]
        element_window = context_kwargs["element_window"]

    result = grelu_optimize(
        target_celltype=target_celltype,
        organism=to_grelu_organism(org),
        model=mdl,
        off_target_celltypes=off_target_celltypes,
        start_sequence=start_sequence,
        element_length=element_length,
        element_window=element_window,
        max_iterations=max_iterations,
        objective=objective,
        seed=seed,
        output_csv=output_csv,
        batch_size=batch_size,
        num_workers=num_workers,
        verbose=verbose,
        device=device,
    )
    if metadata:
        result = dict(result)
        result["construct"] = metadata
    return result


def mammalian_known_cres(
    gene_symbol: str,
    species: str = "human",
    sources: Optional[Sequence[str]] = None,
    window_kb: int = 100,
) -> Dict[str, Any]:
    """Return known CRE annotations near a mammalian gene, with 1-based inclusive intervals."""
    org = normalise_mammalian_organism(species)
    df = fetch_known_cres(
        gene_symbol=gene_symbol,
        species=org,
        sources=sources,
        window_kb=window_kb,
    )
    from agenticcre.annotations.gene_coords import ASSEMBLY_BY_SPECIES

    # The builds actually present, read off the rows. Mouse returns two: ENCODE
    # SCREEN serves mm10 only, RefSeq Functional Elements only GRCm39. Stamping
    # ASSEMBLY_BY_SPECIES on the payload labelled every SCREEN row GRCm39 and
    # told the caller to pull its sequence from the GRCm39 FASTA, ~72 kb off.
    #
    # A row that does not name its build is its OWN build, not the named one
    # beside it. Reading the named strings alone let an mm10 row and a
    # null-assembly row report assembly="mm10", which covers the unlabelled row
    # with a build nothing measured.
    #
    # Builds are matched case-insensitively, so "mm10" and "MM10" are one build
    # rather than two; the spelling the rows carry is what gets reported.
    row_builds = df["assembly"].tolist() if "assembly" in df.columns else [None] * len(df)
    named: Dict[str, str] = {}
    unstated_build = False
    for value in row_builds:
        if isinstance(value, str) and value.strip():
            named.setdefault(value.strip().lower(), value.strip())
        else:
            unstated_build = True
    assemblies: List[Optional[str]] = [named[key] for key in sorted(named)]
    if unstated_build:
        # The same null the row carries, so this list and the records agree on
        # which build is unknown.
        assemblies.append(None)
    if not assemblies:
        # No rows at all. Name the build the lookups default to rather than
        # invent one; there is no row here for it to mislabel.
        assemblies = [ASSEMBLY_BY_SPECIES.get(org, "unknown")]
    # None, not a build name, unless ONE named build covers every row: this
    # string is what a caller passes to extract_genomic_sequences, and with a
    # second build or an unlabelled row there is no right answer.
    assembly = assemblies[0] if len(assemblies) == 1 and assemblies[0] is not None else None

    named_builds = [value for value in assemblies if value is not None]
    if assembly is None and not named_builds:
        assembly_note = (
            "No record states its build, so `assembly` is null and there is "
            "nothing to pass to extract_genomic_sequences. Establish the build "
            "at the source of these coordinates before reading sequence: the "
            "same interval on two builds is real DNA either way, so the wrong "
            "one returns a wrong-locus sequence rather than an error."
        )
    elif assembly is None:
        assembly_note = (
            "Coordinates span MORE THAN ONE build: "
            + ", ".join(named_builds)
            + (
                ", plus at least one record that does not state its build"
                if unstated_build
                else ""
            )
            + ". There is no single build for this result, so `assembly` is "
            "null. Read `assembly` on EACH record and pass that record's own "
            "build to extract_genomic_sequences; a record whose `assembly` is "
            "null has an unknown build and must not borrow its neighbour's. "
            "ENCODE SCREEN serves mouse on "
            "mm10 only; NCBI RefSeq Functional Elements exist only on GRCm39. "
            "The two builds place the Tnnt2 TSS 72,382 bp apart, so one build "
            "for the whole set returns real DNA from the wrong locus rather "
            "than an error. distance_to_tss and side are each measured on that "
            "record's own build."
        )
    elif org == "mouse" and assembly.strip().lower() != "mm10":
        # Mouse design space is mm10 (Borzoi's training build, the Rosa26 site,
        # Borzoi's own track annotations). These intervals are NOT on it, so the
        # assembly argument is mandatory here -- with two builds staged,
        # extract_genomic_sequences refuses to guess.
        assembly_note = (
            f"Coordinates are {assembly} (NCBI). Mouse design space is mm10, "
            f"but these NCBI intervals are {assembly}. You MUST pass "
            f"assembly='{assembly}' to extract_genomic_sequences -- it selects "
            "the matching FASTA. Omitting it raises (two mouse builds are "
            "staged); passing 'mm10' would silently return ~25%-identical DNA "
            "from the wrong build rather than an error."
        )
    elif org == "mouse":
        assembly_note = (
            f"Coordinates are {assembly}, which is the mouse design build. Pass "
            f"assembly='{assembly}' to extract_genomic_sequences anyway: two "
            "mouse builds are staged and it refuses to guess."
        )
    else:
        assembly_note = (
            f"Coordinates are {assembly} (NCBI). This matches the human design "
            "build (GRCh38/hg38)."
        )

    payload: Dict[str, Any] = {
        "gene_symbol": gene_symbol,
        "organism": org,
        "species": org,
        # The one build these coordinates are on, or null when the rows span
        # builds -- read `assembly` per record then. Human is GRCh38 throughout;
        # mouse mixes mm10 (ENCODE SCREEN) with GRCm39 (RefSeq), and GRCm39 also
        # differs from the mm10 build Borzoi's flanks use.
        #
        # It used to be omitted, and a live run inferred "mm10" from surrounding
        # context and fed GRCm39 intervals to an mm10 FASTA. The same
        # coordinates on the two builds are ~25% identical -- chance -- so the
        # model was scored on the wrong region with nothing flagging it. Never
        # make a caller deduce the build, and never name one build for rows that
        # are on two.
        "assembly": assembly,
        "coordinate_convention": "1-based inclusive",
        # Every build present, so a null `assembly` still says what to expect.
        # A null ENTRY in this list is a record that does not state its build:
        # unknown, not the build of the record beside it.
        "assemblies": assemblies,
        # Position relative to the TSS is COMPUTED, per element, strand-aware --
        # never left for the caller to infer. A live run described elements as
        # "proximal, overlapping the TSS region" when they were 84-96 kb upstream,
        # and called upstream elements downstream, because it had the intervals
        # but not the TSS and filled the gap with plausible prose.
        "tss_note": (
            "Each record carries distance_to_tss (SIGNED on the gene's own axis: "
            "negative = upstream, positive = downstream) and side "
            "(upstream / downstream / overlapping_tss). Quote these; do not infer "
            "position from the raw coordinates, and note that on a '-' strand gene "
            "upstream means a HIGHER coordinate. Distances are measured from "
            "NCBI's TSS (tss_source), which differs from the GENCODE TSS that "
            "get_tss_coordinates returns -- 13 kb apart for Tnnt2 on the same "
            "build. Do not mix the two in one calculation."
        ),
        "assembly_note": assembly_note,
        "sources": list(sources or ("encode_screen", "ncbi_rfe")),
        "window_kb": int(window_kb),
        "count": int(len(df)),
        "columns": list(df.columns),
        "records": _as_records(df),
    }
    # A source that failed while another answered must say so at the TOP LEVEL,
    # not only per row. `records` is empty whenever the frame is -- and a
    # surviving source legitimately returns an empty frame -- so a per-row note
    # disappears exactly when it is load-bearing, turning an infrastructure
    # failure into the scientific claim "no known CREs near this gene".
    source_errors = getattr(df, "attrs", {}).get("source_errors")
    if source_errors:
        payload["source_status_note"] = PARTIAL_COVERAGE_PREFIX + str(source_errors)
    return payload


def mammalian_list_celltypes(
    organism: str = "human",
    model: str = "census",
    contains: Optional[str] = None,
    tissue: Optional[str] = None,
    assay: Optional[str] = None,
    max_rows: int = 200,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
    device: Optional[Union[str, int]] = None,
) -> Dict[str, Any]:
    """List mammalian celltypes from Census or gReLU task metadata."""
    org = normalise_mammalian_organism(organism)
    mdl = _normalise_model(model)

    if mdl in CENSUS_LIST_MODELS:
        if tissue:
            result = tissue_to_celltypes(
                tissue=tissue,
                organism=org,
                contains=contains,
                top_n=max_rows,
                use_tissue_general=use_tissue_general,
                census_version=census_version,
            )
            return {"source": "census", "model": "census", **result}

        result = census_browse(
            organism=to_grelu_organism(org),
            tissue=None,
            cell_type=None,
            contains=contains,
            top_n=max_rows,
            use_tissue_general=use_tissue_general,
            census_version=census_version,
        )
        if "error" in result:
            return {"source": "census", "model": "census", "organism": org, **result}
        return {"source": "census", "model": "census", "organism": org, **result}

    if mdl == "decima":
        # Decima's 201 labels are a mixed vocabulary -- CL-canonical
        # ("CD8-positive, alpha-beta T cell"), atlas-native ("Amygdala
        # excitatory") and informal ("type II pneumocyte") -- with no ontology
        # term column, so the Census canonicalisation does NOT transfer:
        # neither "cardiomyocyte" nor "cardiac muscle cell" exists here.
        # Browsing the real vocabulary is therefore the only way to pick a
        # target, and the unknown-celltype errors raised by the predict path
        # explicitly tell the caller to come here.
        _validate_model_organism(mdl, org)
        loader = MammalianDecimaLoader(organism=org, device="cpu" if device is None else device)
        result = loader.list_celltypes()
        if not result.get("ok", True) or "error" in result:
            return {"source": "decima", "model": "decima", "organism": org, **result}

        # The worker returns bare label strings plus a label -> n_tracks map.
        # Pair them so the caller can see how much evidence backs each label.
        track_counts = result.get("track_counts") or {}
        rows = [
            {"cell_type": label, "n_tracks": int(track_counts.get(label, 0))}
            for label in (result.get("celltypes") or [])
        ]
        if contains:
            needle = contains.lower()
            rows = [r for r in rows if needle in r["cell_type"].lower()]
        rows.sort(key=lambda r: (-r["n_tracks"], r["cell_type"]))
        total = len(rows)
        return {
            "source": "decima",
            "model": "decima",
            "organism": org,
            "n_celltypes": total,
            "n_celltypes_total": result.get("n_celltypes"),
            "n_tracks": result.get("n_tracks"),
            "celltypes": rows[:max_rows],
            "truncated": total > max_rows,
            "guidance": (
                "Decima labels are its OWN vocabulary, not Census/CL -- neither "
                "'cardiomyocyte' nor 'cardiac muscle cell' exists here. Pass one of "
                "these strings verbatim as `celltypes=` to mammalian_predict."
                + ("" if total else f" No label contains {contains!r}; retry without a filter.")
            ),
        }

    _validate_model_organism(mdl, org)
    return grelu_list_celltypes(
        organism=to_grelu_organism(org),
        model=mdl,
        contains=contains,
        assay=assay,
        max_rows=max_rows,
        device=device,
    )


MAMMALIAN_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "name": "mammalian_predict",
        "description": (
            "Predict mammalian regulatory activity with gReLU models "
            "(Borzoi, ATAC-CATlas, MPRA-Gosai) or human Decima. Decima requires "
            "the separate gReLu-decima-hf conda environment."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "device": {
                    "type": ["string", "integer"],
                    "description": (
                        'cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.'
                    ),
                },
                "sequence": {"type": "string"},
                "organism": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
                "model": {
                    "type": "string",
                    "enum": ["borzoi", "catlas", "mpra-gosai", "decima"],
                    "default": "mpra-gosai",
                },
                "celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
                "aggregate_length": {"type": "string", "enum": ["sum", "mean", "max"], "default": "sum"},
            },
            "required": ["sequence"],
        },
    },
    {
        "name": "mammalian_optimize",
        "description": (
            "Optimize a mammalian CRE with gReLU ISM. Supports Borzoi "
            "human/mouse, human ATAC-CATlas, and human MPRA-Gosai. Human Decima "
            "optimization is not implemented in v1."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "device": {
                    "type": ["string", "integer"],
                    "description": (
                        'cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.'
                    ),
                },
                "target_celltype": {"type": ["string", "integer", "array"]},
                "organism": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
                "model": {"type": "string", "enum": ["borzoi", "catlas", "mpra-gosai"], "default": "mpra-gosai"},
                "off_target_celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
                "start_sequence": {"type": "string"},
                "element_length": {"type": "integer", "default": 200},
                "element_window": {"type": "array", "items": {"type": "integer"}},
                "max_iterations": {"type": "integer", "default": 100},
                "objective": {
                    "type": "string", "default": "difference",
                    "enum": ["difference", "fold_change", "log_gap"],
                    "description": (
                        "difference: T - B on native model outputs; fold_change: T / B. "
                        "T=mean target, B=max off-target after length pooling. "
                        "log_gap is a deprecated difference alias, not a logarithm."
                    ),
                },
                "seed": {"type": "integer"},
                "output_csv": {"type": "string"},
                "insertion_site": {"type": "string"},
            },
            "required": ["target_celltype"],
        },
    },
    {
        "name": "mammalian_known_cres",
        "description": "Fetch ENCODE SCREEN and/or NCBI RefSeq Functional Element annotations near a mammalian gene.",
        "input_schema": {
            "type": "object",
            "properties": {
                "gene_symbol": {"type": "string"},
                "species": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
                "sources": {"type": "array", "items": {"type": "string"}},
                "window_kb": {"type": "integer", "default": 100},
            },
            "required": ["gene_symbol"],
        },
    },
    {
        "name": "mammalian_list_celltypes",
        "description": "List mammalian celltypes from Census or model task metadata.",
        "input_schema": {
            "type": "object",
            "properties": {
                "device": {
                    "type": ["string", "integer"],
                    "description": (
                        'cpu, cuda, cuda:N, or GPU index. Default: automatic for gReLU, CPU for Decima.'
                    ),
                },
                "organism": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
                "model": {"type": "string", "default": "census"},
                "contains": {"type": "string"},
                "tissue": {"type": "string"},
                "assay": {"type": "string"},
                "max_rows": {"type": "integer", "default": 200},
                "use_tissue_general": {"type": "boolean", "default": True},
                "census_version": {"type": "string"},
            },
            "required": [],
        },
    },
]


TOOL_FUNCTIONS = {
    "mammalian_predict": mammalian_predict,
    "mammalian_optimize": mammalian_optimize,
    "mammalian_known_cres": mammalian_known_cres,
    "mammalian_list_celltypes": mammalian_list_celltypes,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a mammalian tool call."""
    if tool_name not in TOOL_FUNCTIONS:
        return {
            "error": f"Unknown mammalian tool: {tool_name}. Available: {list(TOOL_FUNCTIONS)}",
            "tool_name": tool_name,
        }
    try:
        return TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as exc:
        return {
            "error": str(exc),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


__all__ = [
    "MAMMALIAN_TOOL_SCHEMAS",
    "TOOL_FUNCTIONS",
    "handle_tool_call",
    "mammalian_known_cres",
    "mammalian_list_celltypes",
    "mammalian_optimize",
    "mammalian_predict",
]
