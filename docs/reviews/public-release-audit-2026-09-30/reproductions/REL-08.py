from agenticcre.agent import AgenticCREAgent
opts = AgenticCREAgent()._build_options()
print(opts.permission_mode)
print(opts.disallowed_tools)
print({name: "Bash" in agent.tools for name, agent in opts.agents.items()})

