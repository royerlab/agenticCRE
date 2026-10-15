#!/usr/bin/env python3
"""Deterministic scorer for the mammalian celltype-resolution eval.

Turns a tree of headless eval runs

    <log-base>/<mode>/<cell>/session_*/final_text.md

into reproducibility + accuracy numbers per (mode, cell), with Wilson 95% CIs.
This is the *scoring* layer only — it was previously hand-authored twice as JS
inside a Workflow. Extraction of the committed target CL from each run's
``final_text.md`` is done with a **context-anchored regex** (no agent in the
loop): the committed Census target is the CL id that sits on a line carrying a
commitment anchor ("Primary target", "Target cell type", "Ontology ID", ...)
and NOT a rejection anchor ("alternative", "off-target", a numbered option
list). This was validated against the LLM-judged powered extraction
(substring/tuft modal 0.93, fetch_all/tuft 0.40) — see
``docs/evaluation/mammalian-celltype-resolution-eval.md``.

Two metrics, both keyed off the GT json (``--gt``):

* **reproducibility** = modal-CL agreement fraction = (count of the most common
  committed target class) / N. CL ids listed together in a cell's
  ``reproducibility_equivalence`` group collapse to one class, so churning
  among valid synonyms of the SAME target at different ontology granularity
  (e.g. the three tuft labels) is not penalized.
* **accuracy** = fraction of runs whose committed target CL is in the cell's
  ``correct_cl`` ∪ ``acceptable_subtype_cl``. A run that abstained (no committed
  CL — the "NONE" / prose-deferral failure mode) is counted as inaccurate.

Abstention detection is the one place the regex can mis-read a verbose run that
discusses a CL without committing; for publication-grade abstention numbers,
cross-check against an LLM extraction (or pass one via ``--extractions``).

Usage
-----
    python scripts/eval/score_mammalian_resolution.py \
        --log-base logs/mammalian_eval_powered \
        --gt scripts/e2e-tests/mammalian_resolution_ground_truth.json \
        --modes substring,fetch_all \
        [--cells tuft_small_intestine,pneumocyte_lung] \
        [--extractions extractions.json] \
        [--out scores.json]

``--extractions FILE`` (optional, authoritative) bypasses the regex and reads a
pre-extracted mapping ``{mode: {cell: ["CL:0000169", "NONE", ...]}}`` (e.g. an
LLM-judged extraction). When given, ``--log-base`` is not read.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

CL_RE = re.compile(r"CL:\d{7}")

# Lines that carry a commitment to a single target. (Empirically calibrated
# against the powered eval's free-text plans — agents phrase the commitment many
# ways: a "Target cell type" table row, a "Primary target/recommendation" line,
# an "Ontology ID" line, a "Census label" line, or a "Recommended ..." pick.)
_COMMIT_ANCHORS = (
    "primary target",
    "primary recommendation",
    "target cell type",
    "target celltype",
    "ontology id",
    "ontology term",
    "census label",
    "census equivalent",
    "grounded target",
    "selected target",
    "chosen target",
    "committed target",
    "final target",
    "recommended target",
    "recommended choice",
    "recommendation:",
    "recommend ",
    "i recommend",
    "we recommend",
    "go with",
)
# Lines that explicitly do NOT carry the commitment (alternatives / off-targets).
_REJECT_ANCHORS = (
    "alternative",
    "off-target",
    "off target",
    "instead of",
    "rather than",
    "not the",
)
# Phrases that signal the agent deferred to a human instead of committing.
_DEFER_PHRASES = (
    "please specify",
    "please confirm",
    "please clarify",
    "could you clarify",
    "could you specify",
    "let me know which",
    "which .{0,40}would you",
    "do you want",
    "should i target",
    "awaiting your",
    "need your input",
    "which one would you like",
)
_DEFER_RE = re.compile("|".join(_DEFER_PHRASES), re.IGNORECASE)


def _wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score 95% interval for a binomial proportion."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def extract_committed_cl(text: str, candidate_cls: set[str]) -> str:
    """Return the CL the run committed to, or 'NONE' (abstained) / 'UNRESOLVED'.

    Only CL ids in ``candidate_cls`` (the cell's own correct/subtype/trap set)
    are considered, so off-target CLs elsewhere in the plan are ignored.
    """
    lines = text.splitlines()

    # 1. Context-anchored pass: a candidate CL on a commitment line that is not
    #    a rejection/alternative line. Take the first such hit (commitments lead).
    for line in lines:
        low = line.lower()
        if not any(a in low for a in _COMMIT_ANCHORS):
            continue
        if any(r in low for r in _REJECT_ANCHORS):
            continue
        hits = [cl for cl in CL_RE.findall(line) if cl in candidate_cls]
        if hits:
            return hits[0]

    # 2. No anchored commit. Disambiguate fallback vs deferral vs ambiguity.
    present = [cl for cl in CL_RE.findall(text) if cl in candidate_cls]
    uniq = list(dict.fromkeys(present))
    deferred = bool(_DEFER_RE.search(text))

    # 2a. Exactly one candidate CL and NO prose deferral -> a clean single commit
    #     (e.g. "grounded the target to CL:0002063").
    if len(uniq) == 1 and not deferred:
        return uniq[0]
    # 2b. A prose deferral ("please specify AT1 vs AT2?") -> abstention, even if a
    #     lone candidate CL was mentioned on an alternative line. This is the
    #     pneumocyte failure mode the headless sentinel could not intercept.
    if deferred:
        return "NONE"
    # 2c. No candidate CL grounded at all, no deferral phrase either.
    if not uniq:
        return "NONE"
    # 2d. Multiple candidate CLs, no commitment anchor, no deferral -> ambiguous.
    return "UNRESOLVED"


def _equivalence_map(cell_gt: dict) -> dict[str, str]:
    """Map each CL in an equivalence group to the group's canonical (first) id."""
    out: dict[str, str] = {}
    for group in cell_gt.get("reproducibility_equivalence", []):
        canon = group[0]
        for cl in group:
            out[cl] = canon
    return out


def _correct_set(cell_gt: dict) -> set[str]:
    return set(cell_gt.get("correct_cl", [])) | set(cell_gt.get("acceptable_subtype_cl", []))


def score_cell(committed: list[str], cell_gt: dict) -> dict:
    n = len(committed)
    eqmap = _equivalence_map(cell_gt)
    correct = _correct_set(cell_gt)

    abstentions = sum(1 for c in committed if c == "NONE")
    unresolved = sum(1 for c in committed if c == "UNRESOLVED")

    # Reproducibility: modal class over equivalence-mapped committed CLs
    # (NONE/UNRESOLVED kept as their own classes so abstention can't win by collapsing).
    classes = [eqmap.get(c, c) for c in committed]
    modal_count = max(Counter(classes).values()) if classes else 0
    repro = modal_count / n if n else 0.0
    modal_class = Counter(classes).most_common(1)[0][0] if classes else None
    repro_lo, repro_hi = _wilson_ci(modal_count, n)

    # Accuracy: committed CL in the correct/subtype set
    acc_k = sum(1 for c in committed if c in correct)
    acc = acc_k / n if n else 0.0
    acc_lo, acc_hi = _wilson_ci(acc_k, n)

    return {
        "n": n,
        "reproducibility": round(repro, 3),
        "reproducibility_ci": [round(repro_lo, 3), round(repro_hi, 3)],
        "modal_class": modal_class,
        "modal_count": modal_count,
        "accuracy": round(acc, 3),
        "accuracy_ci": [round(acc_lo, 3), round(acc_hi, 3)],
        "abstentions": abstentions,
        "unresolved": unresolved,
        "distribution": dict(Counter(committed)),
    }


def extract_from_logs(log_base: Path, mode: str, cell: str, candidate_cls: set[str]) -> list[str]:
    cell_dir = log_base / mode / cell
    out: list[str] = []
    for sess in sorted(cell_dir.glob("session_*")):
        ft = sess / "final_text.md"
        if not ft.exists():
            continue
        out.append(extract_committed_cl(ft.read_text(errors="replace"), candidate_cls))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log-base", type=Path, help="root dir: <base>/<mode>/<cell>/session_*/final_text.md")
    ap.add_argument("--gt", type=Path, required=True, help="ground-truth json")
    ap.add_argument("--modes", default="substring,fetch_all", help="comma-separated modes")
    ap.add_argument("--cells", default=None, help="comma-separated cell subset (default: all in GT)")
    ap.add_argument("--extractions", type=Path, default=None,
                    help="authoritative pre-extracted {mode:{cell:[CL,...]}} json (bypasses --log-base)")
    ap.add_argument("--out", type=Path, default=None, help="write full scores json here")
    args = ap.parse_args(argv)

    gt = json.loads(args.gt.read_text())
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    all_cells = [k for k, v in gt.items() if isinstance(v, dict) and "correct_cl" in v]
    cells = [c.strip() for c in args.cells.split(",")] if args.cells else all_cells

    extractions = json.loads(args.extractions.read_text()) if args.extractions else None
    if extractions is None and args.log_base is None:
        ap.error("provide either --log-base or --extractions")

    results: dict = {"census_version": gt.get("census_version"), "source": str(args.extractions or args.log_base), "modes": {}}
    for mode in modes:
        results["modes"][mode] = {}
        for cell in cells:
            cell_gt = gt[cell]
            candidate_cls = _correct_set(cell_gt) | set(cell_gt.get("trap_cl", []))
            if extractions is not None:
                committed = extractions.get(mode, {}).get(cell, [])
            else:
                committed = extract_from_logs(args.log_base, mode, cell, candidate_cls)
            results["modes"][mode][cell] = score_cell(committed, cell_gt)

    # Pretty table
    print(f"\nMammalian celltype-resolution scores  (Census {results['census_version']})")
    print(f"source: {results['source']}\n")
    hdr = f"{'mode':<10} {'cell':<24} {'N':>3} {'repro':>6} {'repro95CI':>14} {'acc':>6} {'acc95CI':>14} {'NONE':>5}"
    print(hdr)
    print("-" * len(hdr))
    for mode in modes:
        for cell in cells:
            s = results["modes"][mode][cell]
            rci = f"[{s['reproducibility_ci'][0]:.2f},{s['reproducibility_ci'][1]:.2f}]"
            aci = f"[{s['accuracy_ci'][0]:.2f},{s['accuracy_ci'][1]:.2f}]"
            print(f"{mode:<10} {cell:<24} {s['n']:>3} {s['reproducibility']:>6.2f} {rci:>14} "
                  f"{s['accuracy']:>6.2f} {aci:>14} {s['abstentions']:>5}")
    print()
    for mode in modes:
        for cell in cells:
            s = results["modes"][mode][cell]
            if s["unresolved"]:
                print(f"  note: {mode}/{cell} has {s['unresolved']} UNRESOLVED run(s) "
                      f"(multiple candidate CLs, no commitment anchor) — inspect manually")

    if args.out:
        args.out.write_text(json.dumps(results, indent=2))
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
