#!/usr/bin/env python
"""Read-only verification of registry minP-to-FP spacer against GenBank maps.

Requires Biopython >=1.80 (included in the project dev extra).
Usage: python scripts/constructs/verify_reporter_maps.py /path/to/constructs
Prints a JSON evidence manifest; exits nonzero on ambiguous or mismatched parts.
Does not interpret feature labels as evidence of a transcription start site.
"""
import argparse
import hashlib
import json
from pathlib import Path

from Bio import SeqIO
from agenticcre.construct import build_scaffold


def verify_maps(directory):
    scaffold = build_scaffold()
    rows = []
    paths = sorted(Path(directory).glob("*.gb"))
    if not paths:
        raise ValueError("No GenBank maps found")
    for path in paths:
        seq = str(SeqIO.read(path, "genbank").seq).upper()
        mp = scaffold.minimal_promoter_seq
        fp = scaffold.fp.sequence
        if seq.count(fp) != 1 or seq.count(mp) > 1:
            raise ValueError(f"{path.name}: missing/ambiguous exact registry parts")
        promoter_start = seq.find(mp)
        fp_start = seq.find(fp)
        spacer = None
        if promoter_start >= 0:
            spacer = seq[promoter_start + len(mp):fp_start]
            if spacer != scaffold.leader:
                raise ValueError(f"{path.name}: minP-to-FP spacer {spacer!r} != {scaffold.leader!r}")
        rows.append(dict(
            file=path.name,
            file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            minp_start_1based=promoter_start + 1 if promoter_start >= 0 else None,
            minp_end_1based=promoter_start + len(mp) if promoter_start >= 0 else None,
            fp_start_1based=fp_start + 1,
            spacer=spacer,
        ))
    if not any(row["spacer"] for row in rows):
        raise ValueError("No map contains the registry minimal promoter")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_maps(args.directory), indent=2))
