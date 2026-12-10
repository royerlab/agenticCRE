"""Every log the wet-lab batch executes at ratio_epsilon 0 goes through the guard.

WHY THIS FILE EXISTS, AND WHY IT IS NOT tests/unit/test_background_positivity_guard.py.
That file pins what the guard DOES. This one pins WHERE IT IS: a guard that
covers three of four call sites is worse than none, because the fourth looks
protected. So the central test does not name the sites. It parses
``zebrafish_decima_tools.py``, walks the call graph from the two entry points
the batch uses, prunes the branches the batch's objective settings make dead,
and asserts that no raw log survives outside the guard helpers. A log added
tomorrow to any function on that path fails it without anyone editing this
file, and ``test_the_site_scan_can_actually_fail`` injects one to prove the
scan is not vacuous.

WHAT THE BATCH RUNS, which is what the scan is configured with:
multi-target soft-min over the four DanioCell bins ' 10-12' ' 14-21' ' 24-34'
' 36-46', ``objective_mode="log_gap"``, in-process ISM, the start-sequence
score, and the peak re-scoring pass. Every one of the 12 tasks resolves to at
least 3 target groups (counted from the batch's tasks.jsonl (not tracked):
3, 3, 7, 7, 7, 8, 8, 12, 15, 15, 17, 18), so ``use_multitarget`` is True for
all of them and the single-target branches are dead code for this batch.

WHY EPSILON 0 DOES NOT CHANGE THE ANSWER. An exact zero mean is unlikely, but
that was never the hazard: Decima heads are unconstrained reals, so a mean can
be NEGATIVE, and log of a negative is nan at 0.1 just as at 0. The epsilon was
never the protection. The guard is, and the remaining question is how often it
fires, which ``floor_fired_rounds`` on the result now counts.
"""

from __future__ import annotations

import ast
import pathlib
import warnings

import numpy as np
import pandas as pd
import pytest
import torch

from agenticcre.tools.zebrafish_decima_tools import (
    LOG_ARGUMENT_FLOOR,
    ZebrafishDecimaTools,
    _log_guarded,
)

SOURCE_PATH = pathlib.Path(
    __import__("agenticcre.tools.zebrafish_decima_tools", fromlist=["x"]).__file__
)

# ---------------------------------------------------------------------------
# The structural scan
# ---------------------------------------------------------------------------

# Any of these attributes or names, called, is a log.
LOG_FUNCS = frozenset({"log", "log2", "log10", "log1p", "logaddexp"})

# The three helpers that ARE the guard. A raw log inside one of them is the
# guarded log; a raw log anywhere else on the path is the defect.
GUARD_DEFS = frozenset({"_log_guarded", "_log_gap_guarded", "_ratio_guarded"})

# A division is only interesting when one side is a predicted quantity. These
# tokens are matched against the unparsed operands.
PREDICTION_TOKENS = ("mean", "background", "target", "pred", "activities", "gap")

# The two places the batch enters this module. `optimize_sequence` is the ISM
# run and carries the peak re-scoring pass inside it;
# `_compute_multitarget_objective` is entered directly a second time, by the
# start-sequence score in sdk/tools/decima_tools.py.
BATCH_ENTRY_POINTS = ("optimize_sequence", "_compute_multitarget_objective")

# What the batch sets. Anything absent is unknown, and an unknown condition
# keeps BOTH branches: the scan must never call a site unreachable because it
# could not work out the condition.
BATCH_SYMBOLS = {
    "use_multitarget": True,
    "use_temporal": False,
    "use_similarity_weighted": False,
    "use_min_gap": False,
    "use_hybrid_ratio": False,
    "use_two_phase": False,
    "use_bent_min_gap": False,
    "use_bent_mean_gap": False,
    "use_bent_offtarget_gap": False,
    "use_baseline_temporal": False,
    "use_temporal_log_gap": False,
    "use_log_gap": False,
    "use_target_only": False,
    "objective_mode": "log_gap",
}


