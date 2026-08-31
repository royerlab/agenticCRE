#!/usr/bin/env python3
"""Emit the sweep's arm table. One line per run, in a fixed order.

The table is committed so the array index -> arm mapping is auditable after the
fact, and so the collector can compare the runs it found against the runs that
were meant to exist (silent truncation reads as full coverage).

    make_arms.py > arms.tsv
"""
from __future__ import annotations

BETA_LADDER = ("1", "2", "4", "6", "10", "20", "hard")
GRID_LEVELS = ("easy", "moderate", "hard")
# K3 is swept at a coarser ladder: it is a 4-arm sanity check on K>2, not part of
# the plateau decision (PLAN.md section 4.1).
K3_BETAS = ("1", "6", "20", "hard")
# Replication exists only to give the inconclusiveness rule (PLAN.md 4.5) a
# variance estimate. ISM is deterministic given its start, so the only variance
# available is across start sequences.
REPLICATION_BETAS = ("1", "6", "hard")
REPLICATION_STARTS = (1, 2)


def arms() -> list[tuple[str, str, int, str]]:
    rows: list[tuple[str, str, int, str]] = []
    for level in GRID_LEVELS:
        for beta in BETA_LADDER:
            rows.append((level, beta, 0, "grid"))
    for beta in K3_BETAS:
        rows.append(("k3", beta, 0, "k3"))
    for start in REPLICATION_STARTS:
        for beta in REPLICATION_BETAS:
            rows.append(("hard", beta, start, "replication"))
    return rows


if __name__ == "__main__":
    print("\t".join(["idx", "level", "beta", "start_index", "block"]))
    for i, (level, beta, start, block) in enumerate(arms(), start=1):
        print("\t".join([str(i), level, beta, str(start), block]))
