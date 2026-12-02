"""Apply the run's imported reporter to agent-facing scoring and design calls."""
from __future__ import annotations

from agenticcre.construct.reporter_import import reporter_cassette_from_env
from agenticcre.sdk.prompts import resolve_default_optimizer


def _check_scaffold(settings: dict, site: str) -> None:
    overrides = {"cargo_seq", "fp_name", "minimal_promoter_seq", "include_utr"}
    if overrides.intersection(settings) or settings.get("legacy_scaffold"):
        raise ValueError("The imported reporter fixes the promoter and cargo.")
    if settings.get("insertion_site", site) != site:
        raise ValueError("The insertion site must match the imported reporter.")


def prepare_cassette_call(server: str, tool: str, args: dict) -> None:
    """Validate and normalize a private copy of the MCP arguments before dispatch."""
    if "_reporter_cassette" in args:
        raise ValueError("Reporter context is supplied by the design session.")
    if server not in {"optimization", "prediction", "mammalian"}:
        return
    cassette = reporter_cassette_from_env()
    if cassette is None:
        return

    # Lookups and comparisons do not place a sequence in genomic context.
    # Wait collects previously bound jobs.
    if tool in {
        "list_models", "list_celltypes", "filter_celltypes", "decima_list_celltypes",
        "decima_filter_tasks", "grelu_list_celltypes", "mammalian_list_celltypes",
        "mammalian_known_cres", "get_similarity_weights", "compare_candidates",
        "rank_candidates", "decima_optimize_seeds_wait",
    }:
        return
    optimizer = resolve_default_optimizer()
    design_tools = ({"ledidi_optimize"} if optimizer == "ledidi" else
                    {"optimize_sequence", "decima_optimize", "decima_optimize_seeds"})
    if (tool not in design_tools | {"predict_activity", "decima_predict"}
            or args.get("model", "decima") not in {"decima", "daniodecima"}):
        raise ValueError(f"{tool} cannot model this reporter cassette with the selected optimizer {optimizer}.")

    _check_scaffold(args, cassette.insertion_site)
    if tool in {"predict_activity", "decima_predict"}:
        return

    if args.get("element_length", len(cassette.element)) != len(cassette.element):
        raise ValueError("element_length must match the editable interval of the imported cassette.")
    args["element_length"] = len(cassette.element)
    if tool == "ledidi_optimize" and args.get("n_restarts", 1) != 1:
        raise ValueError("Use one Ledidi start for the imported editable interval.")
    starts = args["seeds"] if tool == "decima_optimize_seeds" else [args]
    for start in starts:
        if start is not args:
            _check_scaffold(start, cassette.insertion_site)
        if start.get("start_sequence", cassette.element).upper() != cassette.element:
            raise ValueError("Every optimizer start must match the editable interval of the imported cassette.")
        start["start_sequence"] = cassette.element
