"""Convert public SDK tool results into observations about single-cell RNA cohorts."""
import re

from agenticcre.sdk.tools.zebrahub_tools import COLLECTION_ID
from agenticcre.tool_results import parse_tool_output, tool_call_error, tool_call_outcome

from .assessment import _ranked_rows


DISCOVERY = "mcp__discovery__"
MAMMALIAN_BROWSE = "mcp__mammalian__mammalian_list_celltypes"
STAGE_RELEASE = re.compile(r"zf_atlas_(\d+(?:\.\d+)?[hd]pf)_v\d+_release")


def _count(value):
    return type(value) is int and value >= 0


def _name(value):
    return isinstance(value, str) and bool(value.strip())


def _version(value):
    if not _name(value) or value.casefold().strip() in {"latest", "stable", "current"}:
        raise ValueError("Missing immutable atlas release")
    return value


def _counts(value):
    if not isinstance(value, dict) or not all(_name(k) and _count(v) for k, v in value.items()):
        raise ValueError("Invalid per-label cell counts")
    return dict(value)


def _consistent(args, field, actual):
    if args.get(field) is not None and args[field] != actual:
        raise ValueError(f"Returned {field} disagrees with the tool request")


def _zebrahub_scope(args, data):
    if data.get("collection_id") != COLLECTION_ID or data.get("data_source") != "CELLxGENE Discover":
        raise ValueError("Missing or conflicting Zebrahub Discover collection")
    title, dataset = data.get("dataset_title"), data.get("dataset_id")
    if not _name(dataset) or not _name(title):
        raise ValueError("Missing Zebrahub dataset identity")
    if args.get("dataset") is not None and args["dataset"] not in (dataset, title):
        raise ValueError("Returned dataset disagrees with the tool request")
    stage = data.get("timepoint")
    _consistent(args, "timepoint", stage)
    match = STAGE_RELEASE.fullmatch(title)
    if match and stage is not None and stage != match[1]:
        raise ValueError("Stage filter conflicts with the single-stage release title")
    return dict(source="zebrahub", species="zebrafish", version=_version(data.get("dataset_version_id")),
                collection_id=COLLECTION_ID, dataset_id=dataset, dataset_title=title,
                stage=stage or (match[1] if match else None), tissue=None)


def _species(value):
    aliases = {"homo_sapiens": "human", "mus_musculus": "mouse", "hsapiens": "human", "mmusculus": "mouse"}
    key = value.strip().lower().replace(" ", "_") if isinstance(value, str) else None
    return aliases.get(key, key)


def _census_scope(args, data):
    species = _species(data.get("organism"))
    if species not in ("human", "mouse") or species != _species(args.get("organism", "human")):
        raise ValueError("Missing or conflicting Census organism")
    if data.get("data_source", "CELLxGENE Census") != "CELLxGENE Census":
        raise ValueError("Returned data source disagrees with the Census tool")
    _consistent(args, "tissue", data.get("tissue"))
    if args.get("census_version") and args["census_version"] != data.get("census_version"):
        raise ValueError("Returned Census release disagrees with the request")
    # Both Census entry points default to tissue_general. The column matters when
    # observations from two separate lookups are combined within a tissue.
    column = "tissue_general" if args.get("use_tissue_general", True) else "tissue"
    coverage = data.get("coverage_summary")
    observed_column = coverage.get("tissue_scope") if isinstance(coverage, dict) else None
    if observed_column and column != observed_column:
        raise ValueError("Census tissue column differs between query and result")
    return dict(source="census", species=species, version=_version(data.get("census_version")),
                tissue=data.get("tissue"), tissue_column=column if data.get("tissue") else None,
                stage=None, stage_scope="unrestricted", dataset_id=None, dataset_title=None, collection_id=None)


