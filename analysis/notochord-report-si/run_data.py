"""Read the July 3 notochord run and reconcile its curated FASTA with model inputs."""

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean


SESSION = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/"
    "notochord_16hpf/piglet14a_minP_mNG_job_34667012/session_20260703_105455_2e82a7ed"
)
CURATED = Path(__file__).resolve().parents[1] / "scaffold-campaigns" / "sequences"
SNAPSHOT = Path(__file__).resolve().parent / "data" / "notochord_run.json"
NATIVE_FILES = ("metadata.json", "master_report.json", "ml_prediction_report.json", "final_sequences.fasta")


def read_fasta(path):
    records = {}
    record_id = None
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            record_id = line[1:].split()[0]
            if record_id in records:
                raise ValueError(f"Duplicate FASTA ID {record_id} in {path}")
            records[record_id] = ""
        elif line.strip():
            if record_id is None:
                raise ValueError(f"Missing FASTA header in {path}")
            records[record_id] += line.strip().upper()
    return records


def unique_designs(rows, shortlist):
    unique = {}
    for row in sorted((r for r in rows if r["source"] == "ism"), key=lambda r: -r["log_gap"]):
        insert = row["sequence"]
        if insert in unique:
            representative = unique[insert]
            if shortlist[row["id"]]["duplicate_of"] != representative["id"]:
                raise ValueError(f"Unexpected duplicate insert for {row['id']}")
            representative["aliases"].append(row["id"])
        else:
            unique[insert] = dict(row, aliases=[])
    if len(unique) != 5:
        raise ValueError("Expected five distinct designed inserts")
    return list(unique.values())


def load_run(session_dir=SESSION, curated_dir=CURATED):
    """Return native master-report scores, named 16 hpf heads, and unique inserts."""
    session_dir, curated_dir = Path(session_dir), Path(curated_dir)
    metadata = json.loads((session_dir / "metadata.json").read_text())
    report = json.loads((session_dir / "master_report.json").read_text())
    ml = json.loads((session_dir / "ml_prediction_report.json").read_text())
    meta = ml["meta"]
    if metadata["status"] != "completed" or report["user_goal"] != metadata["goal"]:
        raise ValueError("The master report and the completed session must have the same prompt")
    if (meta["celltype"], meta["timepoint"], meta["element_length_bp"]) != ("notochord", "16hpf", 200):
        raise ValueError("Unexpected design goal")

    fasta_path = curated_dir / "notochord_final_sequences.fasta"
    fasta = read_fasta(fasta_path)
    with (curated_dir / "notochord_ranked.csv").open(newline="") as stream:
        shortlist = {row["id"]: row for row in csv.DictReader(stream)}
    candidates = {r["id"]: r for r in ml["endogenous_predictions"] + ml["ism_designs"]}
    ranked = report["ranked_candidates"]
    ism_ids = {r["id"] for r in ml["ism_designs"]}
    if len(candidates) != 21 or len(ranked) != 21 or {r["seq_id"] for r in ranked} != candidates.keys():
        raise ValueError("Mismatch between the ML report and the 21 ranked candidate records")
    if len(ism_ids) != 6 or set(fasta) != ism_ids or set(shortlist) != ism_ids:
        raise ValueError("Mismatch between the six ISM records and the curated FASTA or shortlist")

    rows = []
    for result in ranked:
        seq_id = result["seq_id"]
        prediction = candidates[seq_id]
        sequence = prediction["sequence"].upper()
        is_design = seq_id in ism_ids
        if len(sequence) != 200 or set(sequence) - set("ACGT"):
            raise ValueError(f"Invalid 200 bp sequence for {seq_id}")
        if is_design and sequence != fasta[seq_id]:
            raise ValueError(f"Curated FASTA and native ML sequence disagree for {seq_id}")
        target, background = result["target_mean"], result["background_mean"]
        if (target, background) != (prediction["target_mean"], prediction["background_mean"]):
            raise ValueError(f"Master report and ML report disagree for {seq_id}")
        profile = prediction["background_profile"]
        off = {head["celltype"]: head["activity"] for head in profile}
        if (len(off) != 24 or len(profile) != 24 or "notochord" in off
                or any(h["timepoint"] != "16hpf" for h in profile)
                or not math.isclose(mean(off.values()), background, abs_tol=1e-6)):
            raise ValueError(f"Invalid 16 hpf background profile for {seq_id}")
        if rows and off.keys() != rows[0]["offtargets"].keys():
            raise ValueError(f"Different set of off-target cell types for {seq_id}")
        score = math.log((target + 0.1) / (background + 0.1))
        if not math.isclose(score, result["log_gap"], abs_tol=1e-12):
            raise ValueError(f"Master-report specificity disagrees with activity for {seq_id}")
        row = {
            "id": seq_id, "source": result["source"], "seed_source": prediction["source"],
            "sequence": sequence, "sha256": hashlib.sha256(sequence.encode("ascii")).hexdigest(),
            "target_mean": target, "background_mean": background, "log_gap": result["log_gap"],
            "offtargets": off, "worst_offtarget": max(off, key=off.get),
            "passes_50pct": max(off.values()) <= 0.5 * target,
            "warm_start_id": prediction.get("warm_start_id"), "aliases": [],
        }
        if is_design:
            curated = shortlist[seq_id]
            if row["passes_50pct"] != (curated["passes_50pct"] == "True"):
                raise ValueError(f"Off-target threshold disagrees with curated shortlist for {seq_id}")
            row["curated_verdict"] = curated["verdict"]
        rows.append(row)

    return {
        "session_id": metadata["session_id"], "session_dir": session_dir,
        "prompt": metadata["goal"], "prompt_excerpt": metadata["goal"].partition(". ")[0] + ".",
        "start_time": metadata["start_time"], "end_time": metadata["end_time"],
        "orchestrator": metadata["model"], "model": meta["model"], "reporter": meta["reporter"],
        "assembly": meta["assembly"], "target": meta["celltype"], "timepoint": meta["timepoint"],
        "rows": rows, "designs": unique_designs(rows, shortlist), "final_picks": report["final_picks"],
        "fasta_path": fasta_path, "native_fasta_bytes": (session_dir / "final_sequences.fasta").stat().st_size,
    }


