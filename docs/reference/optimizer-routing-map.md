# How to change which optimizer the agent uses

Every place the optimizer choice is decided, in the order it takes effect. Written
after a Phase D pilot ran ISM on all 37 tasks while every log printed
`default optimizer: ledidi`, because the switch had been wired into a function
nothing calls.

**Read this first:** the prompt is the only real lever, the tool list is not a
gate, and there is no runtime API for the orchestrator to pick per sub-agent.

## The one-line answer

Set `AGENTICCRE_DEFAULT_OPTIMIZER` to `ledidi` or `ism`, then verify the prompt
actually changed. Nothing else is needed, and nothing else is sufficient.

```bash
export AGENTICCRE_DEFAULT_OPTIMIZER=ledidi
```

`scripts/cre-designbench/submit_bench.slurm:67` defaults it to `ism`, echoes it,
and passes it into the cell. `scripts/run4-triage/supervisor.py:154` forwards it
per submitted array. `prompts.resolve_default_optimizer()` reads it and RAISES on
an unrecognised value rather than falling back to ISM, because a typo that quietly
runs the expensive optimizer is the exact failure this lever exists to prevent.

## What the env var actually changes

`prompts.py` turns the value into two prompt edits. Both are substitutions with
fail-loud anchors; neither appends.

| function | what it rewrites |
|---|---|
| `get_reasoning_patterns()` | the two routing lines in `REASONING_PATTERNS` — de-novo design and existing-sequence |
| `apply_optimizer_to_ml_prompt()` | the ai-ml-scientist's Step 2, replacing the ISM sweep with Ledidi runs |

Both raise `RuntimeError` if their anchor text has drifted. Do not "fix" that by
softening the check. A silent no-op here restores ISM with no visible signal, which
is what cost a full 37-task pilot.

## The four places that name an optimizer, and which ones matter

| # | location | live? | effect |
|---|---|---|---|
| 1 | `sdk_agents.get_orchestrator_prompt_for_sdk` | **YES** — `agent.py:498` calls it | the orchestrator's routing table |
| 2 | ai-ml-scientist Step 2, `sdk_agents.AI_ML_SCIENTIST_AGENT_PROMPT` | **YES** | a MANDATORY `decima_optimize_seeds` sweep |
| 3 | `prompts.get_orchestrator_prompt` | **NO — dead code** | nothing imports or calls it |
| 4 | `skills/ai-ml-scientist/SKILL.md` | **NO — inert** | `status: scaffold-pending-curation`; `load_skill` returns "" unless `production` |

Number 2 is the one that produced the damage. It reads "run a SAME-SEED OBJECTIVE
SWEEP via ONE `decima_optimize_seeds` call" and "You MUST call
`decima_optimize_seeds_wait(run_id)`". That single mandate accounted for 206
`decima_optimize_seeds` plus 193 `_seeds_wait` of 616 optimizer calls. An appended
override cannot cancel an explicit mandate, which is why the block is replaced.

Number 3 is a trap for the next person: it looks like the right place, it contains
a working lever, and editing it changes nothing. Check `agent.py:498` before
believing any prompt edit.

## What is NOT a lever

**The tool list does not gate anything.** `AI_ML_SCIENTIST_AGENT_TOOLS`
(`sdk_agents.py:533`) already contains `decima_optimize`, `decima_optimize_seeds`,
`grelu_optimize`, `ledidi_edit`, `ledidi_optimize` and `mammalian_optimize`.
Removing an entry is not a deny gate: `agent.py:563` sets
`permission_mode="bypassPermissions"` with `disallowed_tools` unset, and agents
have been observed calling off-allowlist tools 31 times. Enforcement for
sub-agent `AgentDefinition.tools` has never been tested. Never claim an ablation
guarantee from that list.

**The orchestrator cannot choose per sub-agent at runtime.** `AgentDefinition`
carries a `model` field, but `agent.py:504-506` overwrites it uniformly for all
three role agents at client construction, and `effort` is a single process-wide
value passed to `ClaudeAgentOptions` (`agent.py:561`). Making either vary by role
needs new agent types (for example `biologist-deep` and `biologist-fast`) for the
orchestrator to select between. It is not a config change.

**`prompts.py:511`'s `{optimizer}` placeholder has no caller.** It is display text
inside an AskUserQuestion table. Setting it does nothing.

## Verify, every time

The lever is invisible in the cell log — `default optimizer: ledidi` prints from
bash and says only that the env var was set, not that the prompt changed. Build
both prompts and compare:

```bash
cd <your worktree>
source ./scripts/activate_grelu.sh      # relative path, no pipe, no redirect
./scripts/assert_agenticcre_tree.sh     # separate command; exits 1 on the wrong tree

python - <<'PY'
import os, sys
def build(opt):
    for m in [k for k in list(sys.modules) if k.startswith("agenticcre")]: del sys.modules[m]
    os.environ["AGENTICCRE_DEFAULT_OPTIMIZER"] = opt
    from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk, get_ai_ml_scientist_agent
    return get_orchestrator_prompt_for_sdk("zebrafish"), get_ai_ml_scientist_agent("zebrafish").prompt
for opt in ("ism", "ledidi"):
    orch, ml = build(opt)
    print(opt,
          "ism_route=", "**De novo design (no sequence)** → `decima_optimize`" in orch,
          "ledidi_route=", "**De novo design (no sequence)** → `ledidi_optimize`" in orch,
          "ism_mandate=", "OBJECTIVE SWEEP via ONE ``decima_optimize_seeds`` call" in ml)
PY
```

Under `ledidi` the ISM route and the ISM mandate must both be **absent**.
`tests/unit/test_ledidi_default_routing.py` asserts exactly this and is
mutation-verified.

**Do not assert on the presence of `"ledidi_optimize"` alone.** The tool inventory
lists it in every prompt regardless of which optimizer is pinned, so that
assertion passes when the lever is completely broken.

The ground truth after a run is the call log, not the prompt:

```bash
grep -h '"tool_start"' <out>/*/rep0/session_*/tool_calls.jsonl \
  | python3 -c "
import json,sys,collections
c=collections.Counter()
for l in sys.stdin:
    n=json.loads(l).get('tool_name','')
    if 'optimi' in n or 'ledidi' in n: c[n]+=1
print(c)"
```

## Known state of each optimizer, as of 2026-11-23

| optimizer | works? | cost per call |
|---|---|---|
| `decima_optimize` (ISM, zebrafish) | yes | ~16 min |
| `decima_optimize_seeds` + `_wait` | yes | up to 93 min |
| `ledidi_edit` / `ledidi_optimize` | yes, **but only with a reporter** — see below | ~4 min at `max_iter=200` |
| `mammalian_optimize` | **hangs until the MCP idle timeout** | 288 min, then fails |

**Ledidi needs a cargo.** Issue #517 fixed the edit penalty that made it return
its input sequence, and it now edits — but only when the construct carries a
reporter. Measured on one GPU, Zebrahub 304-head checkpoint, MHB at 16hpf,
160 bp element, `max_iter=200`, all other settings at their defaults
(job 38361302):

| construct | runs | zero-edit | edits |
|---|---|---|---|
| `cargo_seq=""` (the DEFAULT) | 8 | **8 of 8** | all zero |
| `cargo_seq=EBFP` (717 bp) | 3 | 0 of 3 | 66, 85, 69 |

On a bare construct the whole objective spans ~4e-04, so at the new default
`l=0.001` one edit still costs more than any edit can buy and `ledidi_edit`
raises `LedidiZeroEditError`. With the cargo the objective reaches T≈4.0 and the
same default has three orders of magnitude of headroom. **Pass a cargo, or pass
`l` below the per-edit effect size on your own scaffold.** A zero-edit run is
now a loud refusal rather than a silent no-op, which is the part that shipped.

Do not raise `learning_rate` to force edits. At `lr=100` the run makes edits and
drives Ledidi's own loss from 25.0 to 0.005 while the element re-scores worse
than the start: AdamW's decoupled weight decay multiplies every weight by
`(1 - lr*0.01)` per step, so the −1000 out-of-element position lock is erased
and the optimizer rewrites the genomic context instead. Measured at 60 steps the
lock stands at −942 (lr=0.1), −547 (lr=1.0) and −1.8 (lr=10). `lr=1.0`, the
signature default, scored best of {0.1, 1.0, 10.0} in both objective modes, and
no NaN appeared at any of them.

Mammalian tasks still cannot complete. The note that recorded this,
`mammalian-optimize-hangs.md`, was not merged into the main branch.

## Adding a third optimizer

The audit ranks SA-1prop 1.23 and AdaLead 1.19 above ISM 0.99, so a cheaper
*and* better arm may already exist. To add one:

1. Add the value to `resolve_default_optimizer()`.
2. Add a routing-substitution tuple beside `_LEDIDI_ROUTING_SUBS`.
3. Add a Step 2 replacement beside `_LEDIDI_STEP2`, describing what the tool
   actually accepts. Do not promise an `objective_mode` sweep to a tool that has
   no such parameter.
4. Extend `tests/unit/test_ledidi_default_routing.py` with the same
   absent-not-merely-contradicted assertions.
5. Before a fleet run, probe the tool once on a GPU and confirm it returns a
   non-zero `num_edits`. Both defects above would have been caught by that one
   check.