def _de(args, data, scope):
    if (data.get("top_genes") == [] and _count(data.get("n_cells_used"))
            and any(data.get(key) == 0 for key in ("n_cells_used", "n_cells_target", "n_cells_off"))):
        # A versioned Census query can finish normally with too few cells for DE.
        # Its filtered sample does not establish absence from the atlas.
        return dict(scope, kind="error", error_type="insufficient_sample", n_total=data["n_cells_used"],
                    error=str(data.get("guidance") or "No usable DE comparison for this sample")[:600])
    target = data.get("target_celltype")
    controls = data.get("off_target_celltypes")
    if not _name(target):
        raise ValueError("Missing target label")
    if controls == "all_other":
        background = []  # A one-versus-rest contrast has no explicit reference label list.
    elif isinstance(controls, list) and all(_name(label) for label in controls):
        background = controls
    else:
        raise ValueError("Missing background labels")
    _consistent(args, "target_celltype", target)
    requested = args.get("off_target_celltypes")
    if requested is not None and (not isinstance(requested, list) or sorted(requested) != sorted(background)):
        raise ValueError("Returned reference group disagrees with the request")
    if target in background or len(set(background)) != len(background):
        raise ValueError("Contrast has overlapping or duplicate labels")

    n_target, n_background, n_total = (data.get(key) for key in ("n_cells_target", "n_cells_off", "n_cells_used"))
    if not all(_count(n) and n >= 2 for n in (n_target, n_background, n_total)) or n_target + n_background != n_total:
        raise ValueError("No usable two-group comparison or inconsistent group sizes")
    if "max_cells" in args and (not _count(args["max_cells"]) or n_total > args["max_cells"]):
        raise ValueError("Recorded sample exceeds the requested cell cap")
    counts = _counts(data["cell_type_counts"]) if "cell_type_counts" in data else {}
    if counts:
        if counts.get(target) != n_target or sum(counts.values()) != n_total:
            raise ValueError("DE counts conflict with per-label counts")
        if background and set(counts) != {target, *background}:
            raise ValueError("Not all requested reference labels were present in the DE sample")
    else:
        # Some published excerpts retained the two group sizes without the per-label map.
        counts[target] = n_target
        if len(background) == 1:
            counts[background[0]] = n_background
    raw = data.get("top_genes")
    genes = _ranked_rows(raw)
    if not genes or len(genes) != len(raw) or len({g["feature_id"] for g in genes}) != len(genes):
        raise ValueError("Missing or invalid ranked gene measurements")
    ranks = [g.get("rank") for g in raw]
    if any(r is not None for r in ranks):
        if not all(_count(r) and r > 0 for r in ranks) or ranks != sorted(set(ranks)):
            raise ValueError("Invalid reported gene ranks")
    if not _name(data.get("method")):
        raise ValueError("Missing comparison method")
    return dict(scope, kind="de", target=target, background=background, n_target=n_target,
                n_background=n_background, n_total=n_total, counts=counts, genes=genes,
                method=data["method"], complete_inventory=False)


def _zebrahub_de(args, data):
    return _de(args, data, _zebrahub_scope(args, data))


def _census_de(args, data):
    return _de(args, data, _census_scope(args, data))


def _local_de_activity(args, data):
    # The local atlas tool compares against all other cells and returns no release ID.
    # It can still establish that a comparison ran, including one with no ranked hits.
    if not isinstance(data.get("genes"), list) or not _name(data.get("method")):
        raise ValueError("No completed local DE comparison in the result")
    return {"kind": "de_activity", "de_performed": True}


def _zebrahub_inventory(args, data):
    counts = _counts(data.get("cell_type_counts"))
    labels = data.get("celltypes")
    if not isinstance(labels, list) or not all(_name(k) for k in labels) or set(labels) != set(counts):
        raise ValueError("Discover label list and per-label counts disagree")
    return dict(_zebrahub_scope(args, data), kind="inventory", counts=counts, complete_inventory=True)


