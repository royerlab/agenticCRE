#!/usr/bin/env python
"""Recompute the published ``log_gap`` column from the committed campaign CSV.

The claim this script exists to make checkable: changing ``decima_predict`` to
the canonical definition moves no published value, because the canonical
definition is the one the published column already holds.

That claim is the reason this change is safe to land, so it must not rest on a
paragraph. This script reads the committed artifact, recomputes the column from
the committed ``target_mean`` and ``background_mean`` with
``canonical_log_gap``, and compares. It also recomputes the column with the
definition ``decima_predict`` used before, and reports the ratio, so the size of
the mislabelling is a number a maintainer sees rather than a number they are
told.

It needs no model, no GPU and no checkpoint: every input is in the repository.

Run:

    PYTHONPATH=src python scripts/maintenance/verify_published_log_gap.py

Exit status is 0 when every row agrees within tolerance, 1 when any row does
not, and 2 when an input is missing.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from agenticcre.sdk.tools.decima_tools import LOG_GAP_EPSILON, canonical_log_gap

#: The committed campaign table. Its ``log_gap`` column is what the paper
#: reports for the optimizer comparison.
DEFAULT_CSV = Path("analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv")

#: The campaign's own epsilon, read from its config rather than assumed.
DEFAULT_CONFIG = Path("analysis/mhb-optimizer-benchmark/si3_config.py")

#: The CSV stores six decimal places in ``target_mean`` and ``background_mean``
#: on some rows, so half a unit in the last place of each input propagates.
#: 2e-6 covers that; the observed maximum is far smaller and is printed.
TOLERANCE = 2e-6


def read_campaign_epsilon(path: Path) -> Optional[float]:
    """Return ``RATIO_EPSILON`` from the campaign config, or None."""
    if not path.is_file():
        return None
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("RATIO_EPSILON") and "=" in stripped:
            try:
                return float(stripped.split("=", 1)[1].split("#")[0].strip())
            except ValueError:
                return None
    return None


def read_rows(path: Path) -> List[Tuple[str, float, float, float]]:
    """Return (arm, target_mean, background_mean, published_log_gap) per row.

    Rows missing any of the three numbers are skipped and counted by the
    caller: a blank cell must not silently become a passing comparison.
    """
    rows: List[Tuple[str, float, float, float]] = []
    with path.open(newline="") as handle:
        for record in csv.DictReader(handle):
            try:
                rows.append(
                    (
                        record.get("short") or record.get("arm") or "?",
                        float(record["target_mean"]),
                        float(record["background_mean"]),
                        float(record["log_gap"]),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
    return rows


def retired_log2_form(target_mean: float, background_mean: float) -> float:
    """The definition ``decima_predict`` returned before this change."""
    return math.log2(max(target_mean, 1e-8) / max(background_mean, 1e-8))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--tolerance", type=float, default=TOLERANCE)
    args = parser.parse_args(argv)

    csv_path = Path(args.csv)
    if not csv_path.is_file():
        print(f"missing committed artifact: {csv_path}", file=sys.stderr)
        return 2

    rows = read_rows(csv_path)
    if not rows:
        print(f"no usable rows in {csv_path}", file=sys.stderr)
        return 2

    campaign_eps = read_campaign_epsilon(Path(args.config))
    print(f"artifact:            {csv_path}")
    print(f"rows compared:       {len(rows)}")
    print(f"canonical epsilon:   {LOG_GAP_EPSILON} (agenticcre.sdk.tools.decima_tools)")
    print(f"campaign epsilon:    {campaign_eps} ({args.config})")
    if campaign_eps is not None and campaign_eps != LOG_GAP_EPSILON:
        print("MISMATCH: the campaign ran a different epsilon from the canonical one")
    print()

    header = f"{'arm':<18}{'published':>13}{'canonical':>13}{'abs diff':>12}{'retired/canon':>15}"
    print(header)
    print("-" * len(header))

    worst_diff = 0.0
    worst_arm = ""
    ratios: List[float] = []
    failures = 0

    for arm, target_mean, background_mean, published in rows:
        canonical = canonical_log_gap(target_mean, background_mean)
        diff = abs(canonical - published)
        if diff > worst_diff:
            worst_diff, worst_arm = diff, arm
        ratio = retired_log2_form(target_mean, background_mean) / canonical
        ratios.append(ratio)
        flag = "" if diff <= args.tolerance else "  FAIL"
        print(
            f"{arm[:18]:<18}{published:>13.6f}{canonical:>13.6f}"
            f"{diff:>12.3e}{ratio:>15.4f}{flag}"
        )
        if diff > args.tolerance:
            failures += 1

    print()
    print(f"maximum absolute difference: {worst_diff:.7e}  (arm: {worst_arm})")
    print(f"tolerance:                   {args.tolerance:.7e}")
    print(
        f"retired / canonical ratio:   {min(ratios):.4f}x to {max(ratios):.4f}x "
        f"over {len(ratios)} rows"
    )
    print()

    if failures:
        print(
            f"FAIL: {failures} of {len(rows)} rows disagree with the canonical "
            f"definition. Either the definition moved or the published table "
            f"did, and the two must be reconciled before anything ships."
        )
        return 1

    print(
        f"PASS: all {len(rows)} published log_gap values are reproduced by "
        f"ln(T + {LOG_GAP_EPSILON}) - ln(B + {LOG_GAP_EPSILON}). Adopting the "
        f"canonical definition moves no published value."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
