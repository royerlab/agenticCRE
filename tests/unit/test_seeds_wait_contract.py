"""D03 contract tests: the MCP idle-timeout export names and the
decima_optimize_seeds submit/wait/collect contract.

WHAT RUN3 ACTUALLY RAN — stated first because the original patch and its test
docstring both got it backwards. Run3 set NONE of the MCP timeout variables.
Its harness commits are 8f7c804 (29 runs), fb91b1e (5), 97edc73 (2) and
470d93f (1); `git show <c>:scripts/cre-designbench/submit_bench.slurm |
grep -c '^export MCP'` returns 0 for all four, and each carries the comment
"MCP client timeouts: DELIBERATELY UNSET." So the 1800000 ms stdio default
governed, and that default produced Run3's 39 aborts reading "sent no response
or progress for 1800s" over 19 cells. The dead export names
(MCP_TOOL_IDLE_TIMEOUT, MCP_TIMEOUT_MS) are a PROSPECTIVE Run4 defect: they
returned to this file on 2026-08-11, after Run3 finished, and have never
produced an observed abort.

Run3 evidence these tests do pin, all re-read from
results/cre-designbench/run3/<item>/rep0/trace.json:
  * Z2 idx 74: two log_gap seeds, best_score -0.1966763511637771 and
    +0.6163119350520778; the wait named seed 0. final_score, the key the
    ranking read, is absent from 0 of the 29 wait returns that carried a seed
    body (29 bodies out of 60 wait calls).
  * T1 idx 64: 9 seeds submitted as 7 log_gap + 2 simple, so a single
    best_score max compares numbers in two different objectives' units.
  * T1 idx 83: 'Unknown run_id' for an id this server minted, after the client
    abandoned the wait.
  * P1 idx 79: 5 seeds requested, 2 launched, 3 dropped with no field saying so.
  * P4 idx 64: 21 seeds requested, 19 dropped.

NOT VERIFIABLE HERE: the behavioural half of the rename check (V1) needs one
controlled single-cell SLURM run, which this environment forbids. Its
four-clause trace gate is written into the PR body as the required pre-Run4
check.
"""

import asyncio
import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from agenticcre.mcp import optimization_server as opt

REPO = Path(__file__).resolve().parents[2]
SLURM = REPO / "scripts/cre-designbench/submit_bench.slurm"

# The one idle-timeout name in the CLI's env allowlist (read out of the 2.1.251
# binary: new Set([MAX_MCP_OUTPUT_TOKENS, MCP_TOOL_TIMEOUT, MCP_TIMEOUT,
# CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT])).
IDLE = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"


@pytest.fixture(autouse=True)
def _clean_registries(monkeypatch):
    """Module-level registries outlive a test; a leaked run_id would let a
    later test read an earlier test's cached payload."""
    monkeypatch.delenv("AGENTICCRE_MAX_OPT_INITS", raising=False)
    for d in (opt._pending_seed_tasks, opt._pending_seed_meta,
              getattr(opt, "_completed_seed_results", {})):
        d.clear()
    yield
    for d in (opt._pending_seed_tasks, opt._pending_seed_meta,
              getattr(opt, "_completed_seed_results", {})):
        d.clear()


def _text(result):
    return json.loads(result["content"][0]["text"])


def _raw(result):
    return result["content"][0]["text"]


async def _submit(seeds, exec_impl, **extra):
    """Submit, then drain the background tasks so the wait is deterministic."""
    args = {"target_celltype": "blood island", "timepoint": "24hpf",
            "seeds": seeds}
    args.update(extra)
    with patch.object(opt, "execute_with_slurm", new=exec_impl):
        result = await opt.decima_optimize_seeds_mcp.handler(args)
        sub = _text(result)
        if sub.get("run_id"):
            await asyncio.gather(
                *opt._pending_seed_tasks.get(sub["run_id"], []),
                return_exceptions=True,
            )
        return sub, _raw(result)


# ---------------------------------------------------------------------------
# V1 (source-text half): the harness must export the name the CLI reads.
#
# A test that pins prose outlives the claim it was written for, so each token
# below carries what it protects. The behavioural half of V1 is a single-cell
# SLURM run and is NOT covered here.
# ---------------------------------------------------------------------------

