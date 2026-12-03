#!/usr/bin/env python3
"""Show that the assertions in build.run_checks can fail.

Each case damages one input or one expected literal, runs the full check block, and requires
an AssertionError. A case that passes means a check cannot fail, and the script exits 1.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import copy

import build as b
import panelstats as ps


def run(HM, SM, expect=None, raters_h=None):
    hr, hu, HM0 = ps.human_table()
    hr1, hu1, HM1 = ps.human_table(first_pass=True)
    sr, su, SM0, meta, contam = ps.sim_table()
    HM_ = HM if HM is not None else HM0
    SM_ = SM if SM is not None else SM0
    hr_ = raters_h or hr
    H = ps.panel_metrics(HM_, hr_, hu, reps=ps.B)
    H1 = ps.panel_metrics(HM1, hr1, hu1, with_ci=False)
    S = ps.panel_metrics(SM_, sr, su, reps=ps.B)
    C, C1 = ps.compare(H, S), ps.compare(H1, S)
    old = copy.deepcopy(b.EXPECT)
    try:
        if expect:
            b.EXPECT.update(expect)
        b.run_checks(H, S, C, H1, C1, hr_, hu, HM_, sr, su, SM_, meta, contam)
    finally:
        b.EXPECT.clear()
        b.EXPECT.update(old)


def main():
    hr, hu, HM0 = ps.human_table()
    sr, su, SM0, meta, contam = ps.sim_table()
    cases = []

    HM = dict(HM0)
    HM[("E3", "C1", "BIO-5")] = "N" if HM[("E3", "C1", "BIO-5")] != "N" else "Y"
    cases.append(("flip one human mark", HM, None, None, {}))

    HM = {k: v for k, v in HM0.items() if k != ("E2", "L2", "VER-1")}
    cases.append(("delete one human mark", HM, None, None, {}))

    SM = dict(SM0)
    k = ("R5", "P4", "DEC-1")
    SM[k] = "N" if SM[k] != "N" else "Y"
    cases.append(("flip one simulated mark", None, SM, None, {}))

    cases.append(("change one literal", None, None, None, {"r_rest": 0.500}))
    cases.append(("change one gap literal", None, None, None, {"gap_brief_points": {"BIO-5": 12, "BIO-6": 27, "DEC-1": 18, "BIO-4": 43}}))
    cases.append(("drop a reviewer", None, None, ["E1", "E2", "E3", "E4"], {}))

    failed = 0
    for name, HM_, SM_, raters, exp in cases:
        try:
            run(HM_, SM_, exp or None, raters)
        except AssertionError as e:
            print(f"caught    {name}: {str(e)[:90]}")
        else:
            print(f"NOT CAUGHT {name}")
            failed += 1
    print("cases:", len(cases), "not caught:", failed)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
