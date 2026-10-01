"""Model tool inventories, separate from scientific compute routing.

These profiles restrict tools presented to the language model. They are not an
OS sandbox for the registered scientific Python/MCP implementations.
"""
EXECUTION_PROFILES = ("tool-only", "trusted-shell")
TOOL_ONLY_BUILTINS = ("Task", "AskUserQuestion", "ToolSearch")
BLOCKED_BUILTINS = (
    "Bash", "Read", "Write", "Edit", "MultiEdit", "NotebookEdit",
    "Glob", "Grep", "WebFetch", "WebSearch", "Skill",
)
BLOCKED_REPORT_TOOLS = (
    "mcp__synthesis__report_subagent",
    "mcp__synthesis__verification_subagent",
)
SESSION_REPORT_TOOLS = (
    "mcp__synthesis__read_session_report",
    "mcp__synthesis__write_session_report",
)

TOOL_ONLY_WORKFLOW = """
Execution profile: tool-only. Use the registered scientific MCP tools and the
available orchestration tools. Generic shell, Python execution, Read, Write,
Edit, file search, and web browsing tools are unavailable; do not attempt to
load them through ToolSearch or delegate shell/file work to another agent.
Run role Tasks synchronously (do not set run_in_background).

This profile replaces any earlier Read/Write/Bash report instructions:
- Read role reports using mcp__synthesis__read_session_report(report_name=...).
- Persist each complete report object using
  mcp__synthesis__write_session_report(report_name=..., report={...}).
- The only names are biologist_report.json, ml_prediction_report.json, and
  interpretation_report.json. The server chooses this run's private workspace;
  do not supply paths or a session directory. For a revision, read the canonical
  report and write its updated complete object under the same name. The server
  automatically preserves the previous ML/interpretation report in round_1/2
  snapshots (at most two changed revisions per session); do not snapshot with
  Bash or supply snapshot filenames. Identical retries do not consume a round.
- Preserve the report schemas described above. The orchestrator assembles the
  master report from these same canonical files. Use returned scientific tool
  data directly; if a task needs an unavailable arbitrary script, report that
  limitation rather than inventing results or requesting an unrestricted tool.
"""

TOOL_ONLY_BASELINE_WORKFLOW = """
Execution profile: tool-only, without the role/report harness. Use registered
scientific MCP tools. Generic shell, Python execution, Read, Write, Edit, file
search, web browsing, role Tasks, and synthesis tools are unavailable. ToolSearch
cannot grant them. Use returned scientific data directly; report any unavailable
operation as a limitation rather than inventing results.
"""
