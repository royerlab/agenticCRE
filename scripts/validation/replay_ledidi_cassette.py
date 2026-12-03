"""Replay one archived P1 or L2 optimizer run with the installed DanioDecima backend."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from agenticcre.construct import load_reporter_cassette
from agenticcre.data import paths

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/ledidi-cassette-objectives-2026-12-02"


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def replay(case, objective, output):
    import torch
    from agenticcre.sdk.tools.decima_tools import decima_predict
    from agenticcre.sdk.tools.ledidi_tools import ledidi_optimize

    archive = json.loads((ARCHIVE / "evidence.json").read_text())
    design = archive["cases"][case]
    settings = archive["settings"]
    if not torch.cuda.is_available():
        raise RuntimeError("This replay requires CUDA and the Zebrahub DanioDecima runtime.")
    directory = Path(paths.require("decima_checkpoint"))
    weights = next(iter(sorted(directory.rglob("*epoch*.ckpt"))), None)
    if weights is None or file_digest(weights) != archive["checkpoint"]["sha256"]:
        raise ValueError(f"The weights selected in {directory} do not match the archived checkpoint.")

    cassette = load_reporter_cassette(ARCHIVE / "input_reporter.fasta", "1-200", "pIGLET14a")
    if cassette.metadata["cassette_sha256"] != archive["reporter"]["input_cassette_sha256"]:
        raise ValueError("Input FASTA differs from the archived reporter.")
    output.mkdir(parents=True, exist_ok=False)
    # The original optimizer ran in a freshly seeded worker; model loading can consume RNG.
    torch.manual_seed(settings["torch_seed"])
    context = dict(target_celltype=design["target"], timepoint=design["stage"],
                   _reporter_cassette=cassette.to_env())
    result = ledidi_optimize(**context, objective_mode=objective,
                             n_restarts=settings["n_restarts"], max_iter=settings["iterations"],
                             output_csv=str(output / "history.csv"))
    candidate = result["best_sequence"]
    optimized = cassette.with_element(candidate)
    if result["optimized_cassette_sequence"] != optimized or result["objective_mode"] != objective:
        raise ValueError("Optimizer result does not match the reporter or requested objective.")
    if not result["scores_are_measurements"]:
        raise ValueError(f"Optimizer score guard fired: {result['score_guard']}")

    predictions = {}
    for name, element, score_key in (("start", cassette.element, "start_score"),
                                     ("final", candidate, "best_score")):
        prediction = decima_predict(sequence=element, **context)
        for record in (result, prediction):
            if (record["reporter_cassette"] != cassette.metadata
                    or record["checkpoint_provenance"] != {"source": "loaded_file", "path": str(weights.resolve())}):
                raise ValueError(f"Checkpoint or reporter mismatch on {name} rescore.")
        target, background = prediction["target_mean"], prediction["background_mean"]
        simple = target - background
        epsilon = settings["canonical_log_gap_epsilon"]
        log_gap = math.log(target + epsilon) - math.log(background + epsilon)
        score = log_gap if objective == "log_gap" else simple
        if not (math.isclose(log_gap, prediction["log_gap"], abs_tol=1e-5)
                and math.isclose(score, result[score_key], abs_tol=1e-5)):
            raise ValueError(f"Independent {name} score disagrees with the optimizer.")
        predictions[name] = {"target": target, "mean_background": background,
                             "simple": simple, "log_gap": log_gap}

    digest = hashlib.sha256(optimized.encode("ascii")).hexdigest()
    reference = design["arms"][objective]["export"]["cassette_sha256"]
    receipt = {
        "case": case, "target": design["target"], "stage": design["stage"], "objective": objective,
        "log_gap_epsilon": epsilon, "scores": predictions, "iterations": result["iterations"],
        "seed": settings["torch_seed"], "edits": result["num_edits"],
        "protected_bp": len(optimized) - len(candidate), "input_cassette_sha256": cassette.metadata["cassette_sha256"],
        "export_sha256": digest, "matches_archived_export": digest == reference,
        "checkpoint_sha256": archive["checkpoint"]["sha256"], "gpu": torch.cuda.get_device_name(),
    }
    (output / "optimized_cassette.fasta").write_text(f">{case}_{objective}\n{optimized}\n")
    (output / "replay.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("P1", "L2"), required=True)
    parser.add_argument("--objective", choices=("simple", "log_gap"), required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory for this run")
    args = parser.parse_args()
    replay(args.case, args.objective, args.output)
