#!/usr/bin/env python3
"""Generate the 5 shared random start sequences for the SI-3 replication.

All 25 runs (5 methods x 5 starts) read these sequences, so any difference
between methods is attributable to the optimizer and not to the start.

Random starts ONLY. Mixing random and endogenous starts triples the ISM spread
(SD 0.0147 -> 0.0405 on ``sequences/ism_seed_distribution.csv``) and would
re-manufacture the "unresolvable" verdict this experiment exists to test.
See the design spec, section 4.

Reproducibility. ``numpy.random.default_rng(MASTER_SEED)`` (PCG64) draws all
five sequences in one pass, uniform over ACGT, 200 bp each. Re-running this
script rewrites a byte-identical FASTA; ``--check`` verifies that without
writing. The SHA-256 of the FASTA is recorded in the header of the file itself
and printed here.

    python make_start_sequences.py            # write the FASTA
    python make_start_sequences.py --check    # verify the committed FASTA
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FASTA_PATH = HERE / "sequences" / "si3_start_sequences.fasta"

MASTER_SEED = 20260812          # the design-spec date; arbitrary but fixed
N_STARTS = 5
ELEMENT_LENGTH = 200
ALPHABET = np.array(list("ACGT"))


def generate_starts() -> list[str]:
    """Draw the five 200 bp starts from one seeded PCG64 stream."""
    rng = np.random.default_rng(MASTER_SEED)
    draws = rng.integers(0, 4, size=(N_STARTS, ELEMENT_LENGTH))
    return ["".join(ALPHABET[row]) for row in draws]


def render_fasta(seqs: list[str]) -> str:
    """Render the FASTA body (no checksum header) for the given sequences."""
    lines = []
    for i, seq in enumerate(seqs):
        lines.append(
            f">s{i} si3_replication start_index={i} length={len(seq)} "
            f"rng=numpy.default_rng master_seed={MASTER_SEED}"
        )
        for j in range(0, len(seq), 60):
            lines.append(seq[j:j + 60])
    return "\n".join(lines) + "\n"


def read_fasta(path: Path) -> list[str]:
    """Read sequences from a FASTA, in file order, ignoring comment lines."""
    seqs: list[str] = []
    cur: list[str] = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith(">"):
            if cur:
                seqs.append("".join(cur))
            cur = []
        else:
            cur.append(line)
    if cur:
        seqs.append("".join(cur))
    return seqs


def sha256_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="verify the committed FASTA instead of writing it")
    args = ap.parse_args(argv)

    seqs = generate_starts()
    assert len(seqs) == N_STARTS
    assert all(len(s) == ELEMENT_LENGTH for s in seqs)
    assert len(set(seqs)) == N_STARTS, "start sequences must be distinct"
    body = render_fasta(seqs)
    digest = sha256_of(body)

    if args.check:
        if not FASTA_PATH.exists():
            print(f"MISSING {FASTA_PATH}")
            return 1
        on_disk = FASTA_PATH.read_text()
        ok = on_disk == body
        print(f"regenerated sha256 {digest}")
        print(f"on-disk     sha256 {sha256_of(on_disk)}")
        print("MATCH" if ok else "MISMATCH")
        return 0 if ok else 1

    FASTA_PATH.parent.mkdir(parents=True, exist_ok=True)
    FASTA_PATH.write_text(body)
    print(f"wrote {FASTA_PATH}")
    print(f"sha256 {digest}")
    for i, seq in enumerate(seqs):
        gc = (seq.count("G") + seq.count("C")) / len(seq)
        print(f"  s{i}  len={len(seq)}  GC={gc:.3f}  {seq[:30]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
