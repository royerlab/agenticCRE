"""Reproduce the two shipped ENCODE background sequence panels.

Requires Biopython (tested with 1.85). From the repository root run
python scripts/build_mammalian_cre_references.py --cache-dir /path/to/cache
The four public source downloads occupy about 1.6 GB, only at build time.
"""
import argparse
import csv
import gzip
import hashlib
import heapq
import io
import json
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

from Bio import SeqIO


REFERENCE_DIR = Path(__file__).resolve().parents[1] / "data" / "references"
PROVENANCE = REFERENCE_DIR / "mammalian_cre_catalog_provenance.json"
CLASS_COUNTS = {"dELS": 3600, "PLS": 900}
WINDOW = 200


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def cached_input(cache_dir, source):
    path = cache_dir / source["url"].rsplit("/", 1)[1]
    if path.exists():
        if sha256(path) != source["sha256"]:
            raise ValueError(f"Cached file does not match its pinned SHA-256: {path}")
        return path
    with tempfile.TemporaryDirectory(dir=cache_dir) as staging_dir:
        temp = Path(staging_dir) / path.name
        with urlopen(source["url"], timeout=120) as response, temp.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        if sha256(temp) != source["sha256"]:
            raise ValueError(f"SHA-256 mismatch for downloaded file: {source['url']}")
        temp.replace(path)
    return path


def ranked_intervals(catalog, chromosomes, label):
    with gzip.open(catalog, "rt", encoding="ascii") as bed:
        for line in bed:
            chrom, start, end, _, accession, cre_class = line.rstrip().split("\t")
            if chrom in chromosomes and cre_class == label:
                rank = hashlib.sha256(accession.encode("ascii")).digest()
                yield rank, accession, chrom, int(start), int(end), cre_class


def build(spec, catalog, assembly):
    chromosomes = {"chrX", "chrY"} | {f"chr{i}" for i in range(1, spec["autosomes"] + 1)}
    rows = []
    seen = set()
    with assembly.open("rb") as handle:
        genome = SeqIO.parse(handle, "twobit")
        for label, quota in CLASS_COUNTS.items():
            # The slack supplies the next ranked interval after an ambiguity,
            # chromosome boundary, or exact duplicate. Fail if the quota is unmet.
            pool = heapq.nsmallest(2 * quota, ranked_intervals(catalog, chromosomes, label))
            count = 0
            for rank, accession, chrom, source_start, source_end, cre_class in pool:
                start = (source_start + source_end) // 2 - WINDOW // 2
                end = start + WINDOW
                record = genome[chrom]
                if start < 0 or end > len(record):
                    continue
                sequence = str(record.seq[start:end]).upper()
                if len(sequence) != WINDOW or set(sequence) - set("ACGT") or sequence in seen:
                    continue
                seen.add(sequence)
                rows.append((
                    rank, chrom, start, end, accession, source_start, source_end,
                    cre_class, sequence,
                ))
                count += 1
                if count == quota:
                    break
            if count != quota:
                raise ValueError(f"Found {count} eligible {label} intervals, expected {quota}")
    return sorted(rows)


def write_reference(rows, species, spec, output_dir):
    sequences = io.StringIO()
    metadata = io.StringIO()
    writer = csv.writer(metadata, lineterminator="\n")
    writer.writerow([
        "chrom", "start", "end", "ccre_accession", "ccre_start", "ccre_end", "ccre_class",
    ])
    for _, chrom, start, end, accession, source_start, source_end, cre_class, sequence in rows:
        sequences.write(f"{sequence}\treference\n")
        writer.writerow([chrom, start, end, accession, source_start, source_end, cre_class])

    outputs = {
        f"{species}_cre_catalog_reference.tsv": sequences.getvalue().encode("ascii"),
        f"{species}_cre_catalog_reference_metadata.csv": metadata.getvalue().encode("ascii"),
    }
    for name, content in outputs.items():
        if hashlib.sha256(content).hexdigest() != spec["outputs"][name]:
            raise ValueError(f"Rebuilt output does not match its pinned SHA-256: {name}")
    for name, content in outputs.items():
        (output_dir / name).write_bytes(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=REFERENCE_DIR)
    args = parser.parse_args()
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    provenance = json.loads(PROVENANCE.read_text())
    for species, spec in provenance["species"].items():
        catalog = cached_input(args.cache_dir, spec["catalog"])
        assembly = cached_input(args.cache_dir, spec["sequence_source"])
        rows = build(spec, catalog, assembly)
        write_reference(rows, species, spec, args.output_dir)
        print(f"{species}: verified {len(rows)} sequences")


if __name__ == "__main__":
    main()
