from agenticcre.agent import AgenticCREAgent
for tool in ("decima_optimize", "optimize_sequence", "grelu_optimize", "mammalian_optimize", "decima_optimize_seeds_wait"):
    a = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    out = {"best_sequence": "ACGT"*50, "best_score": 2.7}
    if tool.endswith("_wait"):
        out = {"run_id": "r1", "best_seed": out, "seeds": [out]}
    a._result.tool_calls = [{"tool_name": tool, "tool_input": {}, "tool_output": out}]
    r = a.get_design_result()
    print(tool, r.status, r.success, r.designed_sequence, r.scores)
