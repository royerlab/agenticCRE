"""Verify a fresh notochord plate against a released PDF and write its provenance."""

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys

import fitz
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HARNESS = ROOT / "analysis/manuscript-figs/harness"
sys.path.insert(0, str(HARNESS))
from provenance import Provenance


def pdf_fingerprint(path):
    with fitz.open(path) as document:
        if len(document) != 1:
            raise ValueError(f"Expected a one-page plate in {path}")
        page = document[0]
        dimensions = [round(n * 25.4 / 72, 3) for n in (page.rect.width, page.rect.height)]
        if dimensions != [165.9, 146.0]:
            raise ValueError(f"Unexpected page dimensions in {path}: {dimensions}")
        fonts = {font[3].split("+")[-1] for font in page.get_fonts()
                 if document.extract_font(font[0])[3]}
        if fonts != {"Avenir-Roman", "AvenirLight-Regular"}:
            raise ValueError(f"Unexpected embedded typefaces in {path}: {sorted(fonts)}")
        if sorted(document.embfile_names()) != ["notochord-16hpf.fasta", "notochord-atlas.pdf"]:
            raise ValueError(f"Unexpected attachments in {path}")
        pixels = page.get_pixmap(dpi=300, colorspace=fitz.csRGB, alpha=False)
        return {
            "page_mm": dimensions,
            "embedded_fonts": sorted(fonts),
            "text_utf8_sha256": sha256(page.get_text().encode("utf-8")).hexdigest(),
            "rgb_300dpi_pixels": [pixels.width, pixels.height],
            "rgb_300dpi_sha256": sha256(pixels.samples).hexdigest(),
            "attachment_sha256": {name: sha256(document.embfile_get(name)).hexdigest()
                                  for name in sorted(document.embfile_names())},
        }


def build_record(reference, rebuilt):
    if reference.samefile(rebuilt):
        raise ValueError("Supply the released plate and a separately generated plate")
    released = pdf_fingerprint(reference)
    candidate = pdf_fingerprint(rebuilt)
    differences = [key for key in released if candidate[key] != released[key]]
    if differences:
        raise ValueError(f"Rebuilt plate differs from the reference in {', '.join(differences)}")

    record = Provenance("notochord-report", title="A design report for a zebrafish notochord enhancer at 16 hpf")
    inputs = [
        (HERE / "render_report.py", "script", "Primary plate and attachments"),
        (HERE / "run_data.py", "script", "Archived Zebrahub data extraction and checks"),
        (HERE / "atlas.py", "script", "DanioCell matrix and atlas rendering"),
        (HERE / "rescore_heads.py", "script", "Upstream DanioCell inference"),
        (Path(__file__).resolve(), "script", "PDF comparison and record generation"),
        (HARNESS / "provenance.py", "script", "Shared provenance schema and input-hash checker"),
        (HERE / "data/notochord_run.json", "data", "Frozen July 3 run inputs for the CPU build"),
        (HERE / "data/daniocell_predictions.csv", "data", "Cached DanioCell predictions for all five inserts"),
        (HERE / "data/daniocell_provenance.json", "data", "GPU replay, checkpoint and reporter identity"),
        (HERE.parent / "scaffold-campaigns/sequences/notochord_final_sequences.fasta", "data", "Curated sequence cross-check"),
        (HERE.parent / "scaffold-campaigns/sequences/notochord_ranked.csv", "data", "Curated shortlist and alias cross-check"),
        (HERE.parent / "scaffold-campaigns/sequences/noto_temporal_daniocell.csv", "data", "Control predictions for the upstream GPU replay"),
        (HERE / "notochord-report-caption.tex", "data", "Caption delivered with the released plate"),
    ]
    for path, kind, note in inputs:
        if not path.is_file():
            raise FileNotFoundError(path)
        entry = record.script(path, repo=ROOT) if kind == "script" else record.data(path)
        entry.update(path=str(path.relative_to(ROOT)), note=note)
    paths = [asset["path"] for asset in record.record["assets"]]
    git = ["git", "-C", str(ROOT)]
    record.record["source"] = {
        "repository": "royerlab/agenticCRE",
        "commit": subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip(),
        "uncommitted_inputs": subprocess.check_output(
            git + ["status", "--porcelain", "--untracked-files=all", "--", *paths], text=True
        ).splitlines(),
    }
    record.record["environment"].update({key: version(key) for key in ("numpy", "pandas", "PyMuPDF")})
    faces = [Path(font_manager.findfont(face, fallback_to_default=False)) for face in ("Avenir Light", "Avenir")]
    record.record["environment"]["font_sha256"] = {font.name: sha256(font.read_bytes()).hexdigest() for font in faces}
    record.record["reference_pdf"] = {
        "filename": reference.name, "bytes": reference.stat().st_size,
        "sha256": sha256(reference.read_bytes()).hexdigest(), **released,
    }
    record.record["verified_rebuild_pdf"] = {
        "bytes": rebuilt.stat().st_size, "sha256": sha256(rebuilt.read_bytes()).hexdigest(),
    }
    record.assertion("Rebuild matches the reference in dimensions, embedded fonts, extracted text, "
                     "300 dpi RGB pixels, and the bytes of the embedded atlas and FASTA")
    record.caveat("PDF timestamps and identifiers can vary between builds.")
    return record.record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path, help="Released figure PDF")
    parser.add_argument("--rebuilt", required=True, type=Path, help="Independently rendered PDF")
    parser.add_argument("--output", type=Path, help="Write JSON here (default: stdout)")
    args = parser.parse_args()
    payload = json.dumps(build_record(args.reference, args.rebuilt), indent=2) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        sys.stdout.write(payload)


if __name__ == "__main__":
    main()
