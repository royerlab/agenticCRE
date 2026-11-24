import json
from agenticcre.agent import AgenticCREAgent
from claude_agent_sdk import AssistantMessage, ToolUseBlock, UserMessage, ToolResultBlock
a = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
a._process_message(AssistantMessage(model="stub",content=[
    ToolUseBlock(id="t",name="mcp__optimization__decima_optimize",input={})]))
a._process_message(UserMessage(content=[ToolResultBlock(tool_use_id="t",
    content=json.dumps({"error":"CUDA out of memory"}),is_error=True)]))
r = a.get_design_result()
print(r.status, r.success, r.error_message, [s.outcome for s in r.reasoning.steps])