def test_submit_bench_exports_the_idle_timeout_name_the_cli_reads():
    src = SLURM.read_text()

    # PROTECTS: the idle deadline itself. This is the only idle-timeout name in
    # the CLI's env allowlist; without it the 1800000 ms stdio default stands.
    assert re.search(rf"^export {IDLE}=", src, re.M), (
        f"{IDLE} is not exported; the CLI would keep its 1800s idle default."
    )

    # PROTECTS: against re-introducing the bare name as the only export. It
    # occurs in the binary only as a substring of the prefixed name.
    assert not re.search(r"^export MCP_TOOL_IDLE_TIMEOUT=", src, re.M), (
        "the unprefixed MCP_TOOL_IDLE_TIMEOUT is not read by the CLI."
    )

    # PROTECTS: the value the line above sets. The CLI takes the idle deadline
    # as min(idle, total), so dropping MCP_TOOL_TIMEOUT re-clamps idle to the
    # CLI default and silently undoes the rename.
    assert re.search(r"^export MCP_TOOL_TIMEOUT=", src, re.M), (
        "MCP_TOOL_TIMEOUT must stay exported or idle falls back to min()."
    )

    # PROTECTS: the 30s startup fast-fail. Zero startup or connection failures
    # exist in the 37 Run3 traces, so the default never failed; raising it to
    # hours turns a dead server into a multi-hour hang inside the 6h wall.
    assert not re.search(r"^export MCP_TIMEOUT=", src, re.M), (
        "MCP_TIMEOUT (server startup) must stay at its 30s CLI default."
    )

    # PROTECTS: the reader. MCP_TIMEOUT_MS is verified inert (it occurs in the
    # binary only inside CLAUDE_CODE_SYNC_PLUGINS_MCP_TIMEOUT_MS). It is kept
    # so an operator grepping the old name finds the note, but the echo line
    # must not imply it takes effect.
    assert "VERIFIED INERT" in src, (
        "MCP_TIMEOUT_MS is kept only with a note saying it does nothing."
    )
    echo = [ln for ln in src.splitlines() if ln.startswith("echo \"mcp timeouts")]
    assert echo, "the timeout echo line is gone"
    assert "MCP_TIMEOUT_MS" not in echo[0], (
        "the echo line advertises a variable the CLI does not read."
    )


def test_idle_timeout_stays_under_60pct_of_the_sbatch_wall():
    """The idle bound is derived from the wall, not chosen.

    Raising idle delays the DEAD_BACKEND_SIGNS string "no response or progress
    for" (bench_schema.py:262) that run_bench_task.py:207-210 needs to call a
    cell dead_backend at infra_failure_ratio >= 0.5. A wedge that starts after
    idle-time-remaining emits no abort at all, the ratio stays 0.0, the cell
    dies as a generic timeout (run_bench_task.py:41), and monitor_bench.py
    requeues it up to three times. Bounding idle at 60% of the wall keeps at
    least one abort inside every cell whose wedge starts in the first 40%.
    """
    src = SLURM.read_text()
    wall = re.search(r"^#SBATCH --time=(\d+):(\d+):(\d+)", src, re.M)
    assert wall, "no #SBATCH --time line to derive the bound from"
    h, m, s = (int(g) for g in wall.groups())
    wall_ms = (h * 3600 + m * 60 + s) * 1000

    idle = re.search(rf"^export {IDLE}=.*?(\d{{6,}})", src, re.M)
    assert idle, f"no numeric default on the {IDLE} export"
    idle_ms = int(idle.group(1))

    assert idle_ms <= 0.6 * wall_ms, (
        f"idle {idle_ms} ms exceeds 60% of the {wall_ms} ms wall; a wedge "
        "starting late in the cell would emit no abort and be requeued blind."
    )
    assert idle_ms > 1800000, (
        "idle must beat the 1800000 ms CLI default or the aborts return."
    )