def _truth(node, symbols):
    """Three-valued evaluation of a branch test: True, False or None."""
    if isinstance(node, ast.Constant):
        return bool(node.value)
    if isinstance(node, ast.Name):
        if node.id in symbols:
            return bool(symbols[node.id])
        return None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _truth(node.operand, symbols)
        return None if inner is None else (not inner)
    if isinstance(node, ast.BoolOp):
        vals = [_truth(v, symbols) for v in node.values]
        if isinstance(node.op, ast.And):
            if any(v is False for v in vals):
                return False
            return True if all(v is True for v in vals) else None
        if any(v is True for v in vals):
            return True
        return False if all(v is False for v in vals) else None
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, op, right = node.left, node.ops[0], node.comparators[0]
        if not (isinstance(left, ast.Name) and left.id in symbols):
            return None
        value = symbols[left.id]
        if isinstance(right, ast.Constant):
            if isinstance(op, ast.Eq):
                return value == right.value
            if isinstance(op, ast.NotEq):
                return value != right.value
            return None
        if isinstance(right, (ast.Tuple, ast.List, ast.Set)) and all(
            isinstance(e, ast.Constant) for e in right.elts
        ):
            members = [e.value for e in right.elts]
            if isinstance(op, ast.In):
                return value in members
            if isinstance(op, ast.NotIn):
                return value not in members
        return None
    return None


def _definitions(tree):
    """{bare name: FunctionDef} for module functions and class methods.

    `duplicates` counts only defs that share a SCOPE -- module top level, or
    the same class body. Those are the silent-shadowing case: Python keeps the
    last one and says nothing. Two defs of the same closure in two mutually
    exclusive branches of one function are not that, and `_bend` is defined
    three such times in `optimize_sequence`.
    """
    out = {}
    seen_in_scope = {}
    duplicates = []
    scopes = [("<module>", tree.body)]
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            scopes.append((node.name, node.body))
    for scope_name, body in scopes:
        for stmt in body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                key = (scope_name, stmt.name)
                if key in seen_in_scope:
                    duplicates.append(
                        (f"{scope_name}.{stmt.name}",
                         seen_in_scope[key], stmt.lineno)
                    )
                seen_in_scope[key] = stmt.lineno
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, node)
    return out, duplicates


def _callee(node):
    """The bare name a Call resolves to, when it resolves to one."""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        base = func.value
        if isinstance(base, ast.Name) and base.id in (
            "self", "cls", "ZebrafishDecimaTools"
        ):
            return func.attr
    return None


class _Scan:
    """Sites and call edges in the code a given symbol table keeps alive."""

    def __init__(self, symbols):
        self.symbols = symbols
        self.logs = []          # (function, lineno, source)
        self.divisions = []     # (function, lineno, source)
        self.means = []         # (function, lineno, source)
        self.calls = set()      # callee bare names
        self.functions = set()  # functions whose body was walked

    def run(self, definitions, entry_points):
        pending = list(entry_points)
        while pending:
            name = pending.pop()
            if name in self.functions or name not in definitions:
                continue
            self.functions.add(name)
            before = set(self.calls)
            self._walk_body(definitions[name].body, name)
            pending.extend(self.calls - before)
        return self

    def _walk_body(self, body, fn):
        for stmt in body:
            self._walk(stmt, fn)

    def _walk(self, node, fn):
        if isinstance(node, ast.If):
            verdict = _truth(node.test, self.symbols)
            self._walk(node.test, fn)
            if verdict is not False:
                self._walk_body(node.body, fn)
            if verdict is not True:
                self._walk_body(node.orelse, fn)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # A closure defined in live code: its body is live too. A closure
            # defined inside a pruned branch is never reached here at all.
            self._walk_body(node.body, fn)
            return
        self._record(node, fn)
        for field, value in ast.iter_fields(node):
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, ast.AST):
                        self._walk(item, fn)
            elif isinstance(value, ast.AST):
                self._walk(value, fn)

    def _record(self, node, fn):
        if isinstance(node, ast.Call):
            callee = _callee(node)
            if callee:
                self.calls.add(callee)
            func = node.func
            name = None
            if isinstance(func, ast.Attribute) and func.attr in LOG_FUNCS:
                name = ast.unparse(func)
            elif isinstance(func, ast.Name) and func.id in LOG_FUNCS:
                name = func.id
            if name is not None:
                self.logs.append((fn, node.lineno, ast.unparse(node)))
            if isinstance(func, ast.Attribute) and func.attr == "mean":
                self.means.append((fn, node.lineno, ast.unparse(node)))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            text = ast.unparse(node).lower()
            if any(tok in text for tok in PREDICTION_TOKENS):
                self.divisions.append((fn, node.lineno, ast.unparse(node)))


