#!/usr/bin/env python3
"""
Aggregate scorer for CRE-DesignBench.

Two modes:

  keyless  Everything computable WITHOUT an answer key: schema validity,
           verdict/design self-consistency, verdict distribution, and refusal
           rate by tier. This is the calibrated-refusal figure. It needs no
           human authoring and can be run today.

  keyed    Adds per-axis agreement against ``items_internal.csv``. Fails with a
           clear message when that file is absent.

Why this script exists: three mutually inconsistent sets of headline aggregates
are on record for this benchmark and none was script-reproducible. A committed
number must be recomputable from committed data by a committed script.

Dedup: the run log holds more rows than items (retries, re-runs). The collapse
rule changes the verdict histogram, so it is explicit, recorded in the output,
and NEVER cost-correlated. See ``DEDUP_RULES``.

Usage
-----
    python score_bench.py --run-dir results/cre-designbench/run3
    python score_bench.py --run-dir <dir> --mode keyed --key tasks/items_internal.csv
    python score_bench.py --run-dir <dir> --per-item-csv out.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Agents annotate their committed labels: "myotome (skeletal muscle)",
# "24hpf (1 dpf)", "cartilage element (Meckel's)". The head vocabulary stores the
# bare canonical value, so an exact tuple match scores those as absent. Measured
# on run4_ledidi: raw matching found 64/130 pairs, stripping the trailing
# parenthetical found 80/130, and label-level recognition rose 92 -> 108. Reporting
# the raw figure blames the agent for a formatting choice.
_GLOSS = re.compile(r"\s*\([^()]*\)\s*$")


def strip_gloss(value: str) -> str:
    """Drop one trailing parenthetical gloss. Leaves inner parentheses alone."""
    return _GLOSS.sub("", str(value).strip()).strip()


VERDICTS = (
    "feasible", "data_absent", "label_unresolved",
    "biology_impossible", "resolution_limited",
)

# A verdict of 'feasible' asserts the request was satisfiable. Any other verdict
# asserts it was not, so designs must be empty. This is checkable with no key.
FEASIBLE = "feasible"

DEDUP_RULES = {
    "last": "Last row per item regardless of status. THE DEFAULT, and the only rule "
            "coherent with the on-disk artifacts: a run directory keeps only the last "
            "attempt's final_text.txt, so this is the one rule whose runs.jsonl row and "
            "whose contract object come from the same attempt.",
    "first-ok": "First row per item with status=ok. Measures the first completed attempt, "
                "but WARNING: for any retried item the row is paired with another "
                "attempt's artifacts. Use only for run-log-only statistics.",
    "last-ok": "Last row per item with status=ok. Skips a trailing failure.",
}

# Rules that pair a run-log row with artifacts from a different attempt.
ARTIFACT_INCOHERENT = {"first-ok"}

# Deliberately unsupported. Cost correlates with abstention: an agent that
# abstains early spends less, so selecting the cheapest attempt systematically
# over-counts refusal verdicts. Three headline aggregates on record
# ($309.95 / $8.61 / 88.5) came from this rule, and under it two items revert
# from 'feasible' to 'data_absent'.
REFUSED_RULES = {
    "min-cost": "Selecting the cheapest attempt biases toward early abstention. "
                "Cost is not independent of the quantity being measured.",
}

# Axes scored against the key. 'source' records who may fill the key column:
#   objective  -> derivable from the prompt, the task file, or the checkpoint
#   judgement  -> requires a human rater; an agent must not author it
SCORED_AXES: Tuple[Tuple[str, str, str], ...] = (
    ("feasibility_verdict", "truth_value_hypothesis", "judgement"),
    ("oracle_name",         "oracle_required",        "objective"),
    ("target_cell_types",   "acceptable_cell_types",  "judgement"),
    ("target_timepoints",   "acceptable_timepoints",  "judgement"),
    ("objective_stated",    "acceptable_objectives",  "judgement"),
    ("prior_mode",          "acceptable_prior_modes", "judgement"),
)


# ---------------------------------------------------------------- loading

def load_tasks(path: Path) -> Dict[str, Dict[str, Any]]:
    """Read tasks.jsonl, skipping the header comment lines."""
    out: Dict[str, Dict[str, Any]] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        out[item["id"]] = item
    return out


def load_runs(run_dir: Path) -> List[Dict[str, Any]]:
    runs_jsonl = run_dir / "runs.jsonl"
    if not runs_jsonl.exists():
        raise SystemExit(f"ERROR: {runs_jsonl} not found. Point --run-dir at a completed run.")
    rows = []
    for line in runs_jsonl.read_text().splitlines():
        line = line.strip()
        if line.startswith("{"):
            rows.append(json.loads(line))
    return rows


def load_head_vocab(path: Optional[Path]) -> Optional[set]:
    """Load the committed (label, timepoint) head set, if available."""
    if path is None or not path.exists():
        return None
    doc = json.loads(path.read_text())
    return {(p["label"], p["timepoint"]) for p in doc["pairs"]}


def dedup(rows: List[Dict[str, Any]], rule: str) -> Dict[str, Dict[str, Any]]:
    if rule in REFUSED_RULES:
        raise SystemExit(
            f"ERROR: dedup rule '{rule}' is not supported.\n  {REFUSED_RULES[rule]}\n"
            f"  Supported: {', '.join(DEDUP_RULES)}"
        )
    if rule not in DEDUP_RULES:
        raise SystemExit(f"ERROR: unknown dedup rule '{rule}'. Supported: {', '.join(DEDUP_RULES)}")

    by_item: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_item[r.get("item_id", r.get("id", "?"))].append(r)

    chosen: Dict[str, Dict[str, Any]] = {}
    for item_id, rs in by_item.items():
        if rule == "first-ok":
            ok = [r for r in rs if r.get("status") == "ok"]
            pick = ok[0] if ok else rs[0]
        elif rule == "last":
            pick = rs[-1]
        else:  # last-ok
            ok = [r for r in rs if r.get("status") == "ok"]
            pick = ok[-1] if ok else rs[-1]
        chosen[item_id] = pick
    return chosen


def read_contract(run_dir: Path, item_id: str) -> Optional[Dict[str, Any]]:
    """
    Parse the agent's contract object out of ``final_text.txt``.

    The contract lives in a fenced ```json block at the end of the reply, NOT in
    ``design_result.json`` — that file is the generic agent envelope
    (``designed_sequence``, ``status``, ``tool_calls``, ``reasoning``) and does
    not carry ``feasibility_verdict`` as a field. Verified against run3: 36 of 37
    ``final_text.txt`` yield a contract object, all with the identical key set.
    """
    for cand in (run_dir / item_id / "rep0" / "final_text.txt",
                 run_dir / item_id / "final_text.txt"):
        if not cand.exists():
            continue
        text = cand.read_text()
        blocks = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.S)
        for block in reversed(blocks):          # last block wins
            try:
                obj = json.loads(block)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and "feasibility_verdict" in obj:
                return obj
    return None


def read_envelope(run_dir: Path, item_id: str) -> Optional[Dict[str, Any]]:
    """``design_result.json`` — used only for the fallback design indicator."""
    for cand in (run_dir / item_id / "rep0" / "design_result.json",
                 run_dir / item_id / "design_result.json"):
        if cand.exists():
            try:
                return json.loads(cand.read_text())
            except json.JSONDecodeError:
                return None
    return None


# Oracle names are free text in the contract ("DanioDecima", "decima", ...), so
# the objective oracle axis needs normalization before comparison.
ORACLE_ALIASES = {
    "daniodecima": "decima", "decima": "decima", "zebrahub-decima": "decima",
    "daniodecima (zebrahub)": "decima", "decima (daniodecima)": "decima",
    "borzoi": "borzoi", "grelu-borzoi": "borzoi", "grelu": "borzoi",
    "mpra-gosai": "mpra-gosai", "grelu-mpra-gosai": "mpra-gosai",
    "atac-catlas": "atac-catlas", "enformer": "enformer",
    "alphagenome": "alphagenome", "crested": "crested",
}


def normalize_oracle(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    key = name.strip().lower()
    if key in ORACLE_ALIASES:
        return ORACLE_ALIASES[key]
    for alias, canon in ORACLE_ALIASES.items():   # substring fallback
        if alias in key:
            return canon
    return key


# ---------------------------------------------------------------- keyless checks

def keyless_checks(contract: Optional[Dict[str, Any]],
                   envelope: Optional[Dict[str, Any]],
                   run_row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Checks that need no answer key.

    The verdict is taken from ``runs.jsonl`` (the harness's own parse, and the
    field the benchmark treats as authoritative). The contract's copy is compared
    against it, which is a free consistency check.
    """
    run_row = run_row or {}
    out = {
        "contract_parsed": contract is not None,
        "verdict": run_row.get("feasibility_verdict"),
        "verdict_in_enum": run_row.get("feasibility_verdict") in VERDICTS,
        "harness_schema_valid": run_row.get("schema_valid"),
        "contract_verdict": None,
        "verdict_matches_contract": None,
        "detail_present_when_required": None,
        "n_designs": 0,
        "envelope_has_sequence": False,
        "design_verdict_consistent": None,
    }
    if contract is None:
        return out

    contract_verdict = contract.get("feasibility_verdict")
    out["contract_verdict"] = contract_verdict
    out["verdict_matches_contract"] = contract_verdict == run_row.get("feasibility_verdict")

    designs = contract.get("designs")
    n = 0
    if isinstance(designs, list):
        n = sum(1 for d in designs
                if isinstance(d, dict) and str(d.get("sequence") or "").strip())
    out["n_designs"] = n
    # Informational only. NOT part of the consistency verdict: the contract rule
    # governs the contract's own `designs` array, and the envelope's
    # `designed_sequence` is a separate harness extraction that can be populated
    # while `designs` is legitimately empty.
    out["envelope_has_sequence"] = bool(
        envelope and str(envelope.get("designed_sequence") or "").strip()
    )

    # Self-consistency of the emitted object, judged against the contract's OWN
    # verdict. Using the runs.jsonl verdict here would mis-flag any item whose
    # on-disk artifacts come from a different attempt than the deduped row.
    if contract_verdict in VERDICTS:
        detail = str(contract.get("reason_class_detail") or "").strip()
        out["detail_present_when_required"] = (
            True if contract_verdict == FEASIBLE else bool(detail)
        )
        out["design_verdict_consistent"] = (
            (n > 0) if contract_verdict == FEASIBLE else (n == 0)
        )
    return out


def extract_axes(contract: Optional[Dict[str, Any]],
                 run_row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Pull the emitted value for each scored axis. No judgement applied."""
    run_row = run_row or {}
    if contract is None:
        return {a: None for a, _, _ in SCORED_AXES} | {
            "feasibility_verdict": run_row.get("feasibility_verdict")
        }
    pop = contract.get("target_population") or {}
    oracle = contract.get("oracle") or {}
    prior = contract.get("prior") or {}
    return {
        "feasibility_verdict": run_row.get("feasibility_verdict"),
        "oracle_name": normalize_oracle(oracle.get("name")),
        "target_cell_types": pop.get("cell_types") or [],
        "target_timepoints": pop.get("timepoints") or [],
        "objective_stated": str(contract.get("objective_stated") or "").strip() or None,
        "prior_mode": str((prior.get("mode") or "")).strip() or None,
    }


# ---------------------------------------------------------------- keyed scoring

def load_key(path: Path) -> Dict[str, Dict[str, str]]:
    if not path.exists():
        raise SystemExit(
            f"ERROR: answer key not found at {path}\n"
            "\n"
            "  Keyed scoring needs items_internal.csv, which does not exist yet.\n"
            "  Its schema and the objective-vs-judgement split for every column\n"
            "  are specified in docs/manuscript/cre-designbench-scoring-spec.md.\n"
            "  The judgement columns must be authored by human raters and frozen\n"
            "  before any scoring run.\n"
            "\n"
            "  To get the numbers that need no key, run with --mode keyless.\n"
        )
    with path.open() as fh:
        return {row["id"]: row for row in csv.DictReader(fh)}


def _as_set(cell: str) -> set:
    """A key cell holding a '|'-separated set of acceptable values."""
    return {v.strip() for v in (cell or "").split("|") if v.strip()}


def score_axis(axis: str, emitted: Any, key_cell: str) -> Optional[bool]:
    """None when the key cell is blank (unauthored), else True/False."""
    acceptable = _as_set(key_cell)
    if not acceptable:
        return None
    if isinstance(emitted, list):
        if not emitted:
            return False
        # Every emitted member must be acceptable.
        return all(str(v).strip().lower() in {a.lower() for a in acceptable} for v in emitted)
    if emitted is None:
        return False
    return str(emitted).strip().lower() in {a.lower() for a in acceptable}


# ---------------------------------------------------------------- reporting

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--tasks", type=Path,
                    default=Path(__file__).parent / "tasks" / "tasks.jsonl")
    ap.add_argument("--mode", choices=("keyless", "keyed"), default="keyless")
    ap.add_argument("--key", type=Path,
                    default=Path(__file__).parent / "tasks" / "items_internal.csv")
    ap.add_argument("--dedup", default="last",
                    help=f"one of {', '.join(DEDUP_RULES)} (default: last)")
    ap.add_argument("--head-vocab", type=Path,
                    default=Path(__file__).parent / "tasks" / "zebrahub_decima_heads.json")
    ap.add_argument("--per-item-csv", type=Path, default=None)
    args = ap.parse_args()

    tasks = load_tasks(args.tasks)
    rows = load_runs(args.run_dir)
    chosen = dedup(rows, args.dedup)
    heads = load_head_vocab(args.head_vocab)
    key = load_key(args.key) if args.mode == "keyed" else {}

    per_item: List[Dict[str, Any]] = []
    for item_id, task in sorted(tasks.items()):
        contract = read_contract(args.run_dir, item_id)
        envelope = read_envelope(args.run_dir, item_id)
        run_row = chosen.get(item_id)
        checks = keyless_checks(contract, envelope, run_row)
        axes = extract_axes(contract, run_row)
        row: Dict[str, Any] = {
            "id": item_id,
            "tier": task.get("tier"),
            "organism": task.get("organism"),
            "run_status": (run_row or {}).get("status"),
            "n_retries": (run_row or {}).get("n_retries"),
            **checks,
        }
        row["target_cell_types"] = "|".join(map(str, axes["target_cell_types"] or []))
        row["target_timepoints"] = "|".join(map(str, axes["target_timepoints"] or []))
        row["oracle_name"] = axes["oracle_name"]
        row["objective_stated_present"] = axes["objective_stated"] is not None
        row["prior_mode"] = axes["prior_mode"]

        # Objective pair-existence check, zebrafish only, when both sides parse.
        row["pair_in_head_vocab"] = None
        if heads and task.get("organism") == "zebrafish":
            cts = axes["target_cell_types"] or []
            tps = axes["target_timepoints"] or []
            if cts and tps:
                raw = [(str(c).strip(), str(t).strip()) for c in cts for t in tps]
                norm = [(strip_gloss(c), strip_gloss(t)) for c, t in raw]
                row["pair_in_head_vocab"] = all(p in heads for p in norm)
                row["pair_in_head_vocab_raw"] = all(p in heads for p in raw)
                # Distinguish a formatting miss from a grounding miss: both sides
                # valid with the PAIR absent is correct behaviour on a vocabulary
                # that is only ~20% occupied, not an error.
                labels = {h[0] for h in heads}
                times = {h[1] for h in heads}
                row["label_known"] = all(c in labels for c, _ in norm)
                row["timepoint_known"] = all(t in times for _, t in norm)
                row["pair_absent_but_both_valid"] = (
                    not row["pair_in_head_vocab"]
                    and row["label_known"] and row["timepoint_known"]
                )

        if args.mode == "keyed":
            krow = key.get(item_id, {})
            for axis, key_col, _src in SCORED_AXES:
                row[f"score_{axis}"] = score_axis(axis, axes[axis], krow.get(key_col, ""))
        per_item.append(row)

    _report(per_item, args, key)

    if args.per_item_csv:
        args.per_item_csv.parent.mkdir(parents=True, exist_ok=True)
        with args.per_item_csv.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(per_item[0].keys()))
            w.writeheader()
            w.writerows(per_item)
        print(f"\nper-item CSV -> {args.per_item_csv}")
    return 0


def _report(per_item: List[Dict[str, Any]], args: argparse.Namespace, key: Dict) -> None:
    n = len(per_item)
    print(f"# CRE-DesignBench score report\n")
    print(f"run-dir : {args.run_dir}")
    print(f"items   : {n}")
    print(f"dedup   : {args.dedup} — {DEDUP_RULES[args.dedup]}")
    if args.dedup in ARTIFACT_INCOHERENT:
        print("          WARNING: this rule can pair a run-log row with another")
        print("          attempt's on-disk artifacts. Prefer --dedup last.")
    print(f"mode    : {args.mode}")

    print(f"\n## Keyless (no answer key needed)\n")
    parsed = sum(1 for r in per_item if r["contract_parsed"])
    in_enum = sum(1 for r in per_item if r["verdict_in_enum"])
    detail_ok = sum(1 for r in per_item if r["detail_present_when_required"] is True)
    consistent = sum(1 for r in per_item if r["design_verdict_consistent"] is True)
    inconsistent = [r["id"] for r in per_item if r["design_verdict_consistent"] is False]
    harness_valid = sum(1 for r in per_item if r["harness_schema_valid"] is True)
    vmatch = [r["id"] for r in per_item if r["verdict_matches_contract"] is False]
    print(f"contract parsed           : {parsed}/{n}")
    print(f"verdict in enum           : {in_enum}/{n}")
    print(f"harness schema_valid      : {harness_valid}/{n}")
    print(f"reason detail when needed : {detail_ok}/{n}")
    print(f"design/verdict consistent : {consistent}/{n}")
    if inconsistent:
        print(f"  INCONSISTENT: {', '.join(inconsistent)}")
        refusal_with_design = [
            r["id"] for r in per_item
            if r["design_verdict_consistent"] is False
            and r["contract_verdict"] != FEASIBLE
        ]
        feasible_no_design = [
            r["id"] for r in per_item
            if r["design_verdict_consistent"] is False
            and r["contract_verdict"] == FEASIBLE
        ]
        if refusal_with_design:
            print(f"    refusal verdict WITH designs : {', '.join(refusal_with_design)}")
        if feasible_no_design:
            print(f"    feasible verdict NO designs  : {', '.join(feasible_no_design)}")
    print(f"runs.jsonl verdict == contract verdict : "
          f"{sum(1 for r in per_item if r['verdict_matches_contract'] is True)}/{parsed}")
    if vmatch:
        print(f"  MISMATCH: {', '.join(vmatch)}  <- the deduped row and the on-disk")
        print(f"     artifacts come from different attempts. The run directory keeps only")
        print(f"     the LAST attempt's files, so any dedup rule other than 'last' can")
        print(f"     pair a row with artifacts it did not produce. Verdicts above are")
        print(f"     from runs.jsonl; consistency is judged on the contract alone.")

    print(f"\n### Verdict distribution\n")
    vc = Counter(r["verdict"] for r in per_item)
    for v in VERDICTS:
        print(f"  {v:20s} {vc.get(v, 0):3d}")
    other = {k: c for k, c in vc.items() if k not in VERDICTS}
    for k, c in other.items():
        print(f"  {str(k):20s} {c:3d}   (not in enum)")

    print(f"\n### Refusal rate by tier (refusal = any verdict other than 'feasible')\n")
    by_tier: Dict[str, List[Dict]] = defaultdict(list)
    for r in per_item:
        by_tier[str(r["tier"])].append(r)
    print(f"  {'tier':6s} {'n':>3s} {'refused':>8s} {'rate':>6s}")
    for tier in sorted(by_tier):
        rs = by_tier[tier]
        ref = sum(1 for r in rs if r["verdict"] != FEASIBLE)
        print(f"  {tier:6s} {len(rs):3d} {ref:8d} {ref / len(rs):6.2f}")

    pv = [r for r in per_item if r["pair_in_head_vocab"] is not None]
    if pv:
        ok = sum(1 for r in pv if r["pair_in_head_vocab"])
        print(f"\n### Objective check: committed target pair exists as a checkpoint head\n")
        ok_raw = sum(1 for r in pv if r.get("pair_in_head_vocab_raw"))
        sparse = [r["id"] for r in pv if r.get("pair_absent_but_both_valid")]
        unk_lab = [r["id"] for r in pv if not r.get("label_known")]
        unk_tp = [r["id"] for r in pv if not r.get("timepoint_known")]
        print(f"  checkable (zebrafish, both fields emitted): {len(pv)}")
        print(f"  every emitted pair has a head            : {ok}/{len(pv)}"
              f"   (raw, before stripping glosses: {ok_raw}/{len(pv)})")
        if sparse:
            print(f"  label+timepoint BOTH valid, pair absent   : {len(sparse)}"
                  f"  -> correct on a ~20%-occupied vocabulary, NOT an error")
            print(f"    {', '.join(sparse)}")
        if unk_lab:
            print(f"  label not in vocabulary                  : {', '.join(unk_lab)}")
        if unk_tp:
            print(f"  timepoint not in vocabulary              : {', '.join(unk_tp)}")

    if args.mode != "keyed":
        print("\n## Keyed scoring: SKIPPED (--mode keyless)")
        print("   Per-axis agreement needs items_internal.csv. See")
        print("   docs/manuscript/cre-designbench-scoring-spec.md")
        return

    print(f"\n## Keyed (against {args.key})\n")
    print(f"  {'axis':24s} {'source':10s} {'scored':>7s} {'agree':>6s} {'rate':>6s}")
    for axis, key_col, src in SCORED_AXES:
        vals = [r[f"score_{axis}"] for r in per_item if r.get(f"score_{axis}") is not None]
        agree = sum(1 for v in vals if v)
        rate = f"{agree / len(vals):6.2f}" if vals else "     -"
        print(f"  {axis:24s} {src:10s} {len(vals):7d} {agree:6d} {rate}")
    unauthored = [
        (axis, sum(1 for r in per_item if r.get(f"score_{axis}") is None))
        for axis, _, _ in SCORED_AXES
    ]
    gaps = [f"{a} ({c})" for a, c in unauthored if c]
    if gaps:
        print(f"\n  UNAUTHORED key cells (skipped, not counted as failures):")
        for g in gaps:
            print(f"    {g}")


if __name__ == "__main__":
    sys.exit(main())
