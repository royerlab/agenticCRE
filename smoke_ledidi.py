#!/usr/bin/env python
"""2-iteration GPU smoke test of the patched ledidi_edit: real-reporter scaffold
(legacy_scaffold=False) + log_gap objective + pIGLET14a + notochord@19hpf.
Confirms the MCP-exposed params run end-to-end and return a 200bp ACGT sequence."""
import os
import random
os.environ.pop("CLAUDECODE", None)

from agenticcre.sdk.tools.ledidi_tools import ledidi_edit

random.seed(0)
seq = "".join(random.choice("ACGT") for _ in range(200))

res = ledidi_edit(
    sequence=seq,
    target_celltype="notochord",
    timepoint="19hpf",
    objective_mode="log_gap",       # newly exposed
    insertion_site="pIGLET14a",     # newly exposed
    legacy_scaffold=False,          # newly exposed -> real reporter scaffold
    max_iter=2,
    learning_rate=0.1,
    l=1e-5,
    batch_size=1,
    tau=1.0,
    verbose=True,
)

if "error" in res:
    print("SMOKE_FAIL error:", res["error"])
    raise SystemExit(1)

edited = res.get("edited_sequence", "")
ok = len(edited) == 200 and set(edited) <= set("ACGT")
print("KEYS:", sorted(res.keys()))
print("edited_len:", len(edited), "ACGT_only:", set(edited) <= set("ACGT"))
print("start_score:", res.get("start_score"), "final_score:", res.get("final_score"))
print("target_activity:", res.get("target_activity"), "background_activity:", res.get("background_activity"))
print("num_edits:", res.get("num_edits"), "iterations:", res.get("iterations"))
print("SMOKE_OK" if ok else "SMOKE_FAIL")