def _scan_source(text, symbols=None, entry_points=BATCH_ENTRY_POINTS):
    tree = ast.parse(text)
    definitions, duplicates = _definitions(tree)
    scan = _Scan(BATCH_SYMBOLS if symbols is None else symbols)
    scan.run(definitions, entry_points)
    scan.duplicates = duplicates
    return scan


@pytest.fixture(scope="module")
def source_text():
    return SOURCE_PATH.read_text()


@pytest.fixture(scope="module")
def batch_scan(source_text):
    return _scan_source(source_text)


def _outside_the_guard(sites):
    return [s for s in sites if s[0] not in GUARD_DEFS]


def _render(sites):
    return "\n".join(
        f"    {SOURCE_PATH}:{line}  in {fn}() -> {src}"
        for fn, line, src in sorted(sites, key=lambda s: s[1])
    )


# ---------------------------------------------------------------------------
# The central test
# ---------------------------------------------------------------------------

def test_no_raw_log_on_any_path_the_batch_reaches(batch_scan):
    """THE central assertion. Enumerated structurally, not by name."""
    offenders = _outside_the_guard(batch_scan.logs)
    assert offenders == [], (
        "a log on the batch's own scoring path does not go through "
        "_log_guarded. At ratio_epsilon 0 nothing else stops a non-positive "
        "argument, and Decima heads are unconstrained reals, so this is a nan "
        "or an infinity in the score:\n" + _render(offenders)
    )


def test_no_raw_division_on_a_predicted_quantity_on_that_path(batch_scan):
    offenders = _outside_the_guard(batch_scan.divisions)
    assert offenders == [], (
        "a division whose operand is a predicted quantity bypasses "
        "_ratio_guarded on the batch's path:\n" + _render(offenders)
    )


def test_the_site_scan_can_actually_fail(source_text):
    """A check that cannot fail is not evidence. Inject one and watch it fire.

    The mutation is placed by anchor text and the anchor is asserted unique
    first, so the test cannot pass because the mutation missed.
    """
    anchor = '            bg_mean = float(predictions[bg_idx].mean())'
    assert source_text.count(anchor) == 1, (
        "the mutation anchor moved; re-point it before trusting this test"
    )
    mutated = source_text.replace(
        anchor,
        "            _injected_unguarded = np.log(bg_mean_placeholder)\n" + anchor,
    )
    scan = _scan_source(mutated)
    offenders = _outside_the_guard(scan.logs)
    assert len(offenders) == 1, (
        "the scan did not see an unguarded np.log injected into "
        f"_compute_multitarget_objective; it reported {offenders!r}"
    )
    assert offenders[0][0] == "_compute_multitarget_objective"
    assert "np.log" in offenders[0][2]


def test_the_scan_reaches_the_functions_the_batch_actually_runs(batch_scan):
    """The clean result above means nothing if the walk reached nothing."""
    must_reach = {
        "optimize_sequence",              # in-process ISM
        "_compute_multitarget_objective",  # soft-min, and the start score
        "soft_min",                       # the aggregate
        "_log_gap_guarded",               # the guard the log_gap branch calls
        "_log_guarded",                   # where the one raw log lives
        "background_report",              # the peak re-scoring report
        "resolve_targets",                # stage/label resolution
        "predict_activity",               # the oracle call
    }
    missing = sorted(must_reach - batch_scan.functions)
    assert missing == [], f"the reachability walk never entered {missing}"
    assert batch_scan.logs, "the log detector found nothing anywhere: it is broken"


