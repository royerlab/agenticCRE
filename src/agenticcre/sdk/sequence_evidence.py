"""Tie a sequence quoted in the final answer to structured tool records."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import isfinite

from agenticcre.hooks import _strip_mcp_prefix
from agenticcre.tool_results import parse_tool_output, tool_call_error


_DISCOVERY_ROWS = {"extract_genomic_sequences": "sequences", "extract_promoters": "promoters"}
PREDICTION_TOOLS = frozenset({"decima_predict", "grelu_predict", "predict_activity", "mammalian_predict"})
_OOD_ROWS = {
    "polygraph_score": ("scores", "sequence_id", "naturalness"),
    "quick_ood_score": ("per_sequence", "sequence_idx", "ood_percentile"),
}


# Native optimizers whose completed result can supply a candidate sequence.
OPTIMIZER_SOURCES = {
    "ledidi_edit": "ledidi",
    "ledidi_optimize": "ledidi",
    "decima_optimize": "ism",
    "decima_optimize_seeds_wait": "ism",
    "optimize_sequence": "ism",
    "multi_init_optimize": "ism",
    "similarity_optimize": "ism",
    "grelu_optimize": "ism",
    "mammalian_optimize": "ism",
}


def reconcile_candidate_sources(rows, calls, user_goal):
    """Correct ranking labels using identical DNA from completed optimizer calls."""
    winners = defaultdict(set)
    supplied_starts = set()
    quoted = {s.upper() for s in re.findall(r"(?<![a-z])[acgt]+(?![a-z])", user_goal, re.I)}
    for call in calls:
        name = _strip_mcp_prefix(call.get("tool_name", ""))
        if name not in OPTIMIZER_SOURCES or tool_call_error(call):
            continue
        output = parse_tool_output(call.get("tool_output"))
        if not output or output.get("ok") is False:
            continue
        args = call.get("tool_input") or {}
        start = args.get("start_sequence") if isinstance(args, dict) else None
        entries = output.get("seeds") if name == "decima_optimize_seeds_wait" else [output]
        for entry in entries or ():
            if not isinstance(entry, dict) or tool_call_error({"tool_output": entry}):
                continue
            if entry.get("ok") is False or entry.get("status", "completed") not in ("completed", "success", "ok"):
                continue
            best = entry.get("edited_sequence" if name == "ledidi_edit" else "best_sequence")
            if isinstance(best, str) and re.fullmatch("[ACGTacgt]+", best):
                winners[best.upper()].add(OPTIMIZER_SOURCES[name])
                if isinstance(start, str) and start.upper() in quoted:
                    supplied_starts.add(start.upper())

    ids = Counter(r["seq_id"] for r in rows if isinstance(r.get("seq_id"), str))
    for row in rows:
        dna = row.get("sequence")
        if row.get("sequence_error") or not dna:
            continue
        methods = winners.get(dna, set())
        if dna in supplied_starts and (not methods or row.get("source") in ("endogenous", "user_supplied")):
            source = "user_supplied"
        elif len(methods) == 1:
            source = next(iter(methods))
        else:
            # Multiple optimizers can return identical DNA. Keep the role's
            # original identity when exact DNA alone cannot distinguish them.
            continue
        row["source"] = source
        sid = row["seq_id"]
        generic_id = re.fullmatch(r"(ism|ledidi|endogenous)_(\d+)", sid)
        if generic_id and generic_id[1] != source and ids[sid] == 1:
            corrected_id = f"{source}_{generic_id[2]}"
            if corrected_id not in ids:
                row["reported_seq_id"] = sid
                row["seq_id"] = corrected_id
                ids[corrected_id] = 1


def final_answer_sequence(text):
    """Return the longest quoted DNA sequence (first in the answer breaks a tie)."""
    candidates = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        # A FASTA identifier starts immediately after '>'. Only its contiguous
        # DNA lines may be joined. A blank, another header, or prose ends it.
        if re.match(r"^>\S", line):
            record_lines = []
            while index < len(lines) and re.fullmatch(r"[acgtn]+", lines[index].strip(), re.I):
                record_lines.append(lines[index].strip())
                index += 1
            if record_lines:
                record = "".join(record_lines)
                if len(record) >= 100:
                    candidates.append(record)
                continue
        candidates.extend(re.findall(r"(?<![a-z])[acgtn]{100,}(?![a-z])", line, re.I))
    return max(candidates, key=len).upper() if candidates else None


def _matches(value, sequence):
    return isinstance(value, str) and value.upper() == sequence


def _finite(value):
    return type(value) in (int, float) and isfinite(value)


def _prediction_metrics(output):
    """Read scalar summaries in the Decima, gReLU and human Decima formats."""
    prediction = output.get("predictions")
    if isinstance(prediction, dict):
        if prediction.get("ok") is False or tool_call_error({"tool_output": prediction}):
            return {}
        output = prediction
    summary = output.get("summary") or {}
    if not isinstance(summary, dict):
        return {}
    if isinstance(summary.get("all_tracks"), dict):
        summary = summary["all_tracks"]
    metrics = {key: value for key, value in summary.items()
               if key in ("mean", "max", "min", "std") and _finite(value)}
    metrics.update({key: output[key] for key in ("mean", "max", "min", "std",
                                                "target_mean", "background_mean", "log_gap")
                    if _finite(output.get(key))})
    return metrics


@dataclass
class SequenceEvidence:
    source: dict = field(default_factory=dict)
    scoring_calls: list = field(default_factory=list)
    naturalness: float | None = None
    first_polygraph_row_matches: bool = False


def sequence_evidence(sequence, calls):
    """Read exact sequence matches from successful discovery and scoring calls."""
    evidence = SequenceEvidence()
    for call in calls:
        tool = _strip_mcp_prefix(call.get("tool_name", ""))
        if tool not in _DISCOVERY_ROWS and tool not in PREDICTION_TOOLS and tool not in _OOD_ROWS:
            continue
        if tool_call_error(call) is not None:
            continue
        output = parse_tool_output(call.get("tool_output"))
        if not output or output.get("ok") is False:
            continue
        reference = {"tool": tool}
        if call.get("tool_use_id"):
            reference["tool_use_id"] = call["tool_use_id"]
        if tool in _DISCOVERY_ROWS:
            rows = output.get(_DISCOVERY_ROWS[tool])
            if isinstance(rows, list) and not evidence.source:
                for index, row in enumerate(rows):
                    if (isinstance(row, dict) and not tool_call_error({"tool_output": row})
                            and _matches(row.get("sequence"), sequence)):
                        evidence.source = {**reference, "row_index": index}
                        break
            continue
        args = call.get("tool_input")
        args = args if isinstance(args, dict) else {}
        if tool in PREDICTION_TOOLS:
            if _matches(args.get("sequence"), sequence):
                metrics = _prediction_metrics(output)
                if metrics:
                    evidence.scoring_calls.append({**reference, "metrics": metrics})
            continue

        rows_key, index_key, metric = _OOD_ROWS[tool]
        rows, sequences = output.get(rows_key), args.get("sequences")
        if not isinstance(rows, list) or not rows:
            continue
        if tool == "polygraph_score" and isinstance(rows[0], dict) and _finite(rows[0].get(metric)):
            # The scalar copied by the legacy collector comes from this row.
            evidence.first_polygraph_row_matches = False
        if not isinstance(sequences, list):
            continue
        for position, row in enumerate(rows):
            if (not isinstance(row, dict) or not _finite(row.get(metric))
                    or tool_call_error({"tool_output": row})):
                continue
            # Older single-input results omitted sequence_id. Multiple inputs
            # require an explicit index even if output and input lengths agree.
            index = row.get(index_key, 0 if len(rows) == len(sequences) == 1 else None)
            if type(index) is not int or not (0 <= index < len(sequences)):
                continue
            if not _matches(sequences[index], sequence):
                continue
            evidence.scoring_calls.append({**reference, "input_index": index, "metrics": {metric: row[metric]}})
            if tool == "polygraph_score":
                evidence.naturalness = row[metric]
                if position == 0:
                    evidence.first_polygraph_row_matches = True
    return evidence
