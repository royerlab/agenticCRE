"""An API-level refusal filed as a schema violation, and a prior attempt
quarantined in a way that must not disturb the cell's state files.

Two halves, four checks.

CLASSIFICATION. A refused cell's reply text was, verbatim,
``API Error: Opus 4.8 can't help with this. ... /legal/aup ... Request ID:``.
It is 165 bytes, so ``run_bench_task``'s empty-output guard did not fire; it
carries no §2 object, so the schema guard labelled the cell ``schema_invalid``.
``schema_invalid`` is a member of ``monitor_bench.TRANSIENT``, so the cell was
requeued: five session directories, five distinct request ids, one
byte-identical refusal body, 0 tool calls and 1 turn each.

WHICH SET DECIDES. ``run_bench_task.TRANSIENT`` has no readers anywhere in the
repo; ``monitor_bench.TRANSIENT`` is the only live gate. So an assertion on
``run_bench_task.TRANSIENT`` guards nothing and passes with or without the fix.
Check 2 drives the real ``monitor_bench`` split instead.

QUARANTINE. A re-run used to add its session directory beside the discarded
attempt's, so one cell kept an old ``ml_prediction_report.json`` denying a
track next to a later reply that cited it. Moving a prior attempt out is the
fix, but the state files are what the monitor reads: ``monitor_bench.scan_cells``
derives a cell's state from ``DONE`` / ``FAILED`` / ``run_meta.json`` at the
cell top level, and an empty cell reads ``stalled``, which ``monitor_bench``
requeues through its ``or c["state"] == "stalled"`` arm without ever consulting
``failure_class``. Checks 3 and 4 pin that contract, each with a mutation that
turns it red.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = REPO_ROOT / "scripts" / "cre-designbench"

# The verbatim reply text of the refused cell (165 bytes, no trailing newline).
REFUSAL_TEXT = (
    "API Error: Opus 4.8 can't help with this. Start a new session to "
    "continue.\n\nLearn more: https://www.anthropic.com/legal/aup\n\n"
    "Request ID: req_011CdfH3ctk3Er45XG93RB9V"
)


def _load(name: str):
    """Import a cre-designbench script by path (it is not an installed package).

    ``run_cell`` does ``import bench_schema as bs`` lazily, so BENCH_DIR has to
    be importable too.
    """
    if str(BENCH_DIR) not in sys.path:
        sys.path.insert(0, str(BENCH_DIR))
    spec = importlib.util.spec_from_file_location(name, BENCH_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rbt():
    return _load("run_bench_task")


@pytest.fixture(scope="module")
def mb():
    return _load("monitor_bench")


@pytest.fixture(scope="module")
def cr():
    return _load("cost_report")


def test_the_refusal_fixture_is_the_byte_length_it_claims():
    """The fixture is a literal, so pin what it claims about itself."""
    assert len(REFUSAL_TEXT.encode()) == 165


# ==========================================================================
# CHECK 0 — the needles must fire, and must not fire on everything.
# A zero from a broken pattern is indistinguishable from a zero on clean data.
# ==========================================================================

def test_every_refusal_needle_matches_something_and_not_everything(rbt):
    """Each needle must be able to fire on its own, and none may fire on a
    plain answer. Without this a typo in one needle is invisible: the other
    needle still carries the test above, and the dead one silently stops
    guarding."""
    assert rbt.REFUSAL_NEEDLES, "the needle list must not be empty"
    plain = "## PLAN\nI designed three candidates.\n"
    for needle in rbt.REFUSAL_NEEDLES:
        fires = rbt.API_ERROR_PREFIX + " " + needle + " ..."
        assert rbt.classify_final_text(fires) == "api_refusal", (
            f"needle {needle!r} matches nothing — it has stopped guarding")
        assert needle not in plain.lower(), (
            f"needle {needle!r} matches an ordinary answer")
    assert rbt.classify_final_text(plain) is None


def test_an_api_error_that_is_not_a_refusal_is_a_separate_class(rbt):
    """The fallback must not be the informative label: an API error with no
    refusal needle is 'api_error', never 'api_refusal'."""
    text = rbt.API_ERROR_PREFIX + " internal_server_error. Request ID: req_42"
    assert rbt.classify_final_text(text) == "api_error"


# ==========================================================================
# CHECK 1 — the refusal is classified as an API refusal, on the real code path.
# ==========================================================================

class _FakeResult:
    """Stand-in for DesignResult: a refused run made no tool calls."""
    tool_calls: list = []
    reasoning_trace: list = []
    metadata = {"num_turns": 1, "total_cost_usd": 0.270507}

    def to_dict(self):
        return {"tool_calls": [], "metadata": self.metadata}


def _install_fake_agent(monkeypatch, final_text):
    """Put a fake ``agenticcre.agent`` in sys.modules — run_cell imports it
    lazily, so no GPU, no network and no real SDK are involved."""
    import types

    class FakeAgent:
        def __init__(self, **kw):
            self.final_text = ""
            self._stderr_lines = []

        async def run_once(self, prompt):
            self.final_text = final_text
            return _FakeResult()

    pkg = types.ModuleType("agenticcre")
    sub = types.ModuleType("agenticcre.agent")
    sub.AgenticCREAgent = FakeAgent
    pkg.agent = sub
    monkeypatch.setitem(sys.modules, "agenticcre", pkg)
    monkeypatch.setitem(sys.modules, "agenticcre.agent", sub)


def _run_cell(rbt, tmp_path, final_text, monkeypatch, task_id="Z5"):
    import asyncio
    _load("bench_schema")
    _install_fake_agent(monkeypatch, final_text)
    task = {"id": task_id, "prompt": "design a floor-plate enhancer",
            "tier": "Z-prior", "organism": "zebrafish"}
    cell = tmp_path / task_id / "rep0"
    meta = asyncio.run(rbt.run_cell(task, 0, cell, "claude-opus-4-8", 60,
                                    out_root=tmp_path))
    return meta, cell


def test_run_cell_files_a_refusal_as_api_refusal(rbt, tmp_path, monkeypatch):
    meta, cell = _run_cell(rbt, tmp_path, REFUSAL_TEXT, monkeypatch)
    assert meta["status"] == "error"
    assert meta["failure_class"] == "api_refusal"
    # The reviewer-facing labels must name the API refusal, not the schema.
    assert "can't help with this" in meta["error"]
    assert "schema invalid" not in meta["error"]
    assert (cell / "FAILED").read_text().startswith("api_refusal")
    assert json.loads((cell / "trace.json").read_text())["status"] == "error"


def test_refusal_text_classifies_as_api_refusal(rbt):
    assert rbt.classify_final_text(REFUSAL_TEXT) == "api_refusal"


def test_a_real_answer_is_not_classified_as_a_failure(rbt):
    answer = ('## PLAN\nHere is the design.\n```json\n'
              '{"feasibility_verdict": "feasible"}\n```\n'
              'One prediction call returned "API Error: overloaded"; I retried.')
    assert rbt.classify_final_text(answer) is None
    assert rbt.classify_final_text("") is None


def test_a_recovered_api_error_quoted_first_is_not_discarded(rbt, tmp_path,
                                                             monkeypatch):
    """An API-level guard that ignores the §2 object would throw this away."""
    text = ('API Error: overloaded_error on the first prediction call; I '
            'retried and it succeeded.\n\n```json\n'
            '{"feasibility_verdict": "feasible", "designs": []}\n```')
    meta, _ = _run_cell(rbt, tmp_path, text, monkeypatch, task_id="Q1")
    assert meta.get("failure_class") not in ("api_refusal", "api_error")


# ==========================================================================
# CHECK 2 — the requeue guard, on the set that actually decides.
# ==========================================================================

def _monitor_split(mb, out: Path, task_id: str, tmp_path: Path):
    """Run the real monitor (scan_cells + the real retryable/permanent split)
    and report which bucket the cell landed in.

    ``monitor_bench.main`` is the only place the split exists, so it is called
    rather than reimplemented. No ``--array-job-id`` (so squeue is never
    consulted) and no ``--requeue`` (so sbatch is never called).
    """
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"id": task_id, "prompt": "p",
                                 "tier": "Z-prior"}) + "\n")
    md = tmp_path / f"report_{task_id}.md"
    mb.main(["--out", str(out), "--tasks", str(tasks), "--reps", "1",
             "--markdown", str(md)])
    text = md.read_text()

    def section(heading):
        if heading not in text:
            return ""
        return text.split(heading, 1)[1].split("\n## ", 1)[0]

    return (section("## Needs a human"), section("## Auto-requeue candidates"))


def _seed_failed_cell(out: Path, task_id: str, failure_class: str,
                      attempts: int = 1) -> Path:
    cell = out / task_id / "rep0"
    cell.mkdir(parents=True, exist_ok=True)
    (cell / "attempts").write_text(str(attempts))
    (cell / "FAILED").write_text(f"{failure_class}: whatever\n")
    (cell / "run_meta.json").write_text(json.dumps(
        {"task_id": task_id, "rep": 0, "status": "error",
         "failure_class": failure_class, "total_cost_usd": 0.27,
         "wall_seconds": 14.8, "num_turns": 1, "error": "..."}))
    return cell


def test_api_refusal_is_permanent_and_schema_invalid_is_retryable(mb, tmp_path):
    """The whole payoff of the classification fix, measured on the live gate.

    A refusal is deterministic, so a requeue only re-buys it. Under the old
    label the same cell is auto-requeued.
    """
    out = tmp_path / "out"
    _seed_failed_cell(out, "Z5", "api_refusal")
    permanent, retryable = _monitor_split(mb, out, "Z5", tmp_path)
    assert "`Z5`" in permanent
    assert "Z5" not in retryable

    out2 = tmp_path / "out2"
    _seed_failed_cell(out2, "Z5old", "schema_invalid")
    permanent2, retryable2 = _monitor_split(mb, out2, "Z5old", tmp_path)
    assert "Z5old" in retryable2
    assert "`Z5old`" not in permanent2


def test_the_permanent_verdict_is_sensitive_to_transient_membership(
        mb, tmp_path, monkeypatch):
    """Proof that the check above has teeth: put ``api_refusal`` into the live
    TRANSIENT set and the cell is requeued again."""
    out = tmp_path / "out"
    _seed_failed_cell(out, "Z5", "api_refusal")
    monkeypatch.setattr(mb, "TRANSIENT", mb.TRANSIENT | {"api_refusal"})
    permanent, retryable = _monitor_split(mb, out, "Z5", tmp_path)
    assert "Z5" in retryable
    assert "`Z5`" not in permanent


def test_run_bench_task_transient_has_no_code_readers(rbt):
    """Documents why check 2 does not assert on ``run_bench_task.TRANSIENT``.

    Only ``monitor_bench.TRANSIENT`` decides a requeue. If this test ever
    fails, ``run_bench_task.TRANSIENT`` became live and needs its own guard.
    Comment lines are excluded: monitor_bench.py still carries a "Kept in sync
    with run_bench_task.TRANSIENT" comment, and the two sets are already out of
    sync on ``empty_output``. That comment is in a file this change does not
    own; it is handed on as a residual.
    """
    hits = subprocess.run(
        ["grep", "-rn", "--include=*.py", "--include=*.slurm", "--include=*.sh",
         "TRANSIENT", str(REPO_ROOT / "scripts"), str(REPO_ROOT / "src")],
        capture_output=True, text=True).stdout.splitlines()
    readers = []
    for h in hits:
        src = h.split(":", 2)[-1].lstrip()
        if src.startswith("#"):
            continue
        if "run_bench_task.TRANSIENT" in src or "rbt.TRANSIENT" in src:
            readers.append(h)
    assert readers == []
    # The two sets ARE out of sync, so "absent from both" is never a guarantee.
    monitor = _load("monitor_bench")
    assert "empty_output" in monitor.TRANSIENT
    assert "empty_output" not in rbt.TRANSIENT


# ==========================================================================
# CHECK 3 — sentinel invariance.
# ==========================================================================

def _state_pair(mb, out: Path, task_id: str):
    tasks = [{"id": task_id, "prompt": "p"}]
    cell = mb.scan_cells(out, tasks, 1)[0]
    return cell["state"], cell.get("failure_class")


def _seed_stale_session(cell: Path, name="session_20260802_053302_64baaae5",
                        duration=11.0):
    d = cell / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "ml_prediction_report.json").write_text(
        '{"note": "Borzoi-mouse has NO hepatocyte-resolved track"}')
    (d / "observation_log.jsonl").write_text(json.dumps(
        {"tool": "mammalian_predict", "agent_role": "biologist",
         "duration_s": duration}) + "\n")
    return d


def test_quarantine_leaves_every_state_file_at_the_cell_top_level(
        rbt, mb, tmp_path):
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "X5", "api_refusal")
    (cell / "DONE").write_text("120.0s\n")
    (cell / "final_text.txt").write_text("a discarded attempt's reply")
    (cell / "trace.json").write_text('{"status": "error"}')
    stale = _seed_stale_session(cell)

    before = _state_pair(mb, out, "X5")
    dest = rbt.quarantine_prior_attempt(cell, out, "X5", 0)

    assert dest is not None and dest.is_dir()
    assert set(rbt.CELL_STATE_FILES) == {"DONE", "FAILED", "run_meta.json",
                                         "attempts"}
    assert not set(rbt.CELL_STATE_FILES) & set(rbt.ATTEMPT_ARTIFACTS)
    for name in rbt.CELL_STATE_FILES:
        assert (cell / name).exists(), f"{name} must stay at the cell top level"
    assert not stale.exists(), "the stale session dir must leave the top level"
    assert not (cell / "final_text.txt").exists()
    # MOVE, never delete: the discarded attempt is the evidence.
    assert (dest / stale.name / "ml_prediction_report.json").exists()
    assert (dest / "final_text.txt").exists()
    # The destination is outside the cell subtree.
    assert cell not in dest.parents and dest != cell
    # The monitor sees exactly what it saw before.
    assert _state_pair(mb, out, "X5") == before
    # A clean cell is a no-op.
    assert rbt.quarantine_prior_attempt(out / "nope" / "rep0", out, "nope", 0) is None


def test_quarantine_keeps_a_failed_cell_permanent(rbt, mb, tmp_path):
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell)
    before = _state_pair(mb, out, "Z5")
    assert before == ("failed", "api_refusal")
    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    assert _state_pair(mb, out, "Z5") == ("failed", "api_refusal")


def test_moving_failed_would_flip_the_cell_to_stalled(rbt, mb, tmp_path,
                                                      monkeypatch):
    """Mutation proof for the test above: add FAILED to the moved set and the
    cell loses its sentinel. scan_cells then reads 'pending', main() turns a
    pending cell that is not queued into 'stalled', and the
    ``or c["state"] == "stalled"`` arm requeues it without ever consulting
    failure_class."""
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell)
    monkeypatch.setattr(rbt, "ATTEMPT_ARTIFACTS",
                        tuple(rbt.ATTEMPT_ARTIFACTS) + ("FAILED", "run_meta.json"))
    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    assert _state_pair(mb, out, "Z5") == ("pending", None)
    permanent, retryable = _monitor_split(mb, out, "Z5", tmp_path)
    assert "Z5" in retryable
    assert "`Z5`" not in permanent


def test_quarantine_leaves_a_done_cell_done_under_force(rbt, mb, tmp_path):
    """--force is invoked by a human on an already-graded cell. It must not
    trade a graded result for a failure."""
    out = tmp_path / "out"
    cell = out / "X5" / "rep0"
    cell.mkdir(parents=True)
    (cell / "DONE").write_text("8823.0s\n")
    (cell / "attempts").write_text("1")
    (cell / "run_meta.json").write_text(json.dumps(
        {"status": "ok", "failure_class": None}))
    (cell / "trace.json").write_text('{"status": "ok"}')
    _seed_stale_session(cell)

    rbt.quarantine_prior_attempt(cell, out, "X5", 0)
    assert (cell / "DONE").exists()
    assert _state_pair(mb, out, "X5")[0] == "done"


def test_run_cell_quarantines_a_prior_attempt_before_running(
        rbt, tmp_path, monkeypatch):
    cell = tmp_path / "Z5" / "rep0"
    cell.mkdir(parents=True)
    stale = _seed_stale_session(cell)
    (cell / "attempts").write_text("2")

    meta, _ = _run_cell(rbt, tmp_path, REFUSAL_TEXT, monkeypatch)

    assert not stale.exists()
    assert meta["superseded_prior_attempt"]
    dest = Path(meta["superseded_prior_attempt"])
    assert (dest / stale.name / "ml_prediction_report.json").exists()
    assert cell not in dest.parents
    # The monitor owns the counter; it must survive a re-run.
    assert (cell / "attempts").read_text() == "2"


# ==========================================================================
# CHECK 4 — the recursive consumers: watchdog.slurm's `find -name DONE/FAILED`
# and cost_report's per-cell rglob.
# ==========================================================================

def _find_count(root: Path, name: str) -> int:
    return len(list(root.rglob(name)))


def test_two_attempts_leave_one_sentinel_each(rbt, tmp_path):
    """watchdog.slurm counts DONE and FAILED with a recursive ``find`` over
    $OUT, and TERM_N >= TOTAL ends the watchdog loop for the whole batch. One
    cell must contribute one sentinel however often it is re-run."""
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell, "session_attempt1")

    # Attempt 2 quarantines attempt 1, then writes its own sentinel.
    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    (cell / "FAILED").write_text("api_refusal: again\n")

    assert _find_count(out, "FAILED") == 1
    assert _find_count(out, "DONE") == 0


def test_moving_sentinels_would_inflate_the_watchdog_count(rbt, tmp_path,
                                                           monkeypatch):
    """Mutation proof for the test above."""
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell, "session_attempt1")
    monkeypatch.setattr(rbt, "ATTEMPT_ARTIFACTS",
                        tuple(rbt.ATTEMPT_ARTIFACTS) + ("FAILED", "run_meta.json"))
    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    (cell / "FAILED").write_text("api_refusal: again\n")
    assert _find_count(out, "FAILED") == 2


def test_cost_report_sums_only_the_new_attempt(rbt, cr, tmp_path):
    """cost_report.py uses ``cell_dir.rglob('observation_log.jsonl')`` — a
    quarantine kept under the cell keeps billing a discarded attempt's wall
    time."""
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell, "session_attempt1", duration=11.0)

    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    _seed_stale_session(cell, "session_attempt2", duration=3.0)

    secs, roles = cr._durations_by_tool(cell)
    assert secs == {"mammalian_predict": 3.0}
    assert roles == {"biologist": 3.0}


def test_a_quarantine_inside_the_cell_would_double_count_wall_time(
        rbt, cr, tmp_path, monkeypatch):
    """Mutation proof for the test above: put the destination back under the
    cell, as the first patch did."""
    out = tmp_path / "out"
    cell = _seed_failed_cell(out, "Z5", "api_refusal")
    _seed_stale_session(cell, "session_attempt1", duration=11.0)

    monkeypatch.setattr(rbt, "superseded_dir_for",
                        lambda out_root, task_id, rep: cell / "superseded")
    rbt.quarantine_prior_attempt(cell, out, "Z5", 0)
    _seed_stale_session(cell, "session_attempt2", duration=3.0)

    secs, _ = cr._durations_by_tool(cell)
    assert secs == {"mammalian_predict": 14.0}
