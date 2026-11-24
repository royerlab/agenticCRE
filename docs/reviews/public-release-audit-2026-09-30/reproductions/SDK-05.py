from agenticcre.agent import AgenticCREAgent
a = AgenticCREAgent(verbose=False,enable_sdk_hooks=False)
a._result.tool_calls=[{"tool_name":"atlas_search","tool_output":{},"tool_input":{}}]
print(len(a.get_reasoning_trace().steps))
a._result.tool_calls.append({"tool_name":"jaspar_scan","tool_output":{},"tool_input":{}})
print(len(a._result.tool_calls),len(a.get_reasoning_trace().steps))