def test_the_scan_prunes_the_objectives_the_batch_does_not_use(batch_scan):
    """And it means nothing either if the walk reached EVERYTHING."""
    reached_lines = {line for _fn, line, _src in batch_scan.divisions}
    reached_lines |= {line for _fn, line, _src in batch_scan.logs}
    reached_lines |= {line for _fn, line, _src in batch_scan.means}
    hybrid = _scan_source(
        SOURCE_PATH.read_text(),
        symbols={**BATCH_SYMBOLS,
                 "use_multitarget": False,
                 "use_hybrid_ratio": True,
                 "objective_mode": "hybrid_ratio"},
    )
    hybrid_divs = {line for _fn, line, src in hybrid.divisions
                   if "weighted_bg" in src}
    assert hybrid_divs, (
        "the hybrid_ratio division was not found even with its own flag set; "
        "the branch evaluator is broken"
    )
    assert not (hybrid_divs & reached_lines), (
        "the batch scan reached the hybrid_ratio division, which "
        "objective_mode='log_gap' makes dead. The branch pruning is not "
        "working, so a clean scan proves nothing."
    )
    # The differentiable path is a different optimizer, not reachable from ISM.
    assert "_compute_gradient_objective" not in batch_scan.functions


def test_the_module_defines_no_function_twice(batch_scan):
    """Python takes the LAST definition silently, so a guarded function can be
    shadowed by an unguarded one with no error anywhere."""
    assert batch_scan.duplicates == [], (
        "duplicate definitions (name, first line, second line): "
        f"{batch_scan.duplicates}"
    )


# ---------------------------------------------------------------------------
# A well-conditioned term is the unguarded arithmetic, bit for bit
# ---------------------------------------------------------------------------

WELL_POSED = [1e-9, 1e-3, 0.2, 1.0, 1.5163474893680886, 42.0, 1e6]


@pytest.mark.parametrize("argument", WELL_POSED)
def test_a_well_conditioned_log_is_the_same_bits(argument):
    guarded, reason = _log_guarded(argument, "target")
    assert reason is None
    assert float(guarded).hex() == float(np.log(argument)).hex()


@pytest.mark.parametrize("beta", [1.0, 4.0, 12.0])
def test_soft_min_is_the_same_bits_as_the_logsumexp_it_replaced(beta):
    """soft_min now routes its log through the guard. Same bits, or the change
    silently moved every multi-target score."""
    values = np.array([1.6094379124341003, 0.9, 2.5, -0.4])
    v = np.asarray(values, dtype=float)
    z = -beta * v
    zmax = float(np.max(z))
    expected = float(-(zmax + float(np.log(np.sum(np.exp(z - zmax))))) / beta)
    assert ZebrafishDecimaTools.soft_min(values, beta=beta).hex() == expected.hex()


def test_soft_min_of_one_value_is_that_value():
    assert ZebrafishDecimaTools.soft_min(np.array([0.37]), beta=4.0) == 0.37


def test_the_softmin_log_argument_cannot_leave_its_domain():
    """The one raw log left on the path is inside _log_guarded. soft_min's
    logsumexp argument is sum(exp(z - max z)), which is >= 1 and <= K by
    construction, so the guard is the identity there -- including when one of
    the gaps is a floor value, which is finite and therefore ordinary."""
    floored = float(np.log(LOG_ARGUMENT_FLOOR)) - float(np.log(2.0))
    for beta in (1.0, 4.0, 40.0):
        for gaps in ([1.6, 1.6, 1.6, 1.6], [floored, 1.6, 2.0, 0.3],
                     [floored, floored, floored, floored]):
            v = np.asarray(gaps, dtype=float)
            z = -beta * v
            argument = float(np.sum(np.exp(z - float(np.max(z)))))
            assert 1.0 <= argument <= v.size
            _value, reason = _log_guarded(argument, "softmin_logsumexp")
            assert reason is None
            assert np.isfinite(ZebrafishDecimaTools.soft_min(v, beta=beta))


# ---------------------------------------------------------------------------
# A floored group participates in the soft-min; an infinity did not
# ---------------------------------------------------------------------------

FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
TARGET = "notochord"
REAL_BACKGROUND_HEADS = {" 10-12": 12, " 14-21": 73, " 24-34": 90, " 36-46": 95}
BETA = 4.0


def _panel(background_heads=None):
    heads = REAL_BACKGROUND_HEADS if background_heads is None else background_heads
    rows = []
    for stage in FOUR_BINS:
        rows.append((TARGET, stage))
        for i in range(heads[stage]):
            rows.append((f"offtarget_{i:03d}", stage))
    return pd.DataFrame(rows, columns=["identity.super", "stage.group"])


