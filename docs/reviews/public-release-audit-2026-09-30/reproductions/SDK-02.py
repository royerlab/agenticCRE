from agenticcre.agent import AgenticCREAgent
from claude_agent_sdk import ResultMessage
a = AgenticCREAgent(verbose=False)
a._result.tool_calls = [{"tool_name":"atlas_search","tool_input":{},"tool_output":{"matches":[]}}]
a._process_message(ResultMessage(subtype="error_max_turns", duration_ms=100,
    duration_api_ms=100, is_error=True, num_turns=2, session_id="stub",
    result="Exceeded maximum turns"))
r = a.get_design_result()
print(r.status, r.success, r.error_message, r.metadata)