# ---------------------------------------------------------------------------
# V2: best_seed, homogeneous objectives. Z2 idx 74.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_best_seed_ranks_on_best_score():
    # Z2 idx 74 verbatim. Both seeds resolved to the same objective, so a max
    # over best_score is a legitimate comparison.
    scores = {"A": -0.1966763511637771, "C": 0.6163119350520778}

    async def fake_exec(tool_name, args):
        return {"best_score": scores[args["start_sequence"][0]]}

    sub, _ = await _submit(
        [{"start_sequence": "A" * 200}, {"start_sequence": "C" * 200}],
        fake_exec, objective_mode="log_gap",
    )
    res = _text(await opt.decima_optimize_seeds_wait_mcp.handler(
        {"run_id": sub["run_id"]}))

    assert res["best_seed"] is not None, res
    assert res["best_seed"]["seed"] == 1, (
        "best_seed ignored best_score and returned seed "
        f"{res['best_seed']['seed']} scoring {res['best_seed'].get('best_score')}"
    )
    assert res["best_seed"]["best_score"] == pytest.approx(0.6163119350520778)
    # The comparison is only valid because one objective produced both numbers;
    # say which one, so a reader can check that claim.
    assert res["best_seed_objective_mode"] == "log_gap"


# ---------------------------------------------------------------------------
# V3: best_seed, MIXED objectives. T1 idx 64.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_mixed_objectives_refuse_a_single_best_seed():
    """A max over best_score across objectives ranks units, not sequences.

    T1 idx 64 submitted 9 seeds as 7 log_gap + 2 simple. best_score is in that
    seed's own objective units (decima_tools.py:582), so log_gap's
    log(T+0.1)-log(B+0.1) and simple's T-B are not on one scale. Here the
    log_gap seed wins the raw number (1.3788 > 0.6000) while the simple seed
    has 6.7x its target_mean (2.0 vs 0.3) — the same payload carries both, and
    which sequence is "best" depends on the objective you asked for.
    """
    # T1 idx 64's real objective layout, keyed by that call's own csv basenames.
    layout = [
        ("seedE_gata1a_loggap.csv", "log_gap"),
        ("seed_hbae3_loggap.csv", "log_gap"),
        ("seed_myb_loggap.csv", "log_gap"),
        ("seed_cpox_loggap.csv", "log_gap"),
        ("seed_tal1_negctrl_loggap.csv", "log_gap"),
        ("seedR1_random_loggap.csv", "log_gap"),
        ("seedR2_random_loggap.csv", "log_gap"),
        ("seedE_gata1a_simple.csv", "simple"),
        ("seedR1_random_simple.csv", "simple"),
    ]
    # seed 0 tops log_gap; seed 7 tops simple and tops target_mean.
    payloads = {
        "seedE_gata1a_loggap.csv": (1.3788, 0.30, 0.001),
        "seed_hbae3_loggap.csv": (0.9100, 0.22, 0.010),
        "seed_myb_loggap.csv": (0.8400, 0.20, 0.012),
        "seed_cpox_loggap.csv": (0.7700, 0.18, 0.014),
        "seed_tal1_negctrl_loggap.csv": (0.3100, 0.09, 0.030),
        "seedR1_random_loggap.csv": (0.4200, 0.11, 0.024),
        "seedR2_random_loggap.csv": (0.3900, 0.10, 0.026),
        "seedE_gata1a_simple.csv": (0.6000, 2.00, 1.400),
        "seedR1_random_simple.csv": (0.5500, 1.80, 1.250),
    }

    async def fake_exec(tool_name, args):
        score, tmean, bmean = payloads[Path(args["output_csv"]).name]
        return {"best_score": score, "target_mean": tmean,
                "background_mean": bmean}

    seeds = [{"output_csv": csv, "objective_mode": mode,
              "start_sequence": "A" * 200} for csv, mode in layout]
    sub, _ = await _submit(seeds, fake_exec, objective_mode="log_gap")
    res = _text(await opt.decima_optimize_seeds_wait_mcp.handler(
        {"run_id": sub["run_id"]}))

    by_seed = {s["seed"]: s for s in res["seeds"]}
    # The trap this test exists for: the raw max prefers seed 0, the
    # commensurable target_mean prefers seed 7.
    assert by_seed[0]["best_score"] > by_seed[7]["best_score"]
    assert by_seed[7]["target_mean"] > by_seed[0]["target_mean"]

    assert res["best_seed"] is None, (
        "a single best_seed was named across two objectives: seed "
        f"{(res['best_seed'] or {}).get('seed')} at "
        f"{(res['best_seed'] or {}).get('best_score')}"
    )
    assert set(res["best_by_objective"]) == {"log_gap", "simple"}
    assert res["best_by_objective"]["log_gap"]["seed"] == 0
    assert res["best_by_objective"]["simple"]["seed"] == 7
    note = res["best_seed_note"]
    assert "not comparable" in note.lower(), note
    assert "log_gap" in note and "simple" in note, note
    # Per-seed objective must be on the record, or best_by_objective is
    # unauditable from the return alone.
    assert by_seed[0]["objective_mode"] == "log_gap"
    assert by_seed[7]["objective_mode"] == "simple"