def _tools(task_df):
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = task_df
    d._load_model = lambda: None
    return d


def _predictions(df, background_level, target_multiple=5.0, target_override=None):
    stage = df["stage.group"].astype(str).str.strip()
    is_target = (df["identity.super"] == TARGET).values
    preds = np.zeros(len(df), dtype=float)
    for raw_bin, level in background_level.items():
        at = (stage == raw_bin.strip()).values
        preds[at] = level
        preds[at & is_target] = target_multiple * level
    for raw_bin, value in (target_override or {}).items():
        at = (stage == raw_bin.strip()).values
        preds[at & is_target] = value
    return preds


def _raw_soft_min(values, beta=BETA):
    """The aggregate WITHOUT the finiteness invariant -- the pre-guard code."""
    v = np.asarray(values, dtype=float)
    z = -beta * v
    zmax = float(np.max(z))
    return float(-(zmax + float(np.log(np.sum(np.exp(z - zmax))))) / beta)


def test_an_infinite_gap_leaves_the_aggregate_without_a_trace():
    """The behaviour the guard replaced, shown rather than asserted."""
    measured = [1.6, 0.9, 2.5]
    with_infinite = _raw_soft_min(measured + [float("inf")])
    without_it = _raw_soft_min(measured)
    assert with_infinite.hex() == without_it.hex(), (
        "if these ever differ, the vanishing this file documents is gone"
    )
    with pytest.raises(ValueError, match="non-finite"):
        ZebrafishDecimaTools.soft_min(
            np.array(measured + [float("inf")]), beta=BETA
        )


def test_a_floored_group_stays_in_the_soft_min_at_epsilon_zero():
    """Background mean exactly 0 at eps 0: +inf before, a finite floor now."""
    df = _panel()
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS)
    preds = _predictions(
        df, {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0},
        target_override={" 10-12": 3.0},
    )
    score, _t, _b, per_target = tools._compute_multitarget_objective(
        preds,
        resolution["target_groups"],
        resolution["background_indices"],
        objective_mode="log_gap",
        ratio_epsilon=0.0,
        softmin_beta=BETA,
        background_groups=resolution["background_groups"],
    )
    degenerate = [k for k, v in per_target.items() if not v["gap_defined"]]
    assert len(degenerate) == 1 and degenerate[0].endswith("10-12")
    entry = per_target[degenerate[0]]
    assert np.isfinite(entry["gap"]), "a floored gap must be a finite number"
    assert entry["background_degenerate"]["reason"] == "background_log_argument_zero"
    assert entry["n_background"] == REAL_BACKGROUND_HEADS[" 10-12"]
    assert np.isfinite(score)
    # It is IN the aggregate: the same call with that group removed is a
    # different number, which is not true of an infinity.
    gaps = [v["gap"] for v in per_target.values()]
    assert _raw_soft_min(gaps).hex() == score.hex()
    survivors = [v["gap"] for k, v in per_target.items() if k not in degenerate]
    assert _raw_soft_min(gaps + [float("inf")]).hex() == _raw_soft_min(gaps).hex()
    assert len(survivors) == 3


def test_a_floored_target_sets_the_score_instead_of_vanishing():
    """Target mean 0 at eps 0 is the case that must DOMINATE the soft-min."""
    df = _panel()
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS)
    preds = _predictions(
        df, {" 10-12": 1.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0},
        target_override={" 10-12": 0.0},
    )
    score, _t, _b, per_target = tools._compute_multitarget_objective(
        preds,
        resolution["target_groups"],
        resolution["background_indices"],
        objective_mode="log_gap",
        ratio_epsilon=0.0,
        softmin_beta=BETA,
        background_groups=resolution["background_groups"],
    )
    worst = min(v["gap"] for v in per_target.values())
    floored = [k for k, v in per_target.items() if not v["gap_defined"]]
    assert len(floored) == 1
    assert per_target[floored[0]]["gap"] == worst
    assert np.isfinite(score) and score < 0.0
    assert score == pytest.approx(worst, abs=1e-6)


