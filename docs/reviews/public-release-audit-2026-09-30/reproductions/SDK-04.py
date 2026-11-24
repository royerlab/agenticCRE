import asyncio, os
from agenticcre.agent import AgenticCREAgent
from agenticcre.mcp.synthesis_server import record_step_mcp
os.environ.pop("SESSION_DIR", None)
os.environ.pop("AGENTICCRE_SESSION_DIR", None)
a = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
opts = a._build_options("Design an enhancer")
print(a._session_dir(), opts.env.get("SESSION_DIR"))
print({k:"${SESSION_DIR}" in v.prompt for k,v in opts.agents.items()})
print(asyncio.run(record_step_mcp.handler({"role":"biologist",
    "reasoning":"Resolve target labels", "intended_tool":"list_celltypes"})))