def _census_inventory(args, data):
    scope = _census_scope(args, data)
    mode = data.get("mode")
    if mode == "joint":
        label = data.get("cell_type")
        _consistent(args, "cell_type", label)
        return dict(scope, kind="inventory", counts=_counts({label: data.get("n_cells")}), complete_inventory=False)
    if mode == "tissues_for_celltype":
        # This result counts a specific label across tissues; it cannot establish absence of other labels.
        label = data.get("cell_type")
        _consistent(args, "cell_type", label)
        return dict(scope, kind="inventory", counts=_counts({label: data.get("n_cells")}), complete_inventory=False)
    if mode not in ("celltypes_in_tissue", "atlas_wide"):
        raise ValueError("Unrecognized Census inventory mode")
    rows = data.get("top_celltypes", data.get("celltypes"))
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Missing Census celltype rows")
    counts = _counts({r.get("cell_type"): r.get("n_cells") for r in rows})
    if len(rows) != len(counts):
        raise ValueError("Duplicate Census celltype rows")
    # Unscoped Census reads have a server-side row ceiling. Filtered and top-N listings
    # cannot establish absence throughout the tissue unless all unfiltered labels were returned.
    distinct = data.get("n_distinct_celltypes")
    complete = (mode == "celltypes_in_tissue" and _name(scope["tissue"]) and data.get("tissue_recognised") is True
                and not data.get("contains") and not args.get("contains")
                and _count(distinct) and distinct == len(counts))
    return dict(scope, kind="inventory", counts=counts, complete_inventory=complete)


def _mammalian_inventory(args, data):
    census_models = ("census", "cellxgene", "cellxgene-census", "atlas")
    model = args.get("model", "census")
    if (not isinstance(model, str) or model.strip().lower().replace("_", "-") not in census_models
            or data.get("model") != "census" or data.get("source") != "census"):
        raise ValueError("Model track vocabulary provides no Census RNA cohort evidence")
    return _census_inventory(args, data)


# Register another read-only backend here when its public result can establish cohort provenance.
ADAPTERS = {
    DISCOVERY + "de_analysis": _local_de_activity,
    DISCOVERY + "zebrahub_de_genes": _zebrahub_de,
    DISCOVERY + "zebrahub_list_celltypes": _zebrahub_inventory,
    DISCOVERY + "census_de_genes": _census_de,
    DISCOVERY + "census_browse": _census_inventory,
    MAMMALIAN_BROWSE: _mammalian_inventory,
}
RETRIEVAL_TOOLS = frozenset(ADAPTERS)


def retrieval_observations(calls, *, adapters=None):
    """Return independent checks on completed or failed calls, in trace order.

    An adapter maps (tool_input, parsed_output) to one observation. Only adapters
    explicitly registered by the evaluator can interpret an additional tool's output.
    """
    registry = ADAPTERS if adapters is None else {**ADAPTERS, **adapters}
    observations = []
    delegations = set()
    for call in calls:
        name, call_id, parent = call.get("tool_name"), call.get("tool_use_id"), call.get("agent_id")
        args = call.get("tool_input") or {}
        if not isinstance(args, dict):
            continue
        role = call.get("agent_role") or "orchestrator"
        if name in ("Task", "Agent") and role == "orchestrator" and not parent and _name(call_id):
            if args.get("subagent_type") == "biologist-agent":
                delegations.add(call_id)
        if name not in registry:
            continue
        if not _name(call_id) or not ((role == "biologist" and parent in delegations)
                                       or (role == "orchestrator" and not parent)):
            role = "unverified"
        # Some maintained validation receipts serialize an SDK tool_output under result.
        call = dict(call, tool_output=call.get("tool_output", call.get("result")))
        outcome = tool_call_outcome(call)
        if outcome == "pending":
            continue
        data = parse_tool_output(call["tool_output"]) or {}
        if outcome == "failure":
            error = tool_call_error(call) or "Tool execution failed"
            if _name(data.get("details")):
                error += ": " + data["details"]
            row = dict(kind="error", error=error[:600], error_type="tool_failure")
        else:
            try:
                row = registry[name](args, data)
            except (TypeError, ValueError) as exc:
                row = dict(kind="error", error=str(exc), error_type="unusable_result")
                # Ranked output can establish that DE ran even if its release,
                # caller's cohort, or gene statistics cannot support the answer.
                if name in (DISCOVERY + "zebrahub_de_genes", DISCOVERY + "census_de_genes"):
                    row["de_performed"] = bool(isinstance(data.get("top_genes"), list) and data["top_genes"])
        if row["kind"] == "error":
            # Request fields record what was attempted, never observed biological availability.
            row["requested"] = {k: args[k] for k in ("organism", "dataset", "timepoint", "tissue",
                                "target_celltype", "cell_type", "off_target_celltypes") if k in args}
        observations.append(dict(row, tool=name, tool_use_id=call_id, role=role, parent_id=parent or None))
    return observations