def test_epsilon_zero_leaves_a_well_posed_four_bin_panel_exactly_log_of_ratio():
    """The PI's case: nothing degenerate, eps 0, four same-stage backgrounds."""
    df = _panel()
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS)
    preds = _predictions(
        df, {" 10-12": 0.3, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0},
        target_multiple=5.0,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        score, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            softmin_beta=BETA,
            background_groups=resolution["background_groups"],
        )
    assert all(v["gap_defined"] for v in per_target.values())
    for entry in per_target.values():
        assert entry["gap"] == pytest.approx(float(np.log(5.0)), abs=1e-12)
    # Every bin sits at exactly 5x its OWN same-stage background, so at eps 0
    # the four gaps are exactly log 5 although the four background levels are
    # 0.3 / 0.5 / 1.0 / 2.0. That equality is the point of the same-stage
    # background, and only eps 0 gives it: at eps 0.1 the same panel spreads
    # the four gaps apart. The soft-min of K equal values is that value minus
    # log(K)/beta, not the value itself.
    k = len(per_target)
    assert score == pytest.approx(
        float(np.log(5.0)) - float(np.log(k)) / BETA, abs=1e-9
    )
    spread_at_default_eps = []
    for entry in per_target.values():
        t = entry["target_mean"]
        b = entry["background_mean"]
        spread_at_default_eps.append(
            float(np.log(t + 0.1)) - float(np.log(b + 0.1))
        )
    measured_gaps = [entry["gap"] for entry in per_target.values()]
    assert max(measured_gaps) - min(measured_gaps) == pytest.approx(0.0, abs=1e-12)
    assert max(spread_at_default_eps) - min(spread_at_default_eps) > 0.1, (
        "at eps 0.1 the four equally specific bins must NOT be equal; if they "
        "are, this panel no longer shows what eps 0 buys. On this panel "
        "(background 0.3 / 0.5 / 1.0 / 2.0, target 5x each) the eps-0.1 "
        "spread is about 0.18 while the eps-0 spread is exactly 0."
    )


# ---------------------------------------------------------------------------
# The reason reaches the caller, on every hop this module owns
# ---------------------------------------------------------------------------

ELEMENT_LEN = 8


def _ism_tools(monkeypatch, predictions_for, background_heads=None):
    df = _panel(background_heads)
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.tss_offset = 0
    d.minimal_promoter_seq = ""
    d.task_df = df
    monkeypatch.setattr(d, "_load_model", lambda: None, raising=False)
    monkeypatch.setattr(
        d, "_place_sequence", lambda seq, *a, **kw: seq, raising=False
    )
    preds = predictions_for(df)
    monkeypatch.setattr(d, "predict_activity", lambda *a, **kw: preds, raising=False)
    return d


def test_a_discarded_guard_reason_is_warned_about_not_swallowed():
    """_compute_objective's six in-file callers and the start-sequence score in
    sdk/tools/decima_tools.py unpack a 3-tuple, so `guard` has nowhere to go."""
    preds = np.array([0.4, -0.9, -0.8, -1.0])
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    with pytest.warns(UserWarning, match="FINITE SUBSTITUTE"):
        score, _t, _b = ZebrafishDecimaTools._compute_objective(
            d, preds, np.array([0]), np.array([1, 2, 3]),
            objective_mode="log_gap", ratio_epsilon=0.0,
        )
    assert np.isfinite(score)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        clean, _t, _b, reason = ZebrafishDecimaTools._compute_objective(
            d, np.array([2.0, 0.5, 0.5, 0.5]), np.array([0]), np.array([1, 2, 3]),
            objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
        )
    assert reason is None
    assert clean.hex() == (float(np.log(2.0)) - float(np.log(0.5))).hex()


def test_the_multitarget_reason_lives_only_in_per_target():
    """The documented hole, pinned so it cannot be forgotten or overstated.

    `_compute_multitarget_objective` returns the reason in `per_target` and
    nowhere else. A caller that keeps element [0] -- the start-sequence score
    at sdk/tools/decima_tools.py:1318-1337 -- gets a floored number with no
    marker. That file is not this owner's; the hop has to be closed there.
    """
    df = _panel()
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS)
    preds = _predictions(
        df, {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0},
        target_override={" 10-12": 3.0},
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        returned = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            softmin_beta=BETA,
            background_groups=resolution["background_groups"],
        )
    score, target_mean, background_mean, per_target = returned
    assert any(not v["gap_defined"] for v in per_target.values())
    for value in (score, target_mean, background_mean):
        assert isinstance(value, float) and np.isfinite(value), (
            "the first three elements are plain finite floats, so a caller "
            "that keeps only one of them cannot tell a floored score from a "
            "measured one"
        )