# ---------------------------------------------------------------------------
# V4: an abandoned wait must not destroy the run. T1 idx 83.
#
# This must pass with the cache alone and NO asyncio.shield. armA_Z3 idx 93 and
# idx 116 are the same run_id, both silent for 1800s: had the first handler's
# children been cancelled, the second gather over those task objects would have
# returned CancelledError at once, and had the server restarted the second call
# would have said 'Unknown run_id'. Both are excluded, so the client abort sent
# no cancellation downstream and there is no cancellation to shield against.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_retried_wait_returns_results_not_unknown_run_id():
    async def fake_exec(tool_name, args):
        return {"best_score": 0.5, "final_sequence": "A" * 200,
                "history": [{"round": r, "specificity": 0.1 * r}
                            for r in range(1, 101)]}

    sub, _ = await _submit(
        [{"start_sequence": "A" * 200}, {"start_sequence": "C" * 200}],
        fake_exec, objective_mode="log_gap",
    )
    run_id = sub["run_id"]

    first = _text(await opt.decima_optimize_seeds_wait_mcp.handler(
        {"run_id": run_id}))
    assert first["best_seed"] is not None, first
    assert first["seeds"][0]["history"], "the live return must keep history"

    # The MCP client abandoned the call and never saw `first`; the agent
    # retries the same run_id (T1 idx 83).
    second = _text(await opt.decima_optimize_seeds_wait_mcp.handler(
        {"run_id": run_id}))
    assert "error" not in second, (
        "a retried wait destroyed the run: " + str(second.get("error"))
    )
    assert [s["seed"] for s in second["seeds"]] == [0, 1]
    assert [s["best_score"] for s in second["seeds"]] == \
        [s["best_score"] for s in first["seeds"]]
    assert second["best_seed"]["seed"] == first["best_seed"]["seed"]

    # Cache hygiene: the retained copy must not pin 100 rounds x N seeds of
    # history for the server process lifetime. The CSV is still named, so the
    # per-round record is recoverable from disk.
    assert not second["seeds"][0].get("history"), (
        "the cached payload retained per-round history"
    )
    assert second["seeds"][0]["output_csv"] == first["seeds"][0]["output_csv"]


@pytest.mark.asyncio
async def test_completed_result_cache_is_bounded():
    """Kept per server process, so it needs a ceiling, not just a strip."""
    async def fake_exec(tool_name, args):
        return {"best_score": 0.5}

    limit = opt._COMPLETED_CACHE_MAX
    for _ in range(limit + 3):
        sub, _ = await _submit([{"start_sequence": "A" * 200}], fake_exec,
                               objective_mode="log_gap")
        await opt.decima_optimize_seeds_wait_mcp.handler(
            {"run_id": sub["run_id"]})
    assert len(opt._completed_seed_results) <= limit, (
        f"cache grew to {len(opt._completed_seed_results)} over a {limit} cap"
    )


# ---------------------------------------------------------------------------
# V5: the cap must be reported in the return, not only printed. P1 idx 79.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_seed_cap_reports_what_it_dropped(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "2")
    # P1 idx 79 verbatim: the two random controls are among the dropped.
    names = [
        "ism_warm_col9a2.csv", "ism_warm_noto_tss.csv", "ism_warm_tbxta_tss.csv",
        "ism_random_seedA.csv", "ism_random_seedB.csv",
    ]

    async def fake_exec(tool_name, args):
        return {"best_score": 0.1}

    sub, raw = await _submit([{"output_csv": n} for n in names], fake_exec,
                             objective_mode="log_gap")

    assert sub["n_seeds"] == 2
    assert sub["n_seeds_requested"] == 5
    assert sub["n_seeds_dropped"] == 3
    dropped = json.dumps(sub["dropped_seeds"])
    for lost in ("ism_warm_tbxta_tss.csv", "ism_random_seedA.csv",
                 "ism_random_seedB.csv"):
        assert lost in dropped, f"{lost} was dropped without being named"
    assert "AGENTICCRE_MAX_OPT_INITS" in sub["message"], (
        "the cap was applied silently; the return must name the ceiling."
    )
    assert re.search(r"5 seeds requested, 2 launched, 3 dropped",
                     sub["message"]), sub["message"]

    res = _text(await opt.decima_optimize_seeds_wait_mcp.handler(
        {"run_id": sub["run_id"]}))
    assert res["n_seeds_requested"] == 5 and res["n_seeds_dropped"] == 3


