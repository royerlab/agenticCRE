from agenticcre.ism_guard import detect_uncollected_ism
for output in (None, {"error":"Request timed out"}, "MCP error -32001: Request timed out"):
    calls=[{"tool_name":"decima_optimize_seeds","tool_output":{"run_id":"r1","status":"submitted"}},
           {"tool_name":"decima_optimize_seeds_wait","tool_input":{"run_id":"r1"},"tool_output":output}]
    print(output,detect_uncollected_ism(calls))