def test_the_run_counts_how_often_the_floor_fired(monkeypatch):
    """The number the epsilon-0 decision turns on, on the result and per round."""
    def predictions_for(df):
        return _predictions(
            df, {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0},
            target_override={" 10-12": 3.0},
        )

    d = _ism_tools(monkeypatch, predictions_for)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        result = ZebrafishDecimaTools.optimize_sequence(
            d,
            start_sequence="A" * ELEMENT_LEN,
            target_celltype=TARGET,
            timepoint=FOUR_BINS,
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            max_iterations=2,
            verbose=False,
        )
    assert result["floor_fired_rounds"] == result["num_iterations"] > 0
    assert result["floor_fired_reasons"] == ["background_log_argument_zero"]
    history = result["history"]
    assert "score_guard" in history.columns
    assert (history["score_guard"] == "background_log_argument_zero").all()
    assert result["score_uses_degenerate_background"] is True
    assert result["background_degenerate"][0]["group"].endswith("10-12")


def test_a_clean_run_reports_zero_floor_firings_and_an_empty_column(monkeypatch):
    """The counter must be able to read zero, or it says nothing when it reads
    more than zero."""
    def predictions_for(df):
        return _predictions(
            df, {" 10-12": 0.3, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
        )

    d = _ism_tools(monkeypatch, predictions_for)
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = ZebrafishDecimaTools.optimize_sequence(
            d,
            start_sequence="A" * ELEMENT_LEN,
            target_celltype=TARGET,
            timepoint=FOUR_BINS,
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            max_iterations=2,
            verbose=False,
        )
    assert result["floor_fired_rounds"] == 0
    assert result["floor_fired_reasons"] == []
    assert (result["history"]["score_guard"] == "").all()
    assert result["score_uses_degenerate_background"] is False
    assert "background_degenerate" not in result


# ---------------------------------------------------------------------------
# The differentiable path: not reached by this batch, and what its guard costs
# ---------------------------------------------------------------------------

def test_the_torch_log_gap_is_finite_on_a_negative_mean_and_kills_its_gradient():
    """The batch does not run FastSeqProp, so this documents rather than gates.

    clamp_min keeps the loss finite, and it also makes d(loss)/d(target) EXACTLY
    zero while the target mean is below the floor: the term stops pushing, and
    only the background term still moves the logits.
    """
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    preds = torch.tensor([-0.30, 0.20, 0.10, 0.40], requires_grad=True)
    loss = ZebrafishDecimaTools._compute_gradient_objective(
        d, preds, np.array([0]), np.array([1, 2, 3]), "log_gap",
        ratio_epsilon=0.01,
    )
    assert torch.isfinite(loss), "a negative target mean must not make a nan loss"
    loss.backward()
    assert float(preds.grad[0]) == 0.0, (
        "the clamped target term must contribute no gradient; if it does, the "
        "floor is being differentiated through"
    )
    assert float(preds.grad[1]) != 0.0, "the background term must still move"

    healthy = torch.tensor([2.0, 0.20, 0.10, 0.40], requires_grad=True)
    healthy_loss = ZebrafishDecimaTools._compute_gradient_objective(
        d, healthy, np.array([0]), np.array([1, 2, 3]), "log_gap",
        ratio_epsilon=0.01,
    )
    expected = -(float(np.log(2.0 + 0.01))
                 - float(np.log((0.20 + 0.10 + 0.40) / 3 + 0.01)))
    assert float(healthy_loss.item()) == pytest.approx(expected, abs=1e-6)


def test_a_non_finite_prediction_still_raises_rather_than_being_floored():
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    preds = torch.tensor([float("nan"), 0.2, 0.1, 0.4])
    with pytest.raises(ValueError, match="non-finite prediction mean"):
        ZebrafishDecimaTools._compute_gradient_objective(
            d, preds, np.array([0]), np.array([1, 2, 3]), "log_gap",
        )