def snapshot_from_archive(session_dir=SESSION, curated_dir=CURATED):
    """Project only the plotted values from the verified July reports."""
    session_dir = Path(session_dir)
    run = load_run(session_dir, curated_dir)
    if run["session_id"] != "2e82a7ed":
        raise ValueError("Expected the July 3 notochord design session 2e82a7ed")
    keys = ("id", "source", "target_mean", "background_mean", "log_gap")
    rows = []
    for record in run["rows"]:
        row = {key: record[key] for key in keys}
        if record["source"] == "ism":
            # The curated campaign FASTA supplies the insert bases for the CPU build.
            row.update(sha256=record["sha256"], offtargets=record["offtargets"])
        rows.append(row)
    return {
        "session_id": run["session_id"], "session_dir": str(SESSION),
        "native_sha256": {name: hashlib.sha256((session_dir / name).read_bytes()).hexdigest()
                          for name in NATIVE_FILES},
        "prompt_excerpt": run["prompt_excerpt"], "rows": rows,
    }


def load_cached_run(path=SNAPSHOT, curated_dir=CURATED):
    """Restore the plotting inputs using repository files only."""
    data = json.loads(Path(path).read_text())
    curated_dir = Path(curated_dir)
    fasta = read_fasta(curated_dir / "notochord_final_sequences.fasta")
    with (curated_dir / "notochord_ranked.csv").open(newline="") as stream:
        shortlist = {row["id"]: row for row in csv.DictReader(stream)}
    rows = data["rows"]
    ids = {r["id"] for r in rows}
    design_ids = {r["id"] for r in rows if r["source"] == "ism"}
    if (len(rows) != 21 or len(ids) != 21 or len(design_ids) != 6 or design_ids != set(fasta)
            or design_ids != set(shortlist) or {r["source"] for r in rows} != {"endogenous", "ism"}):
        raise ValueError("Cached candidate records disagree with the curated campaign")
    cell_types = set(next(r["offtargets"] for r in rows if r["source"] == "ism"))
    for row in rows:
        seq_id, target, background = row["id"], row["target_mean"], row["background_mean"]
        score = math.log((target + 0.1) / (background + 0.1))
        if not math.isclose(score, row["log_gap"], abs_tol=1e-12):
            raise ValueError(f"Cached target and background disagree with the specificity of {seq_id}")
        if row["source"] == "ism":
            sequence, off = fasta[seq_id], row["offtargets"]
            if (len(sequence) != 200 or set(sequence) - set("ACGT") or
                    hashlib.sha256(sequence.encode("ascii")).hexdigest() != row["sha256"]):
                raise ValueError(f"Curated FASTA and archived sequence disagree for {seq_id}")
            passed = max(off.values()) <= 0.5 * target
            if (len(off) != 24 or "notochord" in off or set(off) != cell_types
                    or not math.isclose(mean(off.values()), background, abs_tol=1e-6)
                    or passed != (shortlist[seq_id]["passes_50pct"] == "True")):
                raise ValueError(f"Cached off-target predictions disagree for {seq_id}")
            row.update(sequence=sequence, passes_50pct=passed)
    return {"prompt_excerpt": data["prompt_excerpt"], "rows": rows, "designs": unique_designs(rows, shortlist)}


def write_fasta(data, path):
    """Write one authenticated record per distinct design, in master-report specificity order."""
    parts = []
    for row in data["designs"]:
        alias = f" alias={','.join(row['aliases'])}" if row["aliases"] else ""
        parts.append(f">{row['id']} zebrafish_notochord_16hpf length=200{alias}")
        parts.extend(row["sequence"][i:i + 80] for i in range(0, 200, 80))
    path = Path(path)
    path.write_text("\n".join(parts) + "\n")
    if read_fasta(path) != {r["id"]: r["sequence"] for r in data["designs"]}:
        raise ValueError("Written FASTA differs from authenticated designs")
    return path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Audit or refresh the CPU plotting inputs from the July archive.")
    parser.add_argument("action", choices=["check", "write"])
    parser.add_argument("--session-dir", type=Path, default=SESSION)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    args = parser.parse_args()
    snapshot = snapshot_from_archive(args.session_dir)
    if args.action == "write":
        args.snapshot.write_text(json.dumps(snapshot, indent=2) + "\n")
    elif json.loads(args.snapshot.read_text()) != snapshot:
        raise SystemExit(f"Archived inputs differ from {args.snapshot}")
    print(f"{args.action}: {args.snapshot}")
