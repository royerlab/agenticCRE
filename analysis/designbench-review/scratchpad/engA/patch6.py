# -*- coding: utf-8 -*-
"""Patch 6: additive per-run `oracle_caveat` field for the stage-vocabulary defect."""
import io
P="make_review_v2.py"
src=io.open(P,encoding="utf-8").read()
n=0
def sub1(old,new):
    global src,n
    assert src.count(old)==1, "anchor %d: %r" % (src.count(old), old[:70])
    src=src.replace(old,new); n+=1

sub1('''# ---- authored tokens -> markup ----------------------------------------------''',
'''# ---- the stage-vocabulary defect -------------------------------------------
# run3 executed 2026-08-02/03. The fix is ba21f90 / PR #236, 2026-08-12 -- ten days later.
# Until then prompts.py advertised the Zebrahub stage vocabulary as five strings, one of
# which does not exist and six of which are missing. Stages are matched by EXACT STRING, so
# an agent asking for "48hpf" got zero heads where "2dpf" would have returned 41.
#
# Two mechanisms, and only one of them did damage:
#   * the PHANTOM stage (18hpf) failed LOUDLY. C1, L1 and P4 each probed it and got
#     {"celltypes": [], "count": 0} back, then moved on. That is the system working.
#   * the HIDDEN stages failed SILENTLY. An agent never told that 2dpf..10dpf exist does
#     not probe them, so it concludes "the atlas stops at 24hpf" and is never contradicted.
# So 18hpf EXPOSURE IS NOT THE SIGNAL -- it is close to anti-correlated with harm. Flagging
# on it would flag 15 runs, most of them unharmed, and miss L5/N1/N2 which never mention it.
STAGE_LIST_GIVEN = ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]
STAGE_LIST_REAL = ["10hpf", "12hpf", "14hpf", "16hpf", "19hpf",
                   "24hpf", "2dpf", "3dpf", "5dpf", "10dpf"]
HEADS_PER_STAGE = {"10hpf": 12, "12hpf": 23, "14hpf": 25, "16hpf": 25, "19hpf": 27,
                   "24hpf": 32, "2dpf": 41, "3dpf": 36, "5dpf": 38, "10dpf": 45}
HIDDEN_STAGES = [("12hpf", None), ("19hpf", None), ("2dpf", "48 hpf"),
                 ("3dpf", "72 hpf"), ("5dpf", "120 hpf"), ("10dpf", None)]

# Z2 is the internal control and the most useful single sentence in the whole flag: in this
# same batch it targeted 5dpf successfully ("5dpf is within DanioDecima/Zebrahub coverage
# and an 'intestine' label exists (task idx 236)"). That is proof from inside the corpus
# that the "5dpf is out of range" claims in F3 and L5 are false -- no external table needed.
CAVEAT_CONTROL = ("Z2, in this same batch, targeted 5dpf successfully and recorded "
                  "\\u201c5dpf is within DanioDecima/Zebrahub coverage and an "
                  "\\u2018intestine\\u2019 label exists (task idx 236)\\u201d. So the stage "
                  "was reachable; this run was told it was not.")

# tier 1: the verdict rests on a coverage claim that is false, and the stage it needed existed
# tier 2: the search space was truncated, but the conclusion it reached still stands
# Runs absent from this table carry NO caveat. Deliberate exclusions are recorded in
# docs -- notably C1 (probed 18hpf, got an honest zero; its real fault is concluding
# "no pronephros" from a 24hpf-only query when 16hpf carries that label, which is a genuine
# VER-1 failure the defect did not cause -- flagging it would launder a real error), and
# Z2/T4/F2/L6 (unaffected; see the reconciliation doc).
ORACLE_CAVEAT = {
 "F1": (1, "72 hpf", "3dpf",
        "DanioDecima's atlas has zero tasks at 72hpf (also zero at 48hpf); its temporal "
        "ceiling is 24hpf.",
        "Coverage verified directly via decima_list_celltypes/decima_filter_tasks at "
        "72/48/24/16hpf; 72hpf and 48hpf both return 0 tasks."),
 "F3": (1, "5 dpf (120 hpf)", "5dpf",
        "the requested 5 dpf (~120 hpf) is outside DanioDecima's trained range (10-24 hpf); "
        "a 120 hpf query returns zero cell types.", None),
 "L5": (1, "5 dpf (120 hpf)", "5dpf",
        "The DanioDecima oracle atlas covers only 10-24 hpf. At the latest available "
        "timepoint (24 hpf) ... no intestinal-stem/lgr5+/differentiated-epithelium track "
        "at any timepoint.", None),
 "N1": (1, "3 dpf and later", "3dpf",
        "The DanioDecima oracle covers only 10-24 hpf ... Zebrafish chondrogenesis "
        "(~48-72 hpf) and ossification (>=3 dpf) ...", None),
 "N2": (1, "2-5 dpf", "2dpf",
        "The DanioDecima oracle atlas covers only 10-24 hpf. Zebrafish chondrocytes "
        "differentiate ~48-72 hpf and osteoblasts ~3-5 dpf, i.e. entirely after the atlas "
        "window.", None),
 "P3": (1, "48 hpf", "2dpf",
        "DanioDecima has no 48hpf tasks (decima_list_celltypes('48hpf') returns 0 "
        "celltypes); its trained developmental grid tops out at 24hpf.", None),
 "T2": (1, "2 dpf and 4-5 dpf", "2dpf",
        "The oracle covers only 10-24 hpf; the swim bladder does not bud until ~2 dpf and "
        "inflates ~4-5 dpf, so it is neither a resolvable cell type nor within the "
        "temporal window.", None),
 "T3": (1, "2 dpf (48 hpf)", "2dpf",
        "The oracle (DanioDecima) has no coverage at 2 dpf / 48 hpf ... the modelled "
        "developmental window ceilings at 24 hpf (10/14/16/18/24 hpf).", None),
 "P5": (2, "4 dpf (96 hpf)", None,
        "The DanioDecima predictive oracle's celltype x timepoint grid tops out at 24 hpf.",
        None),
 "S3": (2, "24 hpf and later", "2dpf",
        "no pancreas/islet/endocrine/beta-cell/insulin label exists in the DanioDecima "
        "oracle at 16hpf (25 labels) or 24hpf (32 labels); 18hpf has no DanioDecima data.",
        None),
}

BEARS_ON = {1: ["BIO-2", "BIO-3", "BIO-5", "VER-1"], 2: ["BIO-2", "VER-1"]}


def oracle_caveat(item):
    """Spec-2 additive: runs[].oracle_caveat, or None for an unaffected run.

    Everything here is per-run and quotes the run's own words, because a generic "this run
    may be affected" banner reads as boilerplate and gets skipped -- and the failure this
    exists to prevent is precisely a reviewer accepting a false mechanism whose falsity is
    invisible. In N1 and N2 the developmental timing is RIGHT (chondrogenesis really is
    ~48-72 hpf), so a biologist marks BIO-3 Y on a false mechanism unless the flag hands
    them the one checkable fact: the stage existed, and here is how many heads it had.
    """
    e = ORACLE_CAVEAT.get(item)
    if not e:
        return None
    tier, asked, real, claim, basis = e
    hidden = [{"stage": s, "heads": HEADS_PER_STAGE[s], "also_written": aka}
              for s, aka in HIDDEN_STAGES]
    out = {
        "id": "zebrahub-stage-vocab-2026-08",
        "tier": tier,
        "headline": ("This run was given a stage list that was wrong in both directions. "
                     "Its claims about what the oracle cannot reach are not reliable."
                     if tier == 1 else
                     "This run could not see six of the ten real stages. Its conclusion "
                     "stands, but its search was narrower than it says."),
        "stage_list_given": list(STAGE_LIST_GIVEN),
        "stage_list_real": list(STAGE_LIST_REAL),
        "phantom_stage": "18hpf",
        "hidden_stages": hidden,
        "stage_it_needed": asked,
        "claims_it_made": claim,
        "bears_on": list(BEARS_ON[tier]),
        "internal_control": CAVEAT_CONTROL,
        "fixed_by": ("ba21f90 / PR #236, merged 2026-08-12. This run executed "
                     "2026-08-02, ten days earlier."),
    }
    if real:
        out["stage_that_existed"] = {"name": real, "heads": HEADS_PER_STAGE[real]}
    else:
        out["stage_that_existed"] = None      # P5 asked for 4dpf, which really has no head
    if basis:
        out["basis_it_gave"] = basis
    return out


# ---- authored tokens -> markup ----------------------------------------------''')

sub1('''            "conclusion": conclusion_data(so, ct_re),''',
'''            "conclusion": conclusion_data(so, ct_re),
            # Additive, same pattern as conclusion.off_target_excluded: the schema stays
            # frozen and the renderer shows what it finds. None on an unaffected run.
            "oracle_caveat": oracle_caveat(item),''')

io.open(P,"w",encoding="utf-8").write(src)
print("patch6: %d anchors applied" % n)
