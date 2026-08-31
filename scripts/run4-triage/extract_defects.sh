#!/usr/bin/env bash
# Deterministic defect extraction from CRE-DesignBench Run3 traces.
# Produces: one per-task digest JSON + a repo-wide defect register.
# Usage: scripts/run4-triage/extract_defects.sh <traces_dir> <out_dir>
set -euo pipefail
T="${1:?traces dir}"; OUT="${2:?out dir}"; mkdir -p "$OUT/digests"

# --- per-task digest: keeps every tool call, but only a return snippet ---
for f in "$T"/*.json; do
  b=$(basename "$f" .json)
  jq '{
    run_id, item_id, tier, species, status, error, schema_valid,
    schema_violations, schema_warnings,
    trace_claimed_infra_failures: .infra_failures,
    trace_claimed_infra_failure_ratio: .infra_failure_ratio,
    observed_failed_calls: ([ .tool_calls[] | select((.full_return // "" | tostring) | test("^Error|Error:|Traceback|Exception|not found|exceeds maximum allowed tokens|No module named|Invalid|must be a non-empty|no response or progress for|timed out after|idle timeout";"i")) ] | length),
    prompt_verbatim,
    plan_pre_execution: (.plan_pre_execution // "" | .[0:3000]),
    final_text_tail: (.final_text // "" | .[-3000:]),
    n_reasoning_entries: (.reasoning_trace // [] | length),
    n_reasoning_nonempty: ([(.reasoning_trace // [])[] | select((.|tostring|length) > 0)] | length),
    tool_calls: [ .tool_calls[] | {
      index, name, duration_ms, ok, error,
      args: (.full_args // {} | tostring | .[0:600]),
      ret_bytes: (.full_return // "" | tostring | length),
      ret_snippet: (.full_return // "" | tostring | .[0:700]),
      looks_failed: ((.full_return // "" | tostring)
        | test("^Error|Error:|Traceback|Exception|not found|exceeds maximum allowed tokens|No module named|Invalid|must be a non-empty|no response or progress for|timed out after|idle timeout";"i"))
    } ]
  }' "$f" > "$OUT/digests/$b.json"
done

# --- register: failure signatures grouped by tool ---
jq -rs '
  [ .[] | .run_id as $r | .tool_calls[]
    | (.full_return|tostring) as $ret
    | select($ret | test("^Error|Error:|Traceback|Exception|not found|exceeds maximum allowed tokens|No module named|Invalid|must be a non-empty|no response or progress for|timed out after|idle timeout";"i"))
    | { run:$r, tool:.name, bytes:($ret|length),
        sig: ( if ($ret|test("no response or progress for")) then "MCP_IDLE_TIMEOUT_ABORT"
               elif ($ret|test("timed out after")) then "TOOL_TIMED_OUT"
               elif ($ret|test("exceeds maximum allowed tokens")) then "OVERSIZED_RETURN"
               elif ($ret|test("Atlas file not found")) then "ATLAS_NOT_FOUND"
               elif ($ret|test("CUDA out of memory")) then "CUDA_OOM"
               elif ($ret|test("No module named")) then ($ret|capture("No module named (?<m>[^\\n\"]+)").m|"MISSING_MODULE "+.)
               elif ($ret|test("Exit code 144")) then "EXIT_144"
               elif ($ret|test("Cannot specify both")) then "API_ARG_CONFLICT"
               elif ($ret|test("not enabled in this context")) then "TOOL_NOT_ENABLED"
               elif ($ret|test("must be a non-empty")) then "EMPTY_SEQUENCE_ARG"
               elif ($ret|test("Traceback")) then "TRACEBACK"
               else "UNCLASSIFIED" end ) } ]
  | group_by(.tool + "||" + .sig)
  | map({ tool:.[0].tool, sig:.[0].sig, count:length,
          max_ret_bytes:([.[].bytes]|max),
          runs:([.[].run]|unique|sort) })
  | sort_by(-.count)' "$T"/*.json > "$OUT/defect_register.json"

# --- telemetry sanity: are ok/error fields ever set? ---
jq -rs '{
  total_tool_calls: ([.[].tool_calls|length]|add),
  distinct_ok_values: ([.[].tool_calls[].ok]|unique),
  distinct_error_values: ([.[].tool_calls[].error]|unique|length),
  calls_with_error_text_in_return:
    ([.[].tool_calls[]|select((.full_return|tostring)|test("^Error|Error:|Traceback|Exception|not found|exceeds maximum allowed tokens|No module named|Invalid|must be a non-empty|no response or progress for|timed out after|idle timeout";"i"))]|length),
  calls_that_are_mcp_idle_timeout_aborts:
    ([.[].tool_calls[]|select((.full_return|tostring)|test("no response or progress for|timed out after";"i"))]|length),
  traces_with_zero_infra_failure_ratio:
    ([.[]|select((.infra_failure_ratio//0)==0)]|length),
  traces_total: length
}' "$T"/*.json > "$OUT/telemetry_sanity.json"
echo "wrote $OUT/{defect_register.json,telemetry_sanity.json,digests/}"
