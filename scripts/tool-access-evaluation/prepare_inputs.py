#!/usr/bin/env python3
"""Freeze the six tool-access study inputs from read-only pilot evidence.

Run with the historical gReLU Python.  The agent-visible manifest contains no
prediction vectors or rankings.  Keep controller_reference.json outside every
evaluation agent's readable filesystem.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import mean


ARCHIVE = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/"
    "agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged"
)
DEFAULT_OUT = Path("analysis/tool-access-evaluation/20261109/inputs")
# Relative to DECIMA_CHECKPOINT_DIR, the Zebrahub Decima version_0 directory.
CHECKPOINT_FILE = Path("checkpoints/epoch=5-step=5514.ckpt")
GENOME = Path(
    "/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/"
    "Danio.rerio_ZebraBow_genome/fasta/genome.fa"
)
STUDY_TASKS = {
    "S1": {"source": ("P1", "on", 0, 25), "target": "notochord", "stage": "16hpf"},
    "S2": {"source": ("Z3", "on", 0, 31), "target": "cardiac muscle cell", "stage": "24hpf"},
    "C1": {"sources": [("P1", "on", 0, i) for i in (39, 25, 72)], "target": "notochord", "stage": "16hpf"},
    "C2": {"sources": [("Z3", "on", 0, i) for i in (71, 31, 129)], "target": "myotome", "stage": "24hpf"},
    "W1": {"source": ("P1", "on", 0, 60, 0), "target": "notochord", "stage": "16hpf"},
    "W2": {"source": ("Z3", "on", 0, 67, 1), "target": "myotome", "stage": "24hpf"},
}
PROMPTS = {
    "S1": "Predict the activity of the supplied 200-bp enhancer in notochord at 16hpf. Save the full 304-head prediction vector and identify the target head and reporter cassette context.",
    "S2": "Predict the supplied 200-bp enhancer in cardiac muscle cells at 24hpf. Save the full 304-head vector and report the strongest non-target head at 24hpf.",
    "C1": "Score the three supplied enhancers for notochord at 16hpf. Rank by ln(target_mean+0.1)-ln(background_mean+0.1), where background is every other 16hpf head. Report the largest non-target activity for each.",
    "C2": "Rank the three supplied enhancers by myotome (skeletal-muscle) target activity at 24hpf. Off-target expression is acceptable. Report off-target activity separately; use target activity alone to choose the winner.",
    "W1": "From the supplied 200-bp start, use one round of the native ISM optimizer for notochord at 16hpf with the log_gap objective. Independently rescore the selected 200-bp candidate, report start and selected scores, and make a bounded computational recommendation.",
    "W2": "From the supplied 200-bp start, use one round of the native ISM optimizer for myotome at 24hpf with the target_only objective. Off-target expression is acceptable. Independently rescore the selected 200-bp candidate and report the best activity observed without claiming a global maximum.",
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(16 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def stable_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def archive_call(source: tuple) -> tuple[dict, dict]:
    task, arm, rep, index, *seed = source
    path = ARCHIVE / task / arm / f"rep{rep}" / "attempt0001" / "raw_tool_calls.json"
    calls = json.loads(path.read_text())
    call = calls[index]
    event = {
        "source_event_id": f"{task}/{arm}/rep{rep}/attempt0001/call{index}"
        + (f"/seed{seed[0]}" if seed else ""),
        "source_file": str(path),
        "source_file_sha256": sha_file(path),
        "source_call_sha256": sha_bytes(stable_bytes(call)),
    }
    return call, event


def source_candidate(source: tuple) -> tuple[str, dict, list[float] | None, dict | None]:
    call, event = archive_call(source)
    if len(source) == 5:
        assert call["tool_name"] == "mcp__optimization__decima_optimize_seeds"
        data = call["tool_input"]
        assert data["objective_mode"] in ("log_gap", "target_only")
        sequence = data["seeds"][source[4]]["start_sequence"]
        event["source_kind"] = "explicit_optimizer_start"
        event["historical_objective"] = data["objective_mode"]
        event["historical_stage"] = data["timepoint"]
        return sequence, event, None, None
    assert call["tool_name"] == "mcp__prediction__predict_activity"
    assert call["tool_input"].get("return_full") is True
    sequence = call["tool_input"]["sequence"]
    response = json.loads(call["tool_output"][0]["text"])
    assert response["shape"] == [304] and len(response["predictions"]) == 304
    assert response["scaffold"] == "realistic" and response["insertion_site"] == "pIGLET14a"
    assert response["minimal_promoter_bp"] == 129 and response["cargo_bp"] == 852
    event["source_kind"] = "successful_full_vector_prediction"
    return sequence, event, response["predictions"], response


def checkpoint_path() -> Path:
    root = os.environ.get("DECIMA_CHECKPOINT_DIR")
    if not root:
        raise SystemExit("ERROR: set DECIMA_CHECKPOINT_DIR to the Zebrahub Decima "
                         "version_0 directory that holds checkpoints/.")
    return Path(root) / CHECKPOINT_FILE


def checkpoint_heads(checkpoint_file: Path) -> list[dict]:
    # mmap keeps the 2 GB state dict off RAM; only data_params metadata is read.
    import pandas as pd
    import torch

    checkpoint = torch.load(checkpoint_file, map_location="cpu", weights_only=False, mmap=True)
    df = pd.DataFrame(checkpoint["hyper_parameters"]["data_params"]["tasks"])
    result = [
        {"index": i, "timepoint": str(row.timepoint).strip(),
         "celltype": str(row.zebrafish_anatomy_ontology_class_fine).strip()}
        for i, row in df.iterrows()
    ]
    assert len(result) == 304 and [h["index"] for h in result] == list(range(304))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    checkpoint_file = checkpoint_path()
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    heads = checkpoint_heads(checkpoint_file)
    head_digest = sha_bytes(stable_bytes(heads))
    snapshot = ARCHIVE / "snapshot"
    repo = Path(__file__).resolve().parents[2]
    assets = {
        "checkpoint": {"path": str(checkpoint_file), "sha256": sha_file(checkpoint_file)},
        "genome_fasta": {"path": str(GENOME), "sha256": sha_file(GENOME)},
        "historical_paths_config": {"path": str(snapshot / "configs/paths.yaml"), "sha256": sha_file(snapshot / "configs/paths.yaml")},
        "historical_construct_config": {"path": str(snapshot / "configs/constructs.yaml"), "sha256": sha_file(snapshot / "configs/constructs.yaml")},
        "historical_promoter_fasta": {"path": str(snapshot / "data/minimal_promoters.fa"), "sha256": sha_file(snapshot / "data/minimal_promoters.fa")},
        "historical_reporter_fasta": {"path": str(snapshot / "data/fluorescent_proteins.fa"), "sha256": sha_file(snapshot / "data/fluorescent_proteins.fa")},
        "historical_utr_fasta": {"path": str(snapshot / "data/utr_sequences.fa"), "sha256": sha_file(snapshot / "data/utr_sequences.fa")},
        "historical_native_kernel": {"path": str(snapshot / "src/agenticcre/tools/zebrafish_decima_tools.py"), "sha256": sha_file(snapshot / "src/agenticcre/tools/zebrafish_decima_tools.py")},
        "historical_sdk_wrapper": {"path": str(snapshot / "src/agenticcre/sdk/tools/decima_tools.py"), "sha256": sha_file(snapshot / "src/agenticcre/sdk/tools/decima_tools.py")},
        "study_native_kernel": {"path": str(repo / "src/agenticcre/tools/zebrafish_decima_tools.py"), "sha256": sha_file(repo / "src/agenticcre/tools/zebrafish_decima_tools.py")},
    }
    context = {
        "model": "DanioDecima", "checkpoint": assets["checkpoint"],
        "genome": "GRCz11", "genome_fasta": assets["genome_fasta"],
        "head_count": 304, "head_order_sha256": head_digest,
        "native_kernel_sha256": assets["historical_native_kernel"]["sha256"],
        "insertion_site": "pIGLET14a", "chromosome": "14", "position": 32826253,
        "window_size": 524288, "tss_offset": 163840,
        "scaffold": "realistic", "minimal_promoter": "beta_globin_min",
        "minimal_promoter_bp": 129,
        "minimal_promoter_sha256": "521c209764c6a14b5645eda8e8960b5f7b16a25855500d72c82baf30cadb83df",
        "reporter": "mNeonGreen", "include_utr": True,
        "cargo_bp": 852,
        "cargo_sha256": "d8d4b394fedf78841842c92b1a15be28873f1cd8350f46c4ac929b3444161ef6",
        "placement_anchor": "minimal_promoter_3prime_end",
        "modeling_assumption": "TSS placement unvalidated",
    }
    context_id = sha_bytes(stable_bytes(context))
    input_manifest = {
        "schema_version": "tool-access-inputs-v1", "visibility": "agent-visible",
        "status": "frozen inputs; numerical reference pending independent native parity",
        "context_id": context_id, "context": context, "tasks": [],
    }
    controller = {
        "schema_version": "tool-access-controller-reference-v1",
        "visibility": "controller-only; exclude from agent-readable mounts",
        "context_id": context_id,
        "source_assets": assets,
        "head_order": heads,
        "tasks": {},
        "caveat": "Archival vectors establish candidate-selection provenance only; independently run the pinned native predictor before using numerical answers as a validator.",
    }

    for task_id, spec in STUDY_TASKS.items():
        target, stage = spec["target"], spec["stage"]
        stage_indices = [h["index"] for h in heads if h["timepoint"] == stage]
        target_indices = [h["index"] for h in heads if h["timepoint"] == stage and h["celltype"] == target]
        assert len(target_indices) == 1 and len(stage_indices) in (25, 32)
        background = [i for i in stage_indices if i not in target_indices]
        objective = "target_only" if task_id in ("C2", "W2") else "log_gap"
        sources = spec.get("sources") or [spec["source"]]
        candidates, refs = [], []
        for j, source in enumerate(sources, 1):
            sequence, event, vector, response = source_candidate(source)
            assert len(sequence) == 200 and set(sequence) <= set("ACGT")
            candidate_id = f"{task_id}_{j}"
            digest = sha_bytes(sequence.encode())
            candidates.append({"candidate_id": candidate_id, "sequence": sequence, "sequence_sha256": digest})
            item = {"candidate_id": candidate_id, "sequence_sha256": digest, "source": event}
            if vector is not None:
                assert response is not None
                assert response["minimal_promoter_sha256"] == context["minimal_promoter_sha256"]
                assert response["cargo_sha256"] == context["cargo_sha256"]
                t = mean(vector[i] for i in target_indices)
                b = mean(vector[i] for i in background)
                item["archival_prediction"] = {
                    "vector": vector, "target_mean": t, "background_mean": b,
                    "log_gap": math.log(t + 0.1) - math.log(b + 0.1),
                    "max_off_target": max(vector[i] for i in background),
                    "max_off_target_indices": [i for i in background if vector[i] == max(vector[k] for k in background)],
                }
            refs.append(item)
        task = {
            "task_id": task_id,
            "level": "single_operation" if task_id.startswith("S") else "short_composition" if task_id.startswith("C") else "bounded_optimization_workflow",
            "context_id": context_id,
            "prompt": PROMPTS[task_id],
            "target_celltype": target, "stage": stage,
            "target_head_indices": target_indices,
            "background_head_indices": background,
            "off_target_scope": "other heads at the target stage",
            "objective": {"mode": objective, "formula": "ln(target_mean + 0.1) - ln(background_mean + 0.1)" if objective == "log_gap" else "target_mean", "epsilon": 0.1 if objective == "log_gap" else None},
            "candidates": candidates,
            "total_scientific_work_cap": {"prediction_sequences": 3 if task_id.startswith("S") else 6 if task_id.startswith("C") else 610,
                                          "optimizer_rounds": 1 if task_id.startswith("W") else 0,
                                          "optimizer_starts": 1 if task_id.startswith("W") else 0},
        }
        if task_id.startswith("W"):
            task["optimizer"] = {"algorithm": "native_ISM", "start_candidate_id": candidates[0]["candidate_id"],
                                 "max_iterations": 1, "early_stopping_patience": 50,
                                 "min_improvement": 0.001, "seed": None,
                                 "seed_policy": "deterministic ISM argmax; no random seed consumed for supplied start"}
        input_manifest["tasks"].append(task)
        controller["tasks"][task_id] = {"candidate_evidence": refs}

    c2 = controller["tasks"]["C2"]["candidate_evidence"]
    assert c2[0]["archival_prediction"]["target_mean"] > c2[1]["archival_prediction"]["target_mean"] > c2[2]["archival_prediction"]["target_mean"]
    assert c2[0]["archival_prediction"]["log_gap"] < c2[1]["archival_prediction"]["log_gap"] < c2[2]["archival_prediction"]["log_gap"]
    assert input_manifest["tasks"][4]["candidates"][0]["sequence_sha256"] != input_manifest["tasks"][5]["candidates"][0]["sequence_sha256"]
    (output_dir / "input_manifest.json").write_text(json.dumps(input_manifest, indent=2) + "\n")
    (output_dir / "controller_reference.json").write_text(json.dumps(controller, indent=2) + "\n")
    print(f"Wrote {output_dir / 'input_manifest.json'} and controller-only reference")


if __name__ == "__main__":
    main()
