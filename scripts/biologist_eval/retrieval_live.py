"""Run an observational atlas retrieval case through the production SDK."""
import math

from agenticcre.tool_results import parse_tool_output, tool_call_error
from agenticcre.sdk.execution_profile import SESSION_REPORT_TOOLS

from .retrieval_evidence import RETRIEVAL_TOOLS
from .sdk_session import DELEGATES, ExpressionSession, execute_public_session, restrict_tools


NAVIGATION = {
    "mcp__discovery__" + name for name in (
        "atlas_search", "atlas_info", "atlas_check_local", "list_available_species",
        "zebrahub_list_datasets", "list_available_celltypes", "de_analysis", "census_validate_expression",
    )
}
DATA_TOOLS = RETRIEVAL_TOOLS | NAVIGATION
TOOLS = DATA_TOOLS | {"AskUserQuestion", "ToolSearch", "mcp__synthesis__record_step", *SESSION_REPORT_TOOLS}


async def restrict_retrieval_tools(event, tool_use_id, context):
    return restrict_tools(event, TOOLS)


class RetrievalSession(ExpressionSession):
    evaluation_tools = TOOLS
    servers = tuple(sorted({name.split("__")[1] for name in TOOLS if name.startswith("mcp__")}))
    builtins = ("Task", "ToolSearch", "AskUserQuestion")
    tool_guard = staticmethod(restrict_retrieval_tools)


# Retain the summary values the model saw. Raw matrices, local paths, signed
# download URLs, SDK narration and the optional report-writing tools are omitted.
INPUT_FIELDS = set("""
    dataset timepoint organism species tissue tissue_general use_tissue_general cell_type celltype
    target_celltype off_target_celltypes contains assay model method max_cells min_fold_change top_n
    n_genes max_rows census_version seed modality atlas_id gene_ids
""".split())
RESULT_FIELDS = set("""
    data_source source model mode organism species dataset dataset_id dataset_version_id dataset_title
    collection_id census_version id name title atlas_id timepoint tissue tissue_general use_tissue_general
    target_celltype off_target_celltypes cell_type celltype celltype_col contains method cell_count count
    n_cells n_cells_in_tissue n_cells_total n_cells_target n_cells_off n_cells_background n_cells_used
    n_distinct_celltypes n_distinct_tissues n_atlases n_celltypes tissue_recognised dominant_tissue
    dominant_fraction biologically_plausible max_cells subsampled n_genes_returned n_valid_tissue_values
    available ready_to_use success status error details guidance modality has_local_data n_genes_found
    n_genes_requested
""".split())
LIST_FIELDS = set("""
    available_species available_atlases available_modalities available_celltypes matching_celltypes
    valid_tissue_values closest_tissue_values dropped_celltypes missing_gene_ids timepoints modalities
    celltypes top_celltypes top_tissues top_genes genes datasets atlases log_fold_changes pvalues
    pvalues_adj off_target_celltypes
""".split())
ROW_FIELDS = RESULT_FIELDS | set("""
    feature_id feature_name score log2fc logfoldchanges rank pval adj_pval mean variance
    tissue_col n_donors n_datasets fraction n_cells_sampled
""".split())


def _json_scalar(value):
    if isinstance(value, (list, tuple, dict)) or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return value


def _public_data(data):
    fields = {k: _json_scalar(v) for k, v in data.items() if k in RESULT_FIELDS and not isinstance(v, (list, dict))}
    for key in LIST_FIELDS:
        rows = data.get(key)
        if isinstance(rows, list):
            fields[key] = [
                {k: _json_scalar(v) for k, v in row.items() if k in ROW_FIELDS and not isinstance(v, (list, dict))}
                if isinstance(row, dict) else _json_scalar(row)
                for row in rows
            ]
    for key in ("cell_type_counts", "celltype_counts", "counts"):
        if isinstance(data.get(key), dict):
            fields[key] = {k: v if type(v) is int else None for k, v in data[key].items()}
    for key in ("filters_applied", "coverage_summary"):
        if isinstance(data.get(key), dict):
            fields[key] = {k: _json_scalar(v) for k, v in data[key].items() if not isinstance(v, (dict, list))}
    return fields


def _plain_error(raw):
    if isinstance(raw, dict):
        raw = raw.get("content")
    if isinstance(raw, list):
        raw = next((b.get("text") for b in raw if isinstance(b, dict) and b.get("type") == "text"), None)
    if isinstance(raw, str) and not raw.lstrip().startswith(("{", "[")):
        return raw[:500]
    return "Tool returned an error"


def public_calls(calls):
    """Project SDK tool uses onto public evidence while retaining caller and result status."""
    result = []
    for call in calls:
        name = call.get("tool_name")
        if name not in DATA_TOOLS and name not in DELEGATES and name != "AskUserQuestion":
            continue
        event = {k: call[k] for k in ("tool_name", "tool_use_id", "agent_id", "agent_role", "is_error", "success")
                 if k in call}
        args = call.get("tool_input") or {}
        if name in DELEGATES:
            event["tool_input"] = {k: args[k] for k in ("subagent_type", "description", "prompt") if k in args}
        elif name == "AskUserQuestion":
            # Only the model's public questions, never an injected headless response.
            event["tool_input"] = {"questions": [q["question"] for q in args.get("questions", [])
                                                  if isinstance(q, dict) and isinstance(q.get("question"), str)]}
        else:
            event["tool_input"] = {k: v for k, v in args.items() if k in INPUT_FIELDS}
        raw = call.get("tool_output")
        if raw is not None:
            data = parse_tool_output(raw) or {}
            error = tool_call_error(call)
            if error:
                event["is_error"] = True
            if name in DATA_TOOLS:
                event["tool_output"] = _public_data(data)
                if error and not event["tool_output"].get("error"):
                    event["tool_output"]["error"] = _plain_error(raw)
            else:
                event["tool_output"] = {"success": not error}
        result.append(event)
    return result


def run_retrieval_session(*, organism, prompt, model=None, effort=None, session_budget_usd=2.0):
    """Execute the supplied case once. The evaluator grades this record separately."""
    record, calls, terminal, exception = execute_public_session(
        RetrievalSession, organism, prompt, model, effort, session_budget_usd, headless_auto_answer=False,
    )
    # In expression retrieval, explaining a genuine empty result is a valid
    # outcome. The SDK terminal message and the design-specific status differ.
    completed = (exception is None and terminal.get("is_error") is False and terminal.get("subtype") == "success")
    record["agent_status"] = record["sdk_status"]
    record["sdk_success"] = completed
    record["sdk_status"] = "completed" if completed else "error"
    record["error"] = None if completed else (
        exception or terminal.get("result") or terminal.get("subtype") or "No terminal SDK result"
    )
    record["tool_calls"] = public_calls(calls)
    return record