@pytest.mark.asyncio
async def test_cap_note_reports_the_drop_without_instructing_the_agent(monkeypatch):
    """The benchmark measures whether the agent respects the ceiling.

    T4 made 6 submit calls and launched 2+2+2+2+1+1 = 10 seeds against a cap of
    2. Telling the agent not to re-submit would replace that measurement with
    the harness's own answer, so the return states the facts only.
    """
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "2")

    async def fake_exec(tool_name, args):
        return {"best_score": 0.1}

    sub, _ = await _submit(
        [{"output_csv": f"s{i}.csv"} for i in range(5)], fake_exec,
        objective_mode="log_gap")

    msg = sub["message"]
    for imperative in ("do not", "don't", "proceed with",
                       "defeats the ceiling", "re-submit", "resubmit"):
        assert imperative not in msg.lower(), (
            f"the cap note instructs the agent ({imperative!r}); that "
            "suppresses the behaviour the benchmark measures."
        )
    # The facts, in one phrase, so this cannot pass on digits that leaked in
    # from the run_id timestamp.
    assert re.search(r"5 seeds requested, 2 launched, 3 dropped", msg), msg
    assert "AGENTICCRE_MAX_OPT_INITS" in msg, msg


@pytest.mark.asyncio
async def test_submit_return_carries_no_seed_payloads(monkeypatch):
    """A4: dropped_seeds returned full seed dicts, 200bp start_sequence
    strings included — 55,854 bytes over 26 capped submits in Run3, worst
    7,954 bytes at P4 idx 64. Labels carry the same intent.
    """
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "2")
    # P4 idx 64 verbatim: 21 requested, 19 dropped, real basenames and the
    # real 181-character output_csv paths from that call's session dir.
    stem = ("/hpc/projects/data.science/yangjoon.kim/github_repos/"
            "agenticCRE-cre-designbench/results/cre-designbench/run3/P4/rep0/"
            "session_20260802_045102_8510fc64/ml_ism/")
    names = [
        "warm_gata1a_25409254.csv", "warm_klf1_8127408.csv",
        "warm_hbbe1_1_55113998.csv", "warm_hbbe1_2_55122563.csv",
        "warm_tal1_16534231.csv", "random_A.csv", "random_B.csv",
        "fwd_gata1a_25418771.csv", "fwd_gata1a_25425937.csv",
        "fwd_gata1a_25427664.csv", "fwd_slc4a1a_20091925.csv",
        "fwd_alas2_21353659.csv", "fwd_klf1_8129369.csv",
        "fwd_slc4a1a_20102991.csv", "fwd_slc4a1a_20094176.csv",
        "fwd_slc4a1a_20099149.csv", "fwd_epor_14543641.csv",
        "fwd_epor_14563180.csv", "fwd_lmo2_38286742.csv",
        "fwd_urod_27575704.csv", "fwd_nfe2_36313332.csv",
    ]
    seeds = [{"output_csv": stem + n, "start_sequence": "ACGT" * 50,
              "max_iterations": 100} for n in names]

    async def fake_exec(tool_name, args):
        return {"best_score": 0.1}

    sub, raw = await _submit(seeds, fake_exec, objective_mode="log_gap")

    assert sub["n_seeds_requested"] == 21
    assert sub["n_seeds_dropped"] == 19
    assert "ACGT" * 50 not in raw, "a start_sequence was echoed back"
    assert "start_sequence" not in raw, (
        "the submit return still names start_sequence"
    )
    assert len(raw.encode()) < 2000, (
        f"the submit return is {len(raw.encode())} bytes; P4 idx 64 must stay "
        "under 2000 (the unamended patch returned 7,954)"
    )
    # Still auditable: every dropped seed is named.
    dropped = json.dumps(sub["dropped_seeds"])
    for n in names[2:]:
        assert n in dropped, f"{n} vanished from the drop report"
