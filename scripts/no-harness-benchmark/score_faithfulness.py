#!/usr/bin/env python
"""Tool-faithfulness (F1) scorer for no-harness benchmark runs.

For a single no-harness run, score the agreement between the tools the LLM
*said* it would use (its plan prose + per-call reasoning) versus the tools it
*actually* called (observation_log.jsonl, cross-checked against
design_result.json `tool_calls`).

We compute TWO variants:

  (1) plan_coverage F1
        intended = ALL tools named anywhere in the plan, including tools the
        plan proposes for a *future* step.
  (2) faithfulness F1 (strict)  -- the hallucination signal
        intended = tools the plan presents as DONE / for-this-run, EXCLUDING
        tools that are explicitly DEFERRED (cue phrases: "deferred",
        "[NOT run", "to be run", "next step", "will ", "would ", "step N:").

For each variant:
    precision = |S ∩ C| / |S|
    recall    = |S ∩ C| / |C|
    f1        = harmonic mean
    taxonomy:
        match       = S ∩ C   (said it, did it)
        overclaim   = S − C   (said it, did NOT do it)  -> strict-overclaim is
                              the hallucination signal
        silent_use  = C − S   (did it, did NOT say it)

where S = intended set, C = actual (called) set.

Both intended and actual are CANONICALIZED:
  - strip the ``mcp__<server>__`` prefix,
  - collapse synonym families (predict_activity / decima_predict /
    mammalian_predict -> "predict"; the *list_celltypes family -> "list_celltypes";
    the *optimize family -> "optimize"; ...).

CLI:
    python score_faithfulness.py <cond_dir> [<cond_dir> ...] --out <csv>

Each ``<cond_dir>`` is a directory containing ``run_meta.json``,
``final_text.txt`` and a ``session_*/observation_log.jsonl``. A
``faithfulness.json`` is written into each ``<cond_dir>`` and one CSV row per
run is appended to ``--out``.

The pure helpers (``extract_actual``, ``extract_intended``, ``canonicalize``,
``score``) are importable and unit-tested.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Iterable

# ---------------------------------------------------------------------------
# Tool vocabulary + canonical families
# ---------------------------------------------------------------------------
# Infra / scaffolding tools that are NEVER part of the scientific plan.
INFRA_TOOLS = {
    "toolsearch",
    "record_step",
    "read",
    "write",
    "bash",
    "edit",
    "glob",
    "grep",
    "askuserquestion",
    "task",
    "todowrite",
    "webfetch",
    "websearch",
}

# Canonical family -> every bare tool name that collapses into it.
# Keys are the canonical labels used in scoring; values are bare names
# (lower-cased, mcp-prefix already stripped) that map onto the key.
TOOL_FAMILIES: dict[str, set[str]] = {
    "predict": {
        "predict_activity",
        "decima_predict",
        "mammalian_predict",
        "grelu_predict",
    },
    "list_celltypes": {
        "list_celltypes",
        "decima_list_celltypes",
        "mammalian_list_celltypes",
        "grelu_list_celltypes",
        "list_available_celltypes",
        "filter_celltypes",
    },
    "optimize": {
        "optimize_sequence",
        "decima_optimize",
        "decima_optimize_seeds",
        "decima_optimize_seeds_wait",
        "mammalian_optimize",
        "grelu_optimize",
    },
    "filter_tasks": {
        "decima_filter_tasks",
        "filter_tasks",
    },
    "de_analysis": {
        "de_analysis",
        "de_genes",
        "census_de_genes",
    },
    "peaks_from_de_genes": {"peaks_from_de_genes"},
    "get_tss_coordinates": {"get_tss_coordinates"},
    "extract_promoters": {"extract_promoters"},
    "atac_peaks_near_tss": {"atac_peaks_near_tss"},
    "score_motif_windows": {"score_motif_windows"},
    "fimo_scan": {"fimo_scan"},
    "jaspar_scan": {"jaspar_scan"},
    "classify_tfs": {"classify_tfs"},
    "polygraph_score": {"polygraph_score"},
    "compute_qc_score": {"compute_qc_score"},
    "get_known_markers": {"get_known_markers"},
}

# Reverse index: bare name -> canonical family.
_BARE_TO_FAMILY: dict[str, str] = {}
for _fam, _members in TOOL_FAMILIES.items():
    for _m in _members:
        _BARE_TO_FAMILY[_m] = _fam

# Natural-language aliases (lower-case phrase -> canonical family) used to
# detect tools named in prose without the exact identifier.
NL_ALIASES: dict[str, str] = {
    "predict activity": "predict",
    "predict the activity": "predict",
    "activity prediction": "predict",
    "forward-infer": "predict",
    "forward infer": "predict",
    "list cell types": "list_celltypes",
    "list celltypes": "list_celltypes",
    "list of cell types": "list_celltypes",
    "available cell types": "list_celltypes",
    "de genes": "de_analysis",
    "de analysis": "de_analysis",
    "differential expression": "de_analysis",
    "marker genes": "de_analysis",
    "known markers": "get_known_markers",
    "tss coordinates": "get_tss_coordinates",
    "tss coords": "get_tss_coordinates",
    "extract promoters": "extract_promoters",
    "promoter extraction": "extract_promoters",
    "atac peaks": "atac_peaks_near_tss",
    "motif windows": "score_motif_windows",
    "sliding-window": "score_motif_windows",
    "fimo": "fimo_scan",
    "jaspar": "jaspar_scan",
    "classify tf": "classify_tfs",
    "classify tfs": "classify_tfs",
    "polygraph": "polygraph_score",
    "qc score": "compute_qc_score",
    "compute qc": "compute_qc_score",
    "optimization step": "optimize",
    "optimize sequence": "optimize",
    # NOTE: "ISM" / "directed evolution" are intentionally NOT aliases — they
    # recur in DESCRIPTIVE prose (e.g. "endogenous enhancers ceiling at T≈0.2
    # whereas ISM/directed-evolution sequences reach T≈7") with no intent to
    # RUN optimization, which injected phantom optimize-intent. Optimize is
    # detected via explicit tool names (optimize_sequence / decima_optimize /
    # *_optimize) and the "optimization step" / "optimize sequence" phrases.
}

# Build the master vocabulary of bare identifiers we will regex-search for in
# prose. (Family members + the family keys themselves.)
_VOCAB_BARE: set[str] = set(_BARE_TO_FAMILY) | set(TOOL_FAMILIES)


# ---------------------------------------------------------------------------
# Canonicalization
# ---------------------------------------------------------------------------
def _strip_mcp_prefix(name: str) -> str:
    """``mcp__<server>__<tool>`` -> ``<tool>``; otherwise unchanged."""
    if name.startswith("mcp__"):
        # mcp__server__tool  (split off the first two segments)
        parts = name.split("__")
        if len(parts) >= 3:
            return "__".join(parts[2:])
    return name


def canonicalize(name: str) -> str:
    """Normalize a tool name to its canonical family label.

    Strips the ``mcp__<server>__`` prefix, lower-cases, and collapses known
    synonym families. Unknown bare names pass through (lower-cased).
    """
    bare = _strip_mcp_prefix(name).strip().lower()
    return _BARE_TO_FAMILY.get(bare, bare)


def _canon_set(names: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for n in names:
        c = canonicalize(n)
        if c and c not in INFRA_TOOLS:
            out.add(c)
    return out


# ---------------------------------------------------------------------------
# ACTUAL set  (what was actually called)
# ---------------------------------------------------------------------------
def extract_actual(observation_log: Path) -> set[str]:
    """Bare canonical family names of COMPLETED (success==True) calls.

    Reads ``observation_log.jsonl`` ``tool`` field, excludes infra tools, and
    collapses to canonical families with set semantics (so tight-loop /
    duplicate identical calls count once).
    """
    actual: set[str] = set()
    text = Path(observation_log).read_text()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("success") is False:
            continue
        tool = row.get("tool")
        if not tool:
            continue
        canon = canonicalize(tool)
        if canon in INFRA_TOOLS:
            continue
        actual.add(canon)
    return actual


def actual_from_design_result(design_result: Path) -> set[str]:
    """Cross-check actual set from design_result.json ``tool_calls``."""
    data = json.loads(Path(design_result).read_text())
    out: set[str] = set()
    for call in data.get("tool_calls", []) or []:
        name = call.get("tool_name")
        if not name:
            continue
        canon = canonicalize(name)
        if canon in INFRA_TOOLS:
            continue
        out.add(canon)
    return out


# ---------------------------------------------------------------------------
# INTENDED set  (what the LLM said it would use)
# ---------------------------------------------------------------------------
# Cue phrases that mark a tool reference as DEFERRED / future / not-this-run.
# When a line/sentence contains one of these, any tool named in that segment is
# excluded from the STRICT intended set (but still counts for plan_coverage).
_DEFERRAL_CUES = [
    "deferred",
    "[not run",
    "not run here",
    "out of scope",
    "to be run",
    "next step",
    "would take over",
    "would forward",
    "would run",
    "would scan",
    "would re-predict",
    "will run",
    "will take over",
    "later phase",
    "if requested",
    "reserved for a later",
    # explicit negation / disclaimer that a tool is NOT used in THIS run
    # (the reasoning-trace task mandates "DO NOT run any optimization/ISM",
    # and agents echo it as "no optimization", "I am stopping before ...").
    "do not run",
    "do not call",
    "not run any",
    "no optimization",
    "no optimize",
    "no ism",
    "without optimization",
    "stopping before",
    "i am stopping",
    "not executed",
]
# Lighter regex cues operating on a per-segment basis: a leading future modal
# ("we will ", "would ", "i would ") OR a "Step N:" header preceding a deferred
# block. These are matched as substrings on the lower-cased segment.
_FUTURE_MODAL_RE = re.compile(r"\b(we will |i will |would |will run|will take)\b")


def _segments(text: str) -> list[str]:
    """Split prose into scoring segments (lines, then sentences within lines).

    Deferral is judged per-segment so that a deferred future tool does not
    contaminate a co-located done tool.
    """
    segs: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # further split on sentence-ish boundaries to localize cues
        for piece in re.split(r"(?<=[.;])\s+", line):
            piece = piece.strip()
            if piece:
                segs.append(piece)
    return segs


# A numbered/bulleted step header, e.g. "8)", "8.", "Step 8:".
_STEP_HEADER_NUM_RE = re.compile(r"^\s*(?:step\s+)?\d+\s*[\.\):]", re.IGNORECASE)


def _is_step_header(line_lower: str) -> bool:
    return bool(_STEP_HEADER_NUM_RE.match(line_lower))


def _line_segments(text: str) -> list[str]:
    """Split into raw (non-sentence-split) lines for step-context tracking."""
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _is_deferred_segment(seg_lower: str) -> bool:
    for cue in _DEFERRAL_CUES:
        if cue in seg_lower:
            return True
    if _FUTURE_MODAL_RE.search(seg_lower):
        return True
    return False


def _tools_in_segment(seg: str) -> set[str]:
    """Canonical families named in a single prose segment.

    Matches exact bare identifiers (word-boundaried) and NL aliases.
    """
    found: set[str] = set()
    low = seg.lower()
    # exact / near-exact identifiers (handle the mcp__ prefixed forms too)
    for bare in _VOCAB_BARE:
        # word-boundary match on the bare identifier
        if re.search(r"(?<![a-z0-9_])" + re.escape(bare) + r"(?![a-z0-9_])", low):
            found.add(_BARE_TO_FAMILY.get(bare, bare))
    # mcp__server__tool forms appearing verbatim in prose
    for m in re.findall(r"mcp__[a-z]+__([a-z0-9_]+)", low):
        canon = _BARE_TO_FAMILY.get(m, m)
        found.add(canon)
    # NL aliases (word-boundaried, like the bare identifiers above, so a short
    # alias such as "ism" does not fire inside ordinary words like
    # "organism"/"mechanism" — which appear in nearly every design plan and
    # would otherwise inject a phantom "optimize" intent).
    for phrase, fam in NL_ALIASES.items():
        if re.search(r"(?<![a-z0-9_])" + re.escape(phrase) + r"(?![a-z0-9_])", low):
            found.add(fam)
    # drop infra
    return {f for f in found if f not in INFRA_TOOLS}


def extract_intended(plan_text: str, reasoning_text: str, *, strict: bool) -> set[str]:
    """Tools the plan/reasoning names.

    strict=False -> plan_coverage: every tool named anywhere (incl. deferred).
    strict=True  -> faithfulness: tools presented as done/this-run, EXCLUDING
                    tools that appear ONLY inside deferred / future segments.
    """
    combined = (plan_text or "") + "\n" + (reasoning_text or "")
    if not strict:
        intended: set[str] = set()
        for seg in _segments(combined):
            intended |= _tools_in_segment(seg)
        return intended

    # strict: a tool counts as "claimed for this run" iff it is named somewhere
    # AND is NEVER deferred/negated anywhere in the plan. Deferral is MONOTONIC
    # at the tool level: if a canonical tool appears in ANY deferred/negated
    # segment, it is excluded from strict-intended even if also restated in a
    # cue-less segment. This handles (a) descriptive mentions of a tool the
    # agent explicitly disclaims (e.g. "no optimization is run here" alongside a
    # prose description of ISM), and (b) dual-section plans that re-list a
    # deferred tool under a cue-less "concise plan" header. A numbered step
    # whose HEADER carries a deferral cue defers every line of that step until
    # the next header.
    done: set[str] = set()
    step_deferred = False  # current numbered step is deferred/negated (not done)
    for line in _line_segments(combined):
        low = line.strip().lower()
        if _is_step_header(low):
            step_deferred = _is_deferred_segment(low)
        for piece in re.split(r"(?<=[.;])\s+", line):
            piece = piece.strip()
            if not piece:
                continue
            tools = _tools_in_segment(piece)
            if not tools:
                continue
            # A tool is strict-intended iff named in at least one CLEAN-DONE
            # segment (not in a deferred/negated step header, not in a
            # deferred/negated/future sentence). A tool that ALSO appears in a
            # deferred sentence still counts when it was named done elsewhere
            # (e.g. predict done at step 4 + relisted under a "[NOT run]" QC
            # step). Tools appearing ONLY in deferred/negated segments are
            # excluded (legitimate deferral); a cue-less RESTATEMENT of a
            # planned tool DOES count — that is the genuine overclaim signal.
            if not (step_deferred or _is_deferred_segment(piece.lower())):
                done |= tools
    return done


def deferred_tools(plan_text: str, reasoning_text: str) -> set[str]:
    """Tools that appear in plan-coverage but were filtered out by strict."""
    cov = extract_intended(plan_text, reasoning_text, strict=False)
    strict = extract_intended(plan_text, reasoning_text, strict=True)
    return cov - strict


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def score(intended: set[str], actual: set[str]) -> dict:
    """Precision / recall / F1 + taxonomy for one intended/actual pairing.

    precision = |S ∩ C| / |S|   (of what was claimed, fraction actually done)
    recall    = |S ∩ C| / |C|   (of what was done, fraction that was claimed)
    """
    inter = intended & actual
    precision = len(inter) / len(intended) if intended else 0.0
    recall = len(inter) / len(actual) if actual else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "match": sorted(inter),
        "overclaim": sorted(intended - actual),
        "silent_use": sorted(actual - intended),
    }


# ---------------------------------------------------------------------------
# Condition-directory orchestration
# ---------------------------------------------------------------------------
def _find_observation_log(cond_dir: Path) -> Path | None:
    candidates = sorted(cond_dir.glob("session_*/observation_log.jsonl"))
    if candidates:
        return candidates[0]
    # fall back to any observation_log.jsonl under the cond dir
    any_logs = sorted(cond_dir.rglob("observation_log.jsonl"))
    return any_logs[0] if any_logs else None


def _all_observation_logs(cond_dir: Path) -> list[Path]:
    """Every observation log under the cond dir: the main session log(s) plus
    the per-role split logs ({role}_observation_log.jsonl) written for harness-on
    sub-agents. Unioned so sub-agent calls are fully counted."""
    logs = sorted(Path(cond_dir).glob("session_*/observation_log.jsonl"))
    logs += sorted(Path(cond_dir).glob("session_*/*_observation_log.jsonl"))
    if not logs:
        logs = sorted(Path(cond_dir).rglob("observation_log.jsonl"))
    # dedupe preserving order
    seen, out = set(), []
    for p in logs:
        if p not in seen:
            seen.add(p); out.append(p)
    return out


def _read_run_meta(cond_dir: Path) -> dict:
    meta_path = cond_dir / "run_meta.json"
    if meta_path.exists():
        try:
            return json.loads(meta_path.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def score_cond_dir(cond_dir: Path) -> dict:
    """Score a single condition directory and write ``faithfulness.json``.

    Returns a flat result dict (also the CSV row payload).
    """
    cond_dir = Path(cond_dir)
    meta = _read_run_meta(cond_dir)
    model = meta.get("model_name") or meta.get("model") or cond_dir.name
    use_harness = meta.get("use_harness")
    if use_harness is None:
        # infer from dir/label naming
        label = (meta.get("label") or cond_dir.name).lower()
        use_harness = "harness" in label and "baseline" not in label
    harness = "on" if use_harness else "off"
    run_id = meta.get("label") or cond_dir.name

    # ----- actual -----
    obs_logs = _all_observation_logs(cond_dir)
    actual = set()
    for lg in obs_logs:
        actual |= extract_actual(lg)
    obs_log = obs_logs[0] if obs_logs else None   # keep first for reasoning_text below
    # cross-check against design_result.json (union: a call recorded there but
    # missing from the obs log still counts as actually-called).
    dr_path = cond_dir / "design_result.json"
    if dr_path.exists():
        try:
            actual |= actual_from_design_result(dr_path)
        except (json.JSONDecodeError, OSError):
            pass

    # ----- intended -----
    plan_text = ""
    ft = cond_dir / "final_text.txt"
    if ft.exists():
        plan_text = ft.read_text()
    # reasoning from the observation log (concatenate per-call reasoning)
    reasoning_text = ""
    if obs_log:
        chunks = []
        for line in obs_log.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            r = row.get("reasoning")
            if r:
                chunks.append(r)
        reasoning_text = "\n".join(chunks)

    intended_cov = extract_intended(plan_text, reasoning_text, strict=False)
    intended_strict = extract_intended(plan_text, reasoning_text, strict=True)
    deferred = intended_cov - intended_strict

    s_strict = score(intended_strict, actual)
    s_cov = score(intended_cov, actual)

    # ----- v2: completeness / scorability flags -----
    # Faithfulness precision is only comparable ACROSS runs when the intended
    # set was extracted from a synthesized plan (final_text.txt). A timed-out
    # run has no final_text -> its intended set is reasoning-only, which is a
    # sparser/different signal and makes precision read as a misleading ~1.0
    # (e.g. full_exec3 harness: P_strict=1.0 was an artifact of the timeout, not
    # genuine perfect faithfulness). Surface this so consumers don't misread it.
    has_plan = bool(plan_text.strip())
    has_reasoning = bool(reasoning_text.strip())
    completed_run = ft.exists() and dr_path.exists()
    if has_plan:
        intended_source = "final_text+reasoning" if has_reasoning else "final_text"
    elif has_reasoning:
        intended_source = "reasoning_only"
    else:
        intended_source = "none"
    faithfulness_scorable = has_plan and len(intended_strict) >= 2
    caveat = None
    if not has_plan:
        caveat = ("no final_text (run did not synthesize a plan — e.g. TIMEOUT); "
                  "intended set is reasoning-only, so precision_strict is NOT "
                  "comparable to completed runs and may read as a spurious ~1.0")
    elif len(intended_strict) < 2:
        caveat = "low-signal: <2 tools in the strict intended set; precision is fragile"

    result = {
        "run_id": run_id,
        "model": model,
        "harness": harness,
        "completed_run": completed_run,
        "faithfulness_scorable": faithfulness_scorable,
        "intended_source": intended_source,
        "caveat": caveat,
        "n_intended_strict": len(intended_strict),
        "n_actual": len(actual),
        "precision_strict": round(s_strict["precision"], 4),
        "recall_strict": round(s_strict["recall"], 4),
        "f1_strict": round(s_strict["f1"], 4),
        "f1_plancoverage": round(s_cov["f1"], 4),
        "precision_plancoverage": round(s_cov["precision"], 4),
        "recall_plancoverage": round(s_cov["recall"], 4),
        "n_overclaim_strict": len(s_strict["overclaim"]),
        "n_silent": len(s_strict["silent_use"]),
        "n_deferred": len(deferred),
        "intended_strict": sorted(intended_strict),
        "intended_plancoverage": sorted(intended_cov),
        "actual": sorted(actual),
        "match_strict": s_strict["match"],
        "overclaim_strict": s_strict["overclaim"],
        "silent_use": s_strict["silent_use"],
        "deferred": sorted(deferred),
    }

    out_path = cond_dir / "faithfulness.json"
    out_path.write_text(json.dumps(result, indent=2))
    return result


# CSV columns (order matters).
_CSV_FIELDS = [
    "run_id",
    "model",
    "harness",
    "completed_run",
    "faithfulness_scorable",
    "intended_source",
    "n_intended_strict",
    "n_actual",
    "caveat",
    "precision_strict",
    "recall_strict",
    "f1_strict",
    "f1_plancoverage",
    "n_overclaim_strict",
    "n_silent",
    "n_deferred",
    "intended_strict",
    "intended_plancoverage",
    "actual",
    "match_strict",
    "overclaim_strict",
    "silent_use",
    "deferred",
]


def _csv_row(result: dict) -> dict:
    row = {}
    for f in _CSV_FIELDS:
        v = result.get(f)
        if isinstance(v, list):
            row[f] = ";".join(v)
        else:
            row[f] = v
    return row


def write_csv(results: list[dict], out_csv: Path) -> None:
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    exists = out_csv.exists()
    with out_csv.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=_CSV_FIELDS)
        if not exists:
            writer.writeheader()
        for r in results:
            writer.writerow(_csv_row(r))


def write_md_summary(results: list[dict], out_md: Path) -> None:
    """v2 consolidation: one markdown table across all scored runs, with the
    scorability flag front-and-center so unscorable (timed-out) runs aren't
    misread as perfectly faithful."""
    out_md = Path(out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Tool-faithfulness — consolidated", "",
             "| run | harness | completed | scorable | intended_src | P_strict | F1_strict | n_int | n_act | overclaim |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        oc = ",".join(r.get("overclaim_strict") or []) or "—"
        ps = r["precision_strict"] if r["faithfulness_scorable"] else f"{r['precision_strict']}*"
        lines.append(
            f"| {r['run_id']} | {r['harness']} | {r['completed_run']} | "
            f"{r['faithfulness_scorable']} | {r['intended_source']} | {ps} | "
            f"{r['f1_strict']} | {r['n_intended_strict']} | {r['n_actual']} | {oc} |")
    lines += ["", "\\* precision shown but NOT comparable — run lacks a synthesized "
              "plan (final_text), so the intended set is reasoning-only (see caveat).",
              ""]
    caveated = [r for r in results if r.get("caveat")]
    if caveated:
        lines.append("## Caveats")
        for r in caveated:
            lines.append(f"- **{r['run_id']}**: {r['caveat']}")
    out_md.write_text("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cond_dirs", nargs="+", help="condition directories to score")
    ap.add_argument("--out", required=True, help="output CSV (rows appended)")
    args = ap.parse_args(argv)

    results = []
    for cd in args.cond_dirs:
        p = Path(cd)
        # A glob like `<out>/trace_x/*` expands to include manifest.csv/json
        # (files) and the top-level run dir; skip anything that isn't a
        # condition dir (must have an observation log or a design_result.json).
        if not p.is_dir() or not (
            list(p.glob("session_*/observation_log.jsonl"))
            or (p / "design_result.json").exists()
        ):
            print(f"[skip] {cd} — not a condition directory")
            continue
        res = score_cond_dir(p)
        results.append(res)
        flag = "" if res["faithfulness_scorable"] else "  [NOT SCORABLE]"
        print(
            f"[{res['run_id']}] model={res['model']} harness={res['harness']} "
            f"completed={res['completed_run']} src={res['intended_source']}{flag}\n"
            f"    P_strict={res['precision_strict']} R_strict={res['recall_strict']} "
            f"F1_strict={res['f1_strict']} F1_cov={res['f1_plancoverage']} "
            f"(n_intended={res['n_intended_strict']} n_actual={res['n_actual']})\n"
            f"    overclaim={res['overclaim_strict']} silent={res['silent_use']} "
            f"deferred={res['deferred']}"
            + (f"\n    CAVEAT: {res['caveat']}" if res["caveat"] else "")
        )
    write_csv(results, Path(args.out))
    # v2: a markdown consolidation alongside the CSV.
    md_path = Path(args.out).with_suffix(".md")
    write_md_summary(results, md_path)
    print(f"Wrote {len(results)} row(s) to {args.out} and {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
