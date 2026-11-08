#!/usr/bin/env python3
"""Rebuild SI-6 from frozen, observed candidate-level data; CPU only.

The finding: the DanioCell checkpoint's pooled correlation between accessibility rank and
predicted specificity is carried BETWEEN the seven tissues.  Rank the same 140 peaks WITHIN
their own tissue and the estimate attenuates to near zero.  The Zebrahub checkpoint shows
nothing either way.

Every number on the page is re-derived here from the frozen inputs and asserted against an
independent view of the same quantity.  No fitted or synthetic observations are created.

ONE within-tissue statistic.  A previous revision drew a row whose POINT came from the 140
within-tissue-ranked observations and whose INTERVAL came from a t distribution over the
seven tissue estimates.  The point estimate is the same number either way -- each tissue
contributes the identical rank distribution 1..20, so the pooled rank correlation equals the
arithmetic mean of the seven tissue rho exactly, and ``derive`` asserts that identity on
every build -- but the interval and the p value then answered different questions.  The row
now carries the 140-observation statistic throughout: the interval is Fisher-z at the
statistic's own degrees of freedom, N - G = 133, and the p value is the two-sided Spearman
test on those same 140 ranked observations.

Usage: python build.py
Dependencies: numpy, pandas, scipy, matplotlib.
"""
from pathlib import Path
import json
import re
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, norm, t as student_t
import matplotlib
matplotlib.use('Agg')
import matplotlib.lines
import matplotlib.pyplot as plt
import matplotlib.patheffects as patheffects

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, EMPH_CHAIN,
                     PANEL_LETTER_PT)

#: The size the two decisive numbers are set at.  It is the house panel-letter size, not a
#: local invention: the house scale runs 9, 8, 6, 5, and the result needs the step above
#: BODY.  A review measured the footer's lettering as "comparable in size to the two blue
#: result lines" and read the page as having no dominant element; the result and the
#: caveats were both at BODY and the caveats outnumbered them four to two.  Dropping the
#: caveats to SMALL was tried two revisions ago and a review called that block "present
#: without being readable" at 170 mm, so the step has to come from the result going up.
RESULT = PANEL_LETTER_PT

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_accessibility/SI-06"

# --- the objective's pseudocount.  It is 0.01 for this item and it is NOT 0.01 across the
# --- SI set, so it is printed beside every log gap this script draws.
EPS = 0.01
EPS_ALT = 0.1                      # what the other SI items use, for the sensitivity line

MODELS = ['zebrahub', 'daniocell']
MODEL_NAME = {'zebrahub': 'Zebrahub', 'daniocell': 'DanioCell'}

#: The column that carries a head's developmental stage, per checkpoint.  The two
#: checkpoints spell their stage vocabulary differently and the difference is the point:
#: Zebrahub heads sit at discrete timepoints, DanioCell heads in pooled stage bins.
STAGE_COL = {'zebrahub': 'timepoint', 'daniocell': 'stage.group'}

#: One hue per checkpoint, both drawn from the Okabe-Ito set in agstyle.  Nothing else in
#: this figure takes either hue, and no data mark takes WARN, which is reserved for the
#: one claim this build hands back to the author.
CHECKPOINT = {'zebrahub': WONG['amber'], 'daniocell': WONG['blue']}
WARN = WONG['vermillion']

TISSUES = ['midbrain_hindbrain_boundary', 'epidermis', 'neural_crest', 'hemangioblasts',
           'hindbrain', 'optic_cup', 'hatching_gland']
LABEL = {'midbrain_hindbrain_boundary': 'MHB', 'epidermis': 'Epidermis',
         'neural_crest': 'Neural crest', 'hemangioblasts': 'Hemangioblasts',
         'hindbrain': 'Hindbrain', 'optic_cup': 'Optic cup',
         'hatching_gland': 'Hatching gland'}

#: The two tissues Zebrahub scores at 19 hpf rather than 16 hpf.  Their background is a
#: different set of heads, so their marks are drawn open in panels a AND c -- the same
#: convention in both, because the denominator it encodes is the same fact.  Derived and
#: re-checked in ``derive``; the literal here only controls the drawing.
LATE = {'epidermis', 'hindbrain'}

XMIN, XMAX = 15.0, 280.0
XTICKS = [20, 30, 50, 100, 200]

#: Leader weight, and how far a leader must stay from a centroid it does not point at.
#: Both were raised after a review found the Hindbrain, Optic cup and Epidermis leaders
#: fragile where they thread the Zebrahub centroid band.  CLEAR_PT is a constraint on the
#: placement search, so raising it can make the search fail; that failure is the honest
#: outcome and ``label_every_centroid`` raises rather than dropping a name.
LEADER_LW = 0.75
#: A leader is chrome, not data, and it is drawn in a neutral ink rather than in the
#: checkpoint hue.  An amber 0.55 pt line crossing a field of amber points is the same
#: colour as the data it threads, which is why a review had to trace three of them
#: deliberately; a neutral line at 0.75 pt separates from both hues and survives an
#: uncoated press.
LEADER_COLOUR = STRUCT['muted']
#: Drawn radius of a centroid mark in points, from the matplotlib area ``s``.  The leader
#: is trimmed by this much at the mark end, so on an OPEN mark it stops at the ring
#: instead of crossing the white interior.
MARK_S = 34
MARK_R_PT = (MARK_S ** 0.5) / 2
SHRINK_A = MARK_R_PT + 0.9          # the leader starts this far from the mark CENTRE
#: Clear space the leader leaves at the TEXT end, measured to the label's own box.
#:
#: This is set directly because ``annotate``'s arrowprops would not set it.  That arrow
#: aims at the text's ANCHOR, not at its box, and then stops shrinkB short of the anchor:
#: on a vertical slot the measured gap from the drawn line to the label's box came to
#: 8.3 pt whatever shrinkB was, and a review read the result as "the leader ends visibly
#: short of the text".  Lowering shrinkB did not close it; it only shortened the line
#: until the leaders themselves stopped reading.  :func:`draw_leaders` therefore computes
#: the box edge and stops there, and this is the gap it leaves.
SHRINK_B = 1.5                      # clear space at the text end
#: Shortest leader that still reads as an attachment rather than as a speck of ink.  Three
#: labels in the Zebrahub panel sat at the ladder's old inner ring and the visible line was
#: under 3 pt, which a review called fragile.  The ladder derives from it; what is
#: actually drawn is measured in :func:`draw_leaders` and reported on every build.
MIN_LEADER_PT = 5.0
#: Clear space, in display pixels, that a label's box keeps from a mark it does not name,
#: and from the T = B annotation.  The three placement constraints -- this, CLEAR_PT and
#: the inner ring derived from MIN_LEADER_PT -- compete for the same room in the Zebrahub
#: panel, and raising any two of them past these values leaves no legal assignment at all.
#: The leader length won that trade, because a leader too short to read is the defect a
#: review actually reported.  MARK_PAD therefore stays where it was and only the T = B box,
#: which has slack beside it, is grown: "Optic cup" had settled against it and the two read
#: as one phrase.
MARK_PAD = 1.0
#: Clear paper, in points, that a label's box keeps from every centroid it does NOT name.
#: The constraint above is about the leader; this one is about the text, and it is the one
#: that was missing.  "Optic cup" settled about seven points from the hatching-gland
#: centroid while its own leader reached eighteen, so proximity outvoted the line and a
#: review read the name as belonging to the nearer mark.  A label is now kept further from
#: a foreign mark than the shortest leader the ladder can draw.  This is a constraint on
#: the placement search like the two above, so raising it can make the search fail; that
#: failure is the honest outcome and ``label_every_centroid`` raises rather than dropping
#: a name.
LABEL_CLEAR_PT = 5.0
#: ...and how much NEARER, in points, a foreign centroid may sit than the label's own.
#:
#: A reader binds a name to the mark it sits nearest, whatever the leader says, so the
#: rule this panel wants is "every name is nearest its own centroid".  THAT RULE IS
#: IMPOSSIBLE HERE, and the measurement is the point: with the search able to prove a ring
#: infeasible, panel a admits no assignment at any ring under it, at any clearance, and
#: neither does panel b.  All seven Zebrahub means sit inside a band narrower than a label
#: is wide, so some name must sit beside a neighbour's mark.  What is achievable is a
#: BOUND on the ambiguity, and this is it: a foreign centroid may be nearer, by at most
#: this much, and the leader then settles which mark the name belongs to.
#:
#: The defect this caught had eleven points of slack -- "Optic cup" sat seven points from
#: the hatching-gland centroid and eighteen from its own -- and a review read the name as
#: belonging to the nearer mark.  One and a half points is the tightest bound both panels
#: admit: at 1.0 panel a has no assignment at any ring.  Under it the worst name on the
#: page sits 1.3 pt further from its own centroid than from a neighbour's, against the
#: eleven that defect had, and the furthest name fell from 30 pt to 24 pt as well.
BIND_SLACK_PT = 1.5
#: "Optic cup" used to settle against the T = B annotation at the RIGHT end of the zero
#: line and the two read as one phrase.  Growing the pad does not fix that: at 6.0 pt the
#: panel has no legal assignment at any ring, because the annotation fences off the only
#: room left of the right-hand centroid.  The annotation moved to the LEFT end of the line
#: instead, where no tissue mean sits, and the pad stays at a value the search can meet.
TB_PAD = 5.0
CLEAR_PT = 3.3                      # 3.4 leaves no legal assignment


def _slot_ladder():
    """Candidate offsets for a direct label, each tagged with the ring it sits on.

    The inner ring is derived, not chosen: a leader is trimmed by SHRINK_A at the mark and
    SHRINK_B at the text, so a slot at radius r shows r - SHRINK_A - SHRINK_B of line, and
    the inner ring is the radius at which that reaches MIN_LEADER_PT.  The ladder runs out
    past 70 pt because in the Zebrahub panel all seven tissue means fall inside a band about
    a fifth of the panel's height: a label that only clears its neighbours still lands on
    the cluster, and the room is vertical, far from the marks.  Hand-tuning a position per
    tissue would silently rot the moment the data moved.

    WITHIN a ring the straight-up and straight-down slots come first, then the diagonals,
    and the sideways slots last.  Both scatter panels put their seven tissue means in a
    roughly horizontal band, so a leader that leaves the band vertically crosses open paper
    and a leader that runs sideways travels along the band past the other six marks.  The
    ring tag drives the iterative deepening in :func:`try_place_labels`.
    """
    out, seen = [], set()
    inner = SHRINK_A + SHRINK_B + MIN_LEADER_PT
    for k in range(10):
        r = round(inner * 1.23 ** k)
        d = round(r * 0.72, 1)
        for off in ((0.0, r + 2), (0.0, -(r + 3)),
                    (d, d), (-d, d), (d, -d), (-d, -d),
                    (r, -2.5), (-r, -2.5), (r, 5.0), (-r, 5.0), (r, -10.0), (-r, -10.0)):
            if off not in seen:
                seen.add(off)
                out.append((k, off))
    return out


SLOTS = _slot_ladder()
N_RINGS = max(k for k, _ in SLOTS) + 1

#: How far a direct label may reach past its own panel, left and right, in inches.  Zero:
#: the previous revision let a label from b sit in the gutter in front of panel c's row
#: names, which reads as a row name.  A label that will not fit inside its panel is a
#: layout failure, and ``label_every_centroid`` raises instead of letting one wander.
OVERHANG = {'a': (0.0, 0.0), 'b': (0.0, 0.0)}


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------

def log_gap(target, background, eps):
    """The objective exactly as the upstream validation script computed it."""
    return np.log(target + eps) - np.log(background + eps)


def fisher_interval(rho, n, conf=0.95):
    """Fisher-z interval for a Spearman rho, Bonett-Wright standard error.

    SE_z = sqrt((1 + rho^2 / 2) / (n - 3)).  Returns (lo, hi) on the rho scale.
    """
    assert n > 3, f'Fisher interval needs n > 3, got {n}'
    z = np.arctanh(np.clip(rho, -0.999999, 0.999999))
    se = np.sqrt((1 + rho ** 2 / 2) / (n - 3))
    k = -student_t.ppf((1 - conf) / 2, np.inf)
    return float(np.tanh(z - k * se)), float(np.tanh(z + k * se))


def assert_interval_matches_p(rho, lo, hi, p, label, tol=0.12, conf=0.95):
    """An interval and a p value on the same row must imply the same standard error.

    This is the check the previous revision failed.  It drew a t interval over seven tissue
    estimates (df = 6) on a row whose p value came from a 140-observation Spearman test; the
    two implied standard errors differ by about 30 per cent, so the row carried two
    incompatible models of one number.  Both are converted to a Fisher-z standard error here
    and compared.  If this fires, recompute one of them; never widen the tolerance.
    """
    k = -student_t.ppf((1 - conf) / 2, np.inf)
    se_ci = (np.arctanh(hi) - np.arctanh(lo)) / (2 * k)
    se_p = abs(np.arctanh(rho)) / abs(norm.isf(p / 2))
    assert abs(se_ci / se_p - 1) <= tol, (
        f'{label}: the interval implies SE {se_ci:.4f} and the p value implies SE '
        f'{se_p:.4f}, a {100 * abs(se_ci / se_p - 1):.0f}% disagreement; the row is '
        'carrying two models of one number')
    return float(se_ci), float(se_p)


def hours(stage):
    """A stage label as hours post-fertilisation, so earliest and latest can be derived.

    Zebrahub spells a timepoint '16hpf' or '3dpf'; DanioCell spells a bin '14-21' or '120',
    in hours.  Both resolve here, and an unrecognised spelling raises rather than sorting
    itself to the front of the range.
    """
    s = str(stage).strip()
    m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*hpf', s)
    if m:
        return float(m.group(1))
    m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*dpf', s)
    if m:
        return float(m.group(1)) * 24
    m = re.fullmatch(r'(\d+)(?:-(\d+))?', s)
    if m:
        return float(m.group(1))
    raise AssertionError(f'unparsable stage label {stage!r}')


def checkpoint_coverage():
    """Head count and stage coverage of each checkpoint, from the frozen task tables.

    These tables are the checkpoints' own task lists, byte-identical across all seven
    tissue directories.  A previous revision printed the head counts as derived and carried
    the time coverage as an unverified note; both are derived here.
    """
    cov = {}
    for model in MODELS:
        tasks = pd.read_csv(DATA / f'decima_tasks_{model}.csv')
        stages = tasks[STAGE_COL[model]].astype(str).str.strip()
        assert stages.notna().all() and (stages != '').all(), f'{model}: a head has no stage'
        per = {k: int(v) for k, v in stages.value_counts().items()}
        order = sorted(per, key=hours)
        cov[model] = dict(heads=int(len(tasks)), n_stages=int(len(per)),
                          first=order[0], last=order[-1],
                          first_h=hours(order[0]), last_h=hours(order[-1]),
                          heads_per_stage=per)
        assert sum(per.values()) == len(tasks), f'{model}: stage counts do not sum to heads'
    # The two checkpoints must not accidentally agree on a number this figure contrasts.
    assert cov['zebrahub']['n_stages'] != cov['daniocell']['n_stages'], \
        'the two checkpoints now report the same stage count; the footer contrast is vacuous'
    return cov


def asrun_scaffold():
    """What construct the April run actually modelled, read off the frozen as-run code.

    This replaces a red 'author to check' note.  The run is dated 2026-04-30; the realistic
    beta-globin minimal promoter + mNeonGreen scaffold landed in the SDK on 2026-07-03.  The
    module the run called is frozen in data/ and has no minimal-promoter parameter at all,
    so the element sat at the TSS with the default EBFP cargo.  Each of those statements is
    asserted against the frozen text rather than remembered.
    """
    src = (DATA / 'asrun_decima_tools.py.txt').read_text()
    call = (DATA / 'asrun_03_validate_seeds_decima.py.txt').read_text()

    sig = re.search(r'def decima_predict\(\n(.*?)\n\) -> Dict', src, re.S)
    assert sig, 'the frozen as-run module no longer defines decima_predict'
    params = [ln.split(':')[0].strip() for ln in sig.group(1).splitlines() if ln.strip()]
    assert 'minimal_promoter' not in src, (
        'the frozen as-run module now mentions a minimal promoter; the construct sentence '
        'in the footer is no longer true and must be rewritten from this source')
    assert 'legacy_scaffold' not in src, \
        'the frozen as-run module now has a scaffold switch; re-derive which branch ran'
    assert params[1] == 'cargo_seq' and 'EBFP_CARGO_SEQ' in sig.group(1), \
        f'as-run cargo default moved: {params}'

    # The call site passes return_full and insertion_site and NOTHING else, so every
    # defaulted argument above is what the run used.
    kwargs = re.findall(r'predict_kwargs_common\[?"?(\w+)"?\]?\s*=', call)
    assert set(kwargs) == {'insertion_site'}, f'the call site now sets {sorted(set(kwargs))}'
    assert 'predict_kwargs_common = {"return_full": True}' in call, \
        'the call site no longer starts from return_full alone'
    assert 'decima_predict(sequence=seq, **predict_kwargs_common)' in call, \
        'the call site no longer calls decima_predict the way this derivation assumes'
    assert 'fp_name' not in re.search(r'predict_kwargs_common = .*?decima_predict\(',
                                      call, re.S).group(0), \
        'the call site now forwards fp_name; the cargo is no longer the module default'

    body = re.search(r"EBFP_CARGO_SEQ = \(\n(.*?)\n\)", src, re.S)
    cargo = ''.join(re.findall(r"'([ACGTN]+)'", body.group(1)))
    assert len(cargo) == 717, f'as-run EBFP cargo is {len(cargo)} bp, not 717'
    return dict(insertion_site='pIGLET14a', cargo='EBFP', cargo_bp=len(cargo),
                minimal_promoter_bp=0, run_date='2026-04-30',
                realistic_scaffold_added='2026-07-03',
                evidence='data/asrun_decima_tools.py.txt, '
                         'data/asrun_03_validate_seeds_decima.py.txt')


def derive():
    """Load the frozen inputs, re-derive every plotted quantity, assert the invariants."""
    df = pd.read_csv(DATA / 'all_peaks_cross_tissue.csv')
    meta = json.loads((DATA / 'validation_metadata.json').read_text())
    summary = pd.read_csv(DATA / 'summary_cross_tissue.csv')

    # -- shape of the table -------------------------------------------------
    assert len(df) == 280, f'expected 280 rows, got {len(df)}'
    assert not df.duplicated(['tissue', 'model', 'peak_id']).any(), 'duplicate tissue/model/peak'
    assert df[['v3_zscore', 'decima_target_mean', 'decima_background_mean',
               'decima_log_gap']].notna().all().all(), 'null in a plotted column'
    assert df.groupby(['tissue', 'model']).size().eq(20).all(), 'not 20 peaks per cell'
    assert set(df.tissue) == set(TISSUES), f'tissue set drifted: {sorted(set(df.tissue))}'
    assert set(df.model) == set(MODELS), f'model set drifted: {sorted(set(df.model))}'
    assert df.peak_id.nunique() == 140, f'expected 140 peaks, got {df.peak_id.nunique()}'

    # -- the two checkpoints score the SAME peaks at the SAME x -------------
    wide = df.pivot(index='peak_id', columns='model', values='v3_zscore')
    assert (wide.zebrahub == wide.daniocell).all(), 'x differs between checkpoints'

    # -- the stored log gap really is this objective at this epsilon --------
    np.testing.assert_allclose(
        log_gap(df.decima_target_mean, df.decima_background_mean, EPS),
        df.decima_log_gap, atol=1e-12,
        err_msg=f'stored log gap is not ln(T+{EPS}) - ln(B+{EPS})')
    assert not np.allclose(log_gap(df.decima_target_mean, df.decima_background_mean,
                                   EPS_ALT), df.decima_log_gap, atol=1e-6), \
        'epsilon is indistinguishable from the alternative; the sensitivity line is vacuous'

    # -- construct and background denominator, from the run metadata --------
    assert len(meta) == 14, f'expected 14 run-metadata records, got {len(meta)}'
    assert {m['fp_name'] for m in meta.values()} == {'EBFP'}, 'cargo is not EBFP'
    assert {m['insertion_site'] for m in meta.values()} == {'pIGLET14a'}, 'site is not pIGLET14a'
    assert {m['n_target_tasks'] for m in meta.values()} == {1}, 'T is not a single head'

    scaffold = asrun_scaffold()
    assert scaffold['cargo'] == {m['fp_name'] for m in meta.values()}.pop(), \
        'the as-run module default disagrees with the cargo the run recorded'

    bg, heads, stages = {}, {}, {}
    for m in meta.values():
        key = (m['decima_version'], m['timepoint'])
        bg.setdefault(key, set()).add(m['n_background_tasks'])
        heads.setdefault(m['decima_version'], set()).add(m['n_tasks'])
        stages.setdefault(m['decima_version'], set()).add(m['timepoint'])
    assert all(len(v) == 1 for v in bg.values()), f'background n not constant within a cell: {bg}'
    bg = {k: v.pop() for k, v in bg.items()}
    heads = {k: v.pop() for k, v in heads.items() if len(v) == 1}
    assert set(heads) == set(MODELS), 'head count is not constant within a checkpoint'
    # THE BLOCKER THIS BUILD EXISTS TO CLOSE: the denominator is not one number.
    assert len({*bg.values()}) > 1, \
        'background denominator no longer varies; the per-panel denominator note is now wrong'
    assert set(bg.values()) == {24, 26, 73}, f'background denominators drifted: {bg}'
    assert stages['daniocell'] == {'14-21'}, f'DanioCell stage bin drifted: {stages}'
    assert stages['zebrahub'] == {'16hpf', '19hpf'}, f'Zebrahub timepoints drifted: {stages}'
    late = {m['tissue'] for m in meta.values()
            if m['decima_version'] == 'zebrahub' and m['timepoint'] == '19hpf'}
    assert late == LATE, f'19 hpf tissue set drifted: {sorted(late)}'

    # -- two independent views of the SAME denominator ----------------------
    # The run metadata says how many background heads each cell used.  The checkpoints' own
    # task tables say how many heads sit at that stage.  B is every head at the stage except
    # the one target head, so the two views must differ by exactly one.  This is the cheapest
    # check there is on the background construction, and it is what lets the figure print
    # the stage coverage as derived rather than as a note.
    cov = checkpoint_coverage()
    for (model, stage), n_bg in bg.items():
        at_stage = cov[model]['heads_per_stage'].get(str(stage).strip())
        assert at_stage is not None, f'{model} task table has no stage {stage!r}'
        assert at_stage - 1 == n_bg, (
            f'{model}/{stage}: task table has {at_stage} heads, run metadata recorded '
            f'{n_bg} background + 1 target')
    for model in MODELS:
        assert cov[model]['heads'] == heads[model], (
            f"{model}: task table has {cov[model]['heads']} heads, run metadata "
            f'recorded {heads[model]}')

    assert XMIN <= df.v3_zscore.min() and df.v3_zscore.max() <= XMAX, (
        f'peaks span [{df.v3_zscore.min():.1f}, {df.v3_zscore.max():.1f}], outside the '
        f'[{XMIN:.0f}, {XMAX:.0f}] x limits; widen them')
    assert XTICKS[0] >= XMIN and XTICKS[-1] <= XMAX, 'an x tick falls outside the axis'

    # -- correlations -------------------------------------------------------
    rows, pooled = [], {}
    for model in MODELS:
        g = df[df.model == model]
        rho, p = spearmanr(g.v3_zscore, g.decima_log_gap)
        lo, hi = fisher_interval(rho, len(g))
        pooled[model] = dict(rho=float(rho), p=float(p), n=int(len(g)), lo=lo, hi=hi)
        for tissue in TISSUES:
            x = g[g.tissue == tissue]
            rho_t, p_t = spearmanr(x.v3_zscore, x.decima_log_gap)
            lo_t, hi_t = fisher_interval(rho_t, len(x))
            rows.append(dict(tissue=tissue, model=model, n=int(len(x)),
                             timepoint=x.target_timepoint.iloc[0],
                             n_background=bg[(model, x.target_timepoint.iloc[0])],
                             rho=float(rho_t), p=float(p_t), ci_lo=lo_t, ci_hi=hi_t))
    within = pd.DataFrame(rows)
    assert within.n.eq(20).all(), 'a tissue row is no longer 20 peaks'

    # reconcile against the upstream summary table, which was computed by other code
    ref = summary.set_index(['tissue', 'model'])
    for r in rows:
        np.testing.assert_allclose(r['rho'], ref.loc[(r['tissue'], r['model']), 'spearman_rho'],
                                   atol=1e-12, err_msg=f"rho drift for {r['tissue']}/{r['model']}")
        np.testing.assert_allclose(r['p'], ref.loc[(r['tissue'], r['model']), 'spearman_p'],
                                   atol=1e-12, err_msg=f"p drift for {r['tissue']}/{r['model']}")

    # Benjamini-Hochberg across all fourteen within-tissue hypotheses.
    order = np.argsort(within.p.to_numpy())
    adjusted = np.minimum.accumulate((within.p.to_numpy()[order] * len(within) /
                                      np.arange(1, len(within) + 1))[::-1])[::-1]
    within['q_bh_14'] = np.nan
    within.loc[order, 'q_bh_14'] = np.minimum(adjusted, 1)
    assert within.q_bh_14.notna().all(), 'BH left a hole'
    assert (within.q_bh_14 >= within.p - 1e-12).all(), 'an adjusted q fell below its raw p'

    # -- the within-tissue statistic, on the whole sample -------------------
    # Rank x and y inside each tissue, then pool.  Every tissue contributes the same rank
    # distribution 1..20, so the pooled rank means are identical and the statistic holds no
    # between-tissue term at all: it is the within-tissue association and nothing else.
    #
    # ONE statistic, one interval, one p.  n_eff = N - G is the statistic's own degrees of
    # freedom: seven independent tissue correlations of twenty peaks each, so the seven rank
    # constraints are spent and 133 observations are free.  The Fisher interval and the
    # Spearman p below are both computed on those 140 ranked observations, so they answer
    # the same question.  The arithmetic mean of the seven tissue rho is the SAME NUMBER --
    # asserted below -- but its t interval answers a different one and is not drawn.
    n_groups = len(TISSUES)
    for model in MODELS:
        g = df[df.model == model].copy()
        g['rx'] = g.groupby('tissue').v3_zscore.rank()
        g['ry'] = g.groupby('tissue').decima_log_gap.rank()
        assert g.groupby('tissue').rx.apply(lambda s: sorted(s) == list(range(1, 21))).all(), \
            'within-tissue x ranks are not a clean 1..20 permutation'
        assert g.groupby('tissue').ry.nunique().eq(20).all(), 'tied y rank inside a tissue'
        rho_w, p_w = spearmanr(g.rx, g.ry)
        n_eff = len(g) - n_groups
        lo_w, hi_w = fisher_interval(rho_w, n_eff)
        # Two independent derivations of one quantity.  They must agree.
        mean_rho = float(within[within.model == model].rho.mean())
        np.testing.assert_allclose(
            rho_w, mean_rho, atol=1e-12,
            err_msg='pooled within-tissue rank rho != mean of the seven tissue rhos')
        assert lo_w < rho_w < hi_w, 'the within-tissue interval does not contain its estimate'
        # Every summary row the figure draws: interval and p must agree on the variance.
        assert_interval_matches_p(rho_w, lo_w, hi_w, p_w, f'{model} ranked within tissue')
        assert_interval_matches_p(pooled[model]['rho'], pooled[model]['lo'],
                                  pooled[model]['hi'], pooled[model]['p'],
                                  f'{model} pooled across tissues')
        pooled[model].update(within_rho=float(rho_w), within_p=float(p_w),
                             within_lo=lo_w, within_hi=hi_w, within_n=int(len(g)),
                             within_n_eff=int(n_eff), within_n_groups=n_groups,
                             within_mean_of_tissues=mean_rho)

    # -- epsilon sensitivity, measured rather than asserted -----------------
    sens = {}
    for model in MODELS:
        g = df[df.model == model]
        row = {}
        for tag, eps in (('eps', EPS), ('alt', EPS_ALT)):
            y = log_gap(g.decima_target_mean, g.decima_background_mean, eps)
            r, _ = spearmanr(g.v3_zscore, y)
            row[tag] = dict(eps=eps, rho=float(r), lo=float(y.min()), hi=float(y.max()))
        sens[model] = row
    assert sens['daniocell']['alt']['lo'] > sens['daniocell']['eps']['lo'], \
        'raising epsilon did not compress the log-gap range; the footer sentence is wrong'

    # -- centroids, which carry the between-tissue argument -----------------
    cent = (df.groupby(['model', 'tissue'])
              .agg(x=('v3_zscore', 'mean'), y=('decima_log_gap', 'mean')).reset_index())
    assert len(cent) == 14, f'expected 14 centroids, got {len(cent)}'
    assert set(cent.tissue) == set(LABEL), 'a centroid has no display label'

    # row order for panel c: descending tissue accessibility, so the forest reads in the
    # same left-to-right order as the centroids in panels a and b.
    acc = df.groupby('tissue').v3_zscore.mean().sort_values(ascending=False)
    row_order = list(acc.index)
    assert len(row_order) == 7 and set(row_order) == set(TISSUES), 'row order lost a tissue'

    findings = dict(
        pooled=pooled, epsilon=EPS, epsilon_alternative=EPS_ALT,
        background_tasks={f'{k[0]}/{k[1]}': v for k, v in sorted(bg.items())},
        checkpoint_heads=heads, coverage={m: {k: v for k, v in cov[m].items()
                                              if k != 'heads_per_stage'} for m in MODELS},
        sensitivity=sens, row_order=row_order,
        within_tissue_tests=int(len(within)),
        n_per_tissue=int(within.n.iloc[0]),
        nominal_p_lt_005=int((within.p < .05).sum()),
        bh_q_lt_005=int((within.q_bh_14 < .05).sum()),
        min_q=float(within.q_bh_14.min()),
        scaffold=scaffold,
        method=('scipy.stats.spearmanr, two-sided asymptotic p; BH across 14 within-tissue '
                'tests; Fisher-z (Bonett-Wright SE) intervals throughout, at n = 20 for a '
                'tissue row, n = 140 for the pooled row and n = 140 - 7 = 133 for the '
                'ranked-within-tissue row'))
    return df, within, cent, findings


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

W = width_in('full')                 # 6.69 in = 170 mm, Nature Methods double column
PAD_L, PAD_R = 0.43, 0.14
PANEL_W, FOREST_W = 1.68, 1.30
#: Panel height.  Raised from 2.30 after a review could not attach three of the seven
#: Zebrahub names to their marks.  All seven of those means fall inside a band about a
#: fifth of the panel's height, so the room a label needs is vertical and every extra inch
#: of panel buys a shorter leader; the ring the placement search stops at is printed on
#: every build so the trade is visible rather than assumed.
#: Raised again, from 2.55, with the page height held where it was.  A review measured the
#: lower block at "roughly 23% of the page" and read the result as not dominating it.  Two
#: of the three levers are hierarchy and wording; the third is the share itself, and the
#: honest way to move it is to give the panels the room rather than to shrink the page
#: around an unchanged block.  Every inch here also buys the forest's seven rows back the
#: pitch they lost when the summary block below them grew.
PANEL_H = 2.72
Y_TITLE, Y_SUB = 0.13, 0.295
Y_PANEL_TOP = 0.55                   # panel letter baseline
Y_AX = 1.21                          # axes top
#: Clear paper between the x-axis labels and the footer's first line.  0.39 in, down from
#: 0.44: the two blocks still read as separate and the sixth of an inch went to PANEL_H.
Y_FOOT = Y_AX + PANEL_H + 0.39
#: Gutter between the footer's two columns.  Two columns of about 2.9 in hold a 55
#: character line; the single 6 in measure this replaced held 110, which is twice the
#: length a reader tracks back from reliably.
FOOT_GAP = 0.34
#: Page height = everything above the footer, plus the footer.  The second term came down
#: from 1.58 when the lower block lost four lines; the two asserts at the end of
#: ``footer`` hold it to the block's measured height, within a seventh of an inch.
H = Y_FOOT + 1.18

AX_X = {'a': PAD_L, 'b': PAD_L + PANEL_W + 0.27, 'c': W - PAD_R - FOREST_W}
#: Panel c's row names hang this far left of its axes, as a fraction of the axes width.
#: They must clear panel b, which the layout assert below checks in inches.
#: The two SUMMARY row names are set at BODY, not at the footnote size, because they name
#: the two results the panel exists to compare.  "Pooled across tissues" takes 1.05 in
#: there against 0.79 in at SMALL, and that quarter inch is what moved this from -0.76.
NAME_X = -0.85
#: Left edge of each panel's header block, and the width it may wrap into.  The header is
#: measured against this and the build fails if it will not fit above the axes.
LETTER_GAP = 0.145                   # panel letter sits this far left of its header text
HEAD_X = {'a': AX_X['a'], 'b': AX_X['b'], 'c': AX_X['c'] + NAME_X * FOREST_W}
#: A header wraps into the space up to the NEXT panel's LETTER, not up to its axes.  The
#: letter sticks out to the left of its own text, and a header measured against the axes
#: runs straight into it.
HEAD_W = {k: (HEAD_X[nxt] - LETTER_GAP - 0.06 if nxt else W - PAD_R) - HEAD_X[k]
          for k, nxt in (('a', 'b'), ('b', 'c'), ('c', None))}

assert HEAD_X['c'] - (AX_X['b'] + PANEL_W) >= 0.08, (
    f"panel c's row names start {HEAD_X['c'] - AX_X['b'] - PANEL_W:.3f} in after panel b "
    'ends; widen the gap or narrow the panels')
assert all(v > 0.6 for v in HEAD_W.values()), f'a header column collapsed: {HEAD_W}'


def panel_header(fig, letter, title, sub, note):
    """Panel letter, finding, numbers and provenance, wrapped to the panel's own column.

    The block is measured after it is drawn.  If it would reach the axes the build stops:
    a header that silently overlaps its neighbour is the defect this replaced.

    NOTHING in this block takes a checkpoint hue.  It used to set the numbers line in the
    panel's own colour, which is an encoding the title already carries in words -- the
    title names the checkpoint -- and amber at 6 pt is the weakest ink on the page.  The
    hue now appears only where it is doing work: on the marks, on the summary numbers in
    panel c that have to bind to one of two marks on a row, and on the legend dots.
    """
    x, col = HEAD_X[letter], HEAD_W[letter]
    panel_letter(fig, letter, (x - LETTER_GAP) / W, 1 - Y_PANEL_TOP / H)
    y = Y_PANEL_TOP
    r = fig.canvas.get_renderer()
    # The finding is set at BODY, not at the footnote size: a reader who reads only the
    # panel titles has to come away with the argument, so the titles are the largest type
    # on the page after the figure's own.
    # Emphasis is the heavier CUT of the same face, never a synthetic bold: asking for
    # bold on the Avenir Light chain falls through it and lands on Arial Bold, which is a
    # different typeface sitting beside the body text.
    for text, size, fam, c in ((title, BODY, EMPH_CHAIN, STRUCT['text']),
                               (sub, SMALL, None, STRUCT['text']),
                               # The note carries the background denominator, which is
                               # the one fact this figure may not let a reader skip.  It
                               # is set in the body ink for that reason; size alone
                               # separates it from the title.
                               (note, SMALL, None, STRUCT['text'])):
        t = fig.text(x / W, 1 - y / H, wrap(fig, text, col, size), fontsize=size,
                     fontfamily=fam, va='top', color=c, linespacing=1.4)
        y += t.get_window_extent(r).height / fig.dpi + 0.045
    assert y <= Y_AX - 0.02, (
        f'panel {letter} header overruns its axes by {y - Y_AX + 0.02:.2f} in; '
        'shorten the title or the provenance note')


def _box_centre(b):
    return np.array([(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2])


def _seg_point_dist(p0, p1, q):
    """Distance from point *q* to the segment p0->p1, all in display pixels."""
    p0, p1, q = np.asarray(p0, float), np.asarray(p1, float), np.asarray(q, float)
    v = p1 - p0
    L2 = float(v @ v)
    if L2 == 0:
        return float(np.hypot(*(q - p0)))
    t = float(np.clip((q - p0) @ v / L2, 0, 1))
    return float(np.hypot(*(q - (p0 + t * v))))


def _box_point_dist(b, q):
    """Distance in display pixels from point *q* to the nearest point of Bbox *b*.

    Zero when the point is inside the box.  This measures the clear paper between a label
    and a centroid, which is what decides whether a reader binds the two by proximity.
    """
    dx = max(b.x0 - q[0], 0.0, q[0] - b.x1)
    dy = max(b.y0 - q[1], 0.0, q[1] - b.y1)
    return float(np.hypot(dx, dy))


def _seg_enters_box(p0, p1, b):
    """Where along the segment p0->p1 it first enters Bbox *b*, as a parameter in [0, 1].

    *p1* lies inside *b* -- it is the box's own centre -- so the segment always enters.
    Liang-Barsky, the same clip :func:`_seg_hits_box` uses, read for its entry parameter
    rather than for a yes or no.
    """
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    lo = 0.0
    for p, q in ((-dx, p0[0] - b.x0), (dx, b.x1 - p0[0]),
                 (-dy, p0[1] - b.y0), (dy, b.y1 - p0[1])):
        if p < 0:
            lo = max(lo, q / p)
    return min(max(lo, 0.0), 1.0)


def draw_leaders(ax, placed, marks):
    """One straight leader per placed name, from the mark's edge to the label's box.

    Drawn here rather than by ``annotate``'s arrowprops, because that arrow aims at the
    text's ANCHOR and then stops shrinkB short of it.  On a vertical slot the measured gap
    from the drawn line to the label's own box came to 8.3 pt whatever shrinkB was set to,
    and a review read it as "the leader ends visibly short of the text".  The gap is what
    a reader judges attachment by, so it is set directly: SHRINK_B, every time, every slot.

    Endpoints are computed in display pixels at the layout dpi and stored in DATA
    coordinates.  A ``Line2D`` maps its two ends through the transform and draws a
    straight segment between them, so the leader lands in the same place when the page is
    rendered at 300 dpi.  Returns the drawn length of each leader, in points.
    """
    r = ax.figure.canvas.get_renderer()
    dpi = ax.figure.dpi
    inv = ax.transData.inverted()
    lengths = {}
    for tissue, a in placed.items():
        b = matplotlib.text.Text.get_window_extent(a, r)
        p0 = np.asarray(marks[tissue][:2], float)
        p1 = _box_centre(b)
        v = p1 - p0
        u = v / float(np.hypot(*v))
        start = p0 + u * (SHRINK_A / 72 * dpi)
        end = p0 + v * _seg_enters_box(p0, p1, b) - u * (SHRINK_B / 72 * dpi)
        lengths[tissue] = float(np.hypot(*(end - start))) / dpi * 72
        if float((end - start) @ u) <= 0:
            continue                    # the gaps have eaten the line; nothing to draw
        (x0, y0), (x1, y1) = inv.transform(start), inv.transform(end)
        ax.add_line(matplotlib.lines.Line2D(
            [x0, x1], [y0, y1], lw=LEADER_LW, color=LEADER_COLOUR, zorder=3,
            solid_capstyle='butt'))
    return lengths


def _seg_hits_box(p0, p1, b, pad=0.0):
    """Does the segment p0->p1 touch Bbox *b*, grown by *pad*?  Liang-Barsky."""
    x0, y0 = p0
    dx, dy = p1[0] - x0, p1[1] - y0
    lo, hi = 0.0, 1.0
    for p, q in ((-dx, x0 - (b.x0 - pad)), (dx, (b.x1 + pad) - x0),
                 (-dy, y0 - (b.y0 - pad)), (dy, (b.y1 + pad) - y0)):
        if p == 0:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
        if lo > hi:
            return False
    return True


def _segs_cross(a0, a1, b0, b1):
    """Do the two segments properly cross?  Sign-of-cross-product test.

    Plain floats, not ``np.sign``: this runs inside the pairwise precompute, which makes
    tens of thousands of these calls, and the numpy round trip on a two-element tuple cost
    more than the arithmetic.
    """
    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)
    return (side(a0, a1, b0) * side(a0, a1, b1) < 0 and
            side(b0, b1, a0) * side(b0, b1, a1) < 0)


def slot_boxes(ax, cent, tissue, pad=1.0):
    """Every candidate box for one tissue's label, with the annotation that made it."""
    r = ax.figure.canvas.get_renderer()
    row = cent.loc[tissue]
    out = []
    for ring, (dx, dy) in SLOTS:
        # Every label carries a leader.  In the Zebrahub panel the tissue means sit closer
        # together than a label is wide, so a label that merely avoids overlapping its
        # neighbours still reads as naming the wrong cluster.  The line settles it.
        # TEXT and LEADER are both neutral ink, and neither takes the checkpoint hue: a
        # dark name beside a coloured mark reads at print size where the same name set in
        # amber does not, and an amber line threading a field of amber points is the same
        # colour as the data it crosses.
        #
        # NO arrowprops.  The leader is drawn by :func:`draw_leaders` once the assignment
        # is settled, because it has to stop at the label's BOX and an annotation's arrow
        # stops short of the label's ANCHOR instead.
        a = ax.annotate(LABEL[tissue], (row.x, row.y), textcoords='offset points',
                        xytext=(dx, dy), fontsize=SMALL, color=STRUCT['text'], zorder=5,
                        ha='right' if dx < 0 else ('center' if dx == 0 else 'left'),
                        va='top' if dy < 0 else 'bottom')
        # The TEXT box, not the annotation's: the two are the same now that the arrow is
        # gone, and naming the Text method keeps it that way if an arrow ever comes back.
        # The annotation call first, for its side effect of resolving the offset position.
        a.get_window_extent(r)
        out.append((ring, a, matplotlib.text.Text.get_window_extent(a, r).padded(pad)))
        a.set_visible(False)
    return out


def try_place_labels(ax, cent, bounds, marks, obstacles=(), pad=1.0,
                     clear_pt=CLEAR_PT, budget=400_000):
    """Direct-label every centroid, each in a SLOT that is free.

    A label must sit inside *bounds*, may not cover another label, must keep
    LABEL_CLEAR_PT of clear paper from every mark it does not name, and must sit nearer
    its OWN centroid than any other by BIND_MARGIN_PT.  Three further rules are about the
    LEADER, and they are what make a
    long leader readable rather than ambiguous.  A leader may not pass within *clear_pt* of
    a centroid it does not point at; it may not run through another label's text; and two
    leaders may not cross.  Without them the search packs every name into the nearest free
    slot, which in the Zebrahub panel means five leaders converging on one cluster and a
    reader unable to tell which name belongs to which mark.

    The assignment is searched with backtracking, most-constrained tissue first, because
    greedy placement fails here for a reason that has nothing to do with room: an early
    tissue with many options takes the one slot a later tissue had.

    TWO PAIRS CONFLICT OR THEY DO NOT, whatever else is on the panel, so the whole
    pairwise relation is computed once and the search then does set intersections.  On top
    of it the search FORWARD CHECKS: after it places a name it intersects every unplaced
    tissue's domain with what that placement still allows, and abandons the branch the
    moment one empties.  Both are completeness, not permissiveness.  The plain tree walk
    this replaced spent its whole budget re-deciding the same pairs and could not prove a
    crowded ring infeasible, so a tightened clearance came back as "no assignment at any
    ring" when assignments existed two rings out.

    OVER THE WHOLE LADDER the first legal assignment is not the one a reader can follow.
    Backtracking hands the nearest free slot to whichever tissue is searched first and
    pushes the rest outward, so a run that finds an assignment can still leave one name
    sixty points from its mark while another sits at thirteen.  A review read exactly that
    outcome as a wrong attachment.  The search is therefore run as iterative deepening on
    the ring index: it first asks whether all seven names fit inside ring 0, then ring 1,
    and takes the first depth that admits a complete assignment.  That minimises the WORST
    leader on the panel rather than the first one placed, and the last depth is the whole
    ladder, so this can only improve on searching it flat.

    *budget* caps the search.  Exhausting it raises, because a silent fallback here would
    drop a tissue name and the panel carries no legend to recover it from.
    """
    ax.figure.canvas.draw()
    clear = clear_pt / 72 * ax.figure.dpi
    keep = LABEL_CLEAR_PT / 72 * ax.figure.dpi
    slack = BIND_SLACK_PT / 72 * ax.figure.dpi

    def leader_clears_other_marks(tissue, b):
        p0, p1 = marks[tissue][:2], _box_centre(b)
        return all(_seg_point_dist(p0, p1, m[:2]) > m[2] + clear
                   for u, m in marks.items() if u != tissue)

    def text_binds_to_own_mark(tissue, b):
        """Is this label clear of every foreign centroid, and no further from its own
        than BIND_SLACK_PT past the nearest of them?"""
        own = _box_point_dist(b, marks[tissue][:2]) - marks[tissue][2]
        for u, m in marks.items():
            if u == tissue:
                continue
            d = _box_point_dist(b, m[:2]) - m[2]
            if d < keep or d < own - slack:
                return False
        return True

    # The leader is stored as two PLAIN float pairs.  A numpy endpoint makes every
    # comparison inside the pairwise precompute return a numpy bool, which is both slower
    # and, in ``_segs_cross``, not subtractable.
    legal = {t: [(k, a, b, (tuple(map(float, marks[t][:2])),
                            tuple(map(float, _box_centre(b)))))
                 for k, a, b in slot_boxes(ax, cent, t, pad)
                 if bounds.containsx(b.x0) and bounds.containsx(b.x1)
                 and bounds.containsy(b.y0) and bounds.containsy(b.y1)
                 and not any(b.overlaps(o) for o in obstacles)
                 and text_binds_to_own_mark(t, b)
                 and leader_clears_other_marks(t, b)]
             for t in cent.index}
    seen = [0]
    tissues = list(legal)

    # Static pairwise compatibility, as index sets.  compat[(t, i)][u] holds every slot of
    # tissue u that slot i of tissue t can stand beside.
    compat = {(t, i): {} for t in tissues for i in range(len(legal[t]))}
    for n, t in enumerate(tissues):
        for u in tissues[n + 1:]:
            for i, (_, _, b1, s1) in enumerate(legal[t]):
                ok_u = set()
                for j, (_, _, b2, s2) in enumerate(legal[u]):
                    if (b1.overlaps(b2) or _seg_hits_box(*s1, b2, clear)
                            or _seg_hits_box(*s2, b1, clear) or _segs_cross(*s1, *s2)):
                        continue
                    ok_u.add(j)
                    compat[(u, j)].setdefault(t, set()).add(i)
                compat[(t, i)][u] = ok_u
    for key in compat:
        for u in tissues:
            if u != key[0]:
                compat[key].setdefault(u, set())

    class Exhausted(Exception):
        """This depth ran out of budget.  A deeper one may still be cheap."""

    def search(domains):
        if not domains:
            return []
        t = min(domains, key=lambda u: len(domains[u]))
        for i in sorted(domains[t]):
            seen[0] += 1
            if seen[0] >= budget:
                raise Exhausted
            c = compat[(t, i)]
            nxt, dead = {}, False
            for u, dom in domains.items():
                if u == t:
                    continue
                d = dom & c[u]
                if not d:
                    dead = True
                    break
                nxt[u] = d
            if dead:
                continue
            rest = search(nxt)
            if rest is not None:
                return [(t, i)] + rest
        return None

    chosen, depth = [], None
    for kmax in range(N_RINGS):
        domains = {t: {i for i, c in enumerate(legal[t]) if c[0] <= kmax} for t in tissues}
        if any(not v for v in domains.values()):
            continue
        seen[0] = 0
        try:
            found = search(domains)
        except Exhausted:
            # This ring is crowded enough that proving it has no assignment costs more
            # than the next ring will.  Go deeper: a deeper ring keeps every slot this
            # one offered, so nothing legal is lost, only tightness.
            continue
        if found is not None:
            chosen, depth = [legal[t][i][1] for t, i in found], kmax
            break
    assert chosen, (
        f'no legal label assignment at any ring within {budget} trials per ring; the '
        'panel is too crowded to place seven names -- widen it or make it taller rather '
        'than loosening the search')
    for a in chosen:
        a.set_visible(True)
    for options in legal.values():
        for _, a, _, _ in options:
            if not a.get_visible():
                a.remove()
    return chosen, depth


def label_every_centroid(ax, cent, obstacles, marks, letter):
    """Name all seven tissue means in place, or fail.

    On a linear x axis this is impossible: six of the seven means fall inside a box a few
    points across, and a label that clears its neighbours ends up stretched over a cluster
    it does not name.  The log axis separates them, so this figure carries no legend, no
    colour key and no cross-reference to another panel.  If a later layout closes that gap
    again the build stops here instead of quietly dropping a name.

    Returns the placed annotations and the ring the deepening stopped at, which is reported
    on every build: it is the one number that says how far the WORST leader on the panel
    had to reach, and a rise in it is the layout rotting.
    """
    r = ax.figure.canvas.get_renderer()
    clip = ax.get_window_extent(r)
    left, right = OVERHANG[letter]
    dpi = ax.figure.dpi
    bounds = matplotlib.transforms.Bbox.from_extents(
        clip.x0 - left * dpi, clip.y0 - 1, clip.x1 + right * dpi, clip.y1 + 1)
    placed, depth = try_place_labels(ax, cent, bounds, marks, obstacles=obstacles)
    missing = sorted({LABEL[t] for t in TISSUES} - {a.get_text() for a in placed})
    assert not missing, (
        f'no free slot for {missing} in panel {letter}; widen the panel, enlarge its '
        "OVERHANG gutter, or move tissue identity into panel c as a 'mean z-score' column")
    # The furthest a name sits from the mark it names, measured rather than trusted.  The
    # ladder's outer rings are 69 and 85 pt, which is most of a panel; a name out there is
    # not attached to anything a reader can see.
    by_name = {a.get_text(): a for a in placed}
    far = max(np.hypot(*(_box_centre(matplotlib.text.Text.get_window_extent(
                             by_name[LABEL[t]], r)) - np.asarray(marks[t][:2], float)))
              for t in marks) / dpi * 72
    assert far <= 62, (
        f'panel {letter}: a tissue name sits {far:.0f} pt from its centroid, past the '
        '62 pt a reader will follow; make the panel taller rather than accepting it')
    # The leaders themselves, now that the names have somewhere to be.  The shortest one
    # is measured, not derived: the ladder's inner ring predicts a length and the text box
    # the line stops at is wider than the word inside it, so the two differ.
    lengths = draw_leaders(ax, {t: by_name[LABEL[t]] for t in marks}, marks)
    shortest = min(lengths.values())
    assert shortest >= 3.0, (
        f'panel {letter}: the leader on {LABEL[min(lengths, key=lengths.get)]} is drawn '
        f'{shortest:.1f} pt long, which reads as a speck rather than an attachment; raise '
        'MIN_LEADER_PT so the ladder starts further out')
    # And the worst BINDING on the panel: how much nearer a foreign centroid sits than the
    # name's own.  Negative means a neighbour's mark is the nearer one, which this panel's
    # geometry forces on at least one name; the number says by how much, and the filter in
    # ``try_place_labels`` holds it to BIND_SLACK_PT.  Reported on every build, because a
    # name drifting toward a neighbour is exactly what a review caught by eye.
    worst = min((min(_box_point_dist(matplotlib.text.Text.get_window_extent(
                         by_name[LABEL[t]], r), marks[u][:2]) - marks[u][2]
                     for u in marks if u != t)
                 - (_box_point_dist(matplotlib.text.Text.get_window_extent(
                        by_name[LABEL[t]], r), marks[t][:2]) - marks[t][2]))
                for t in marks) / dpi * 72
    assert worst >= -BIND_SLACK_PT - 0.05, (
        f'panel {letter}: a name sits {-worst:.1f} pt nearer a centroid it does not name '
        f'than its own, past the {BIND_SLACK_PT} pt bound')
    return (placed, depth, round(float(far), 1), round(float(worst), 1),
            round(float(shortest), 1))


def scatter_panel(fig, df, cent, model, letter, x_in, ylim, bg_note, title, sub):
    ax = ax_at(fig, x_in, Y_AX, PANEL_W, PANEL_H, frame=True)
    colour = CHECKPOINT[model]
    g = df[df.model == model]
    c = cent[cent.model == model].set_index('tissue')

    # Log x.  Spearman is a rank statistic, so a monotone transform of x changes nothing it
    # measures; on a linear axis one tissue sits alone past 100 and the other six crush into
    # the left quarter of the panel.
    ax.set_xscale('log')
    ax.set_xlim(XMIN, XMAX)
    ax.set_ylim(*ylim)
    ax.set_xticks(XTICKS)
    ax.set_xticklabels([str(v) for v in XTICKS])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_yticks([-2, -1, 0, 1, 2])
    # "(V3 z-score, log)" named the TRANSFORM and the SCORE in one parenthesis and a review
    # could not tell which was which: the ticks read 20, 50, 200, which are untransformed
    # scores, so "log" had to be the axis and not the quantity.  The semicolon separates
    # the two and "log scale" can only be the axis.
    ax.set_xlabel('Accessibility score (V3 z-score; log scale)', fontsize=SMALL, labelpad=2)
    if letter == 'a':
        ax.set_ylabel(f'Predicted specificity\nln(T + {EPS}) − ln(B + {EPS})',
                      fontsize=SMALL, labelpad=2)
    else:
        ax.set_yticklabels([])
    tidy(ax)
    ax.tick_params(labelsize=SMALL)

    ax.axhline(0, color=GREY['rule'], lw=0.4, ls=(0, (2.5, 2)), zorder=1)
    # At the LEFT end of the zero line, where the lowest-accessibility tissue mean still
    # leaves room.  At the right end it sat on the same baseline as whichever name took
    # the right-hand centroid, and "Optic cup  T = B" read as one phrase.
    tb = ax.text(0.014, 0.0, 'T = B', transform=ax.get_yaxis_transform(), ha='left',
                 va='bottom', fontsize=SMALL, color=GREY['text'])
    # The 140 individual peaks are the evidence under the seven means, so they have to
    # survive a 170 mm print.  At s = 3.6 in a 58% tint of amber a review called them
    # "tiny, pale marks ... some will become difficult to distinguish on paper, leaving
    # the large tissue means disproportionately prominent".  The tint carries the
    # checkpoint hue either way; what it may not do is fall below the paper.  A centroid
    # is still 2.6 times the diameter and at full strength, so the two ranks of mark
    # separate by size and by strength rather than by size alone.
    ax.scatter(g.v3_zscore, g.decima_log_gap, s=5.0, color=tint(colour, 0.44),
               linewidths=0, alpha=0.95, zorder=2)

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    obstacles = [tb.get_window_extent(r).padded(TB_PAD)]
    marks = {}
    for tissue in TISSUES:
        row = c.loc[tissue]
        is_late = model == 'zebrahub' and tissue in LATE
        size = MARK_S
        ax.scatter([row.x], [row.y], s=size, marker='o', zorder=4,
                   facecolors='white' if is_late else colour,
                   edgecolors=colour, linewidths=1.1 if is_late else 0.6)
        px, py = ax.transData.transform((row.x, row.y))
        # The true drawn radius of a centroid mark.  A LEADER clears this and nothing
        # more, so it can still thread the band of means; a LABEL clears this plus
        # LABEL_CLEAR_PT, which is checked against the circle in ``try_place_labels``
        # rather than against a square obstacle that would over-reject at its corners.
        rad = np.sqrt(size) / 72 * fig.dpi / 2 + MARK_PAD
        marks[tissue] = (px, py, rad)
    labels, depth, far, bind, lead = label_every_centroid(ax, c, obstacles, marks, letter)

    panel_header(fig, letter, title, sub, bg_note)
    return ax, len(labels), dict(labels=len(labels), ring=depth,
                                 furthest_name_pt=far, worst_binding_pt=bind,
                                 shortest_leader_pt=lead)


def forest_panel(fig, within, findings):
    ax = ax_at(fig, AX_X['c'], Y_AX, FOREST_W, PANEL_H, frame=True)
    order = findings['row_order']
    ypos = {t: i for i, t in enumerate(order)}
    sep = len(order) + 0.45                       # rule between tissues and summaries
    #: The summary pair carries the panel's whole argument, so it gets a third of the
    #: plotting height rather than the sliver left over after seven tissue rows.  A review
    #: found the two decisive rows "at the bottom with only modestly heavier intervals";
    #: the room below each one is what the estimate, interval and p value are printed in.
    summary_y = {'pooled': sep + 1.15, 'within': sep + 3.60}
    #: Room below the within-tissue row, in data units, for the three lines printed under
    #: it.  Raised from 4.30 when the two result lines went to RESULT and the qualification
    #: to BODY: the block grew by about a fifth of an inch and the assert at the foot of
    #: this function measured the overrun rather than leaving it to be seen.
    BOTTOM = summary_y['within'] + 5.60
    #: Half the vertical separation of a row's two checkpoint marks.  A reader groups by
    #: proximity, so the two marks ON a row have to sit closer together than the nearest
    #: marks of ADJACENT rows, or the amber of one summary row reads as belonging to the
    #: blue of the other.  Asserted, because the two spacings are set independently.
    OFF = 0.23
    gap = summary_y['within'] - summary_y['pooled']
    assert gap - 2 * OFF > 2 * OFF + 0.1, (
        f'the two summary rows are {gap:.2f} apart, which leaves {gap - 2 * OFF:.2f} '
        f'between rows against {2 * OFF:.2f} within one; widen the summary gap')
    assert 1.0 - 2 * OFF > 2 * OFF * 0.6, 'the tissue rows group across rather than within'
    span = BOTTOM + 1.25
    assert (BOTTOM - sep) / span > 0.30, (
        f'the summary block is {(BOTTOM - sep) / span:.0%} of the plotting height; it '
        'carries the panel argument and may not be the leftover under seven tissue rows')

    # The zero reference stops under the last row it serves.  Run full height it strikes
    # through the summary numbers set below the within-tissue row, which at a glance
    # cancels the very estimate the panel exists to show.
    ax.plot([0, 0], [-1.25, summary_y['within'] + OFF + 0.22], color=GREY['rule'],
            lw=0.4, ls=(0, (2.5, 2)), zorder=1, clip_on=False, solid_capstyle='butt')
    ax.axhline(sep, color=STRUCT['edge'], lw=0.5, zorder=1)

    for model, off in (('zebrahub', -OFF), ('daniocell', OFF)):
        colour = CHECKPOINT[model]
        s = within[within.model == model].set_index('tissue')
        for tissue in order:
            r = s.loc[tissue]
            y = ypos[tissue] + off
            # Open where the background denominator differs: the same mark panel a uses for
            # the two tissues Zebrahub scores at 19 hpf against 26 heads, not 24.
            is_late = model == 'zebrahub' and tissue in LATE
            ax.plot([r.ci_lo, r.ci_hi], [y, y], color=tint(colour, 0.45), lw=1.0,
                    solid_capstyle='butt', zorder=2)
            ax.plot([r.rho], [y], marker='o', ms=2.9, zorder=3,
                    color='white' if is_late else colour, mec=colour,
                    mew=0.9 if is_late else 0.35)
        # The summary marks are the same circle, larger, on a thicker interval.  An earlier
        # revision made them diamonds, which asked a reader to decode a shape that the
        # separator rule and the heavier row label already say.
        p = findings['pooled'][model]
        for key, lo, hi, rho in (('pooled', p['lo'], p['hi'], p['rho']),
                                 ('within', p['within_lo'], p['within_hi'],
                                  p['within_rho'])):
            y = summary_y[key] + off
            ax.plot([lo, hi], [y, y], color=tint(colour, 0.28), lw=1.7,
                    solid_capstyle='butt', zorder=2)
            ax.plot([rho], [y], marker='o', ms=4.2, color=colour,
                    mec='white', mew=0.45, zorder=3)

    # Row labels are drawn by hand and set flush against the axis, so each name binds to
    # the pair of marks on its own row rather than floating at the end of a gap.
    ax.set_yticks([])
    ax.set_ylim(BOTTOM, -1.25)
    ax.set_xlim(-0.95, 0.95)
    ax.set_xticks([-0.5, 0, 0.5])
    ax.set_xlabel('Spearman ρ (95% interval)', fontsize=SMALL, labelpad=2)
    tidy(ax)
    # No left spine.  The y axis here is a list of names, not a scale, so the spine
    # measures nothing -- and at the foot of the panel it ran straight through the four
    # summary lines, breaking each one between the interval and its p value.  A rule that
    # encodes nothing and strikes through the panel's own result is ink to erase.
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y', length=0, labelleft=False)
    ax.tick_params(axis='x', labelsize=SMALL)

    tr = ax.get_yaxis_transform()
    r = fig.canvas.get_renderer()
    names = []
    for tissue in order:
        names.append(ax.text(-0.035, ypos[tissue], LABEL[tissue], transform=tr, ha='right',
                             va='center', fontsize=SMALL, color=STRUCT['text'],
                             clip_on=False))
    # The two summary names are set at BODY, the size of a panel title, and the seven
    # tissue names stay at SMALL.  A review found the decisive rows set smaller than the
    # footer qualifications, which inverts the page: the result has to be the strongest
    # type below the panel titles, and the caveats have to be subordinate to it.
    # They are also set FLUSH LEFT at NAME_X, where the lines below them start, so each
    # summary row reads as one block: name, what the row is, the number.  The seven tissue
    # names stay flush against the axis, beside the marks they belong to.
    for key, text in (('pooled', 'Pooled across tissues'), ('within', 'Ranked within tissue')):
        names.append(ax.text(NAME_X, summary_y[key], text, transform=tr, ha='left',
                             va='center', fontsize=BODY, color=STRUCT['text'],
                             fontfamily=EMPH_CHAIN, clip_on=False))
    fig.canvas.draw()
    # The names hang to the left of the axes and the header block is placed against
    # NAME_X.  If a name ever reaches further left than that, the header and the names
    # stop sharing an edge and the column reads as two ragged blocks.
    left_in = min(t.get_window_extent(r).x0 for t in names) / fig.dpi
    assert left_in >= HEAD_X['c'] - 0.02, (
        f"panel c's longest row name starts at {left_in:.2f} in, left of the header block "
        f"at {HEAD_X['c']:.2f} in; make NAME_X more negative or shorten the name")

    # The one thing the panel argues: the blue pooled estimate and the blue within-tissue
    # estimate do not agree.  Estimate, interval and p value are set TOGETHER on one line
    # under the blue mark of their own row, in the DanioCell hue, so the comparison a
    # reader has to make is one eye movement.  A previous revision put the estimate beside
    # the marker, the p value in the header above the plot and the interval nowhere, and a
    # review could not assemble the inference from the three.  Earlier revisions than that
    # drew a curved arrow whose head landed near +0.20 instead of +0.08.
    #
    # Each line is set in FIGURE space, left-flush with its own row name, and wraps into
    # the whole column rather than into the 1.30 in of the forest axes.  That is what buys
    # the BODY size: at SMALL the numbers fitted the narrow measure and were the weakest
    # type on the page.
    pb = findings['pooled']['daniocell']
    blue = CHECKPOINT['daniocell']
    numbers = {
        'pooled': f"{num(pb['rho'])}  [{num(pb['lo'])}, {num(pb['hi'])}]   "
                  f"p = {sci(pb['p'])}",
        'within': f"{num(pb['within_rho'])}  [{num(pb['within_lo'])}, "
                  f"{num(pb['within_hi'])}]   p = {pb['within_p']:.2f}",
    }
    below = []

    # The pooled row's numbers sit between the two summary rows, so the zero reference has
    # to pass them to reach the within-tissue row it also serves.  A dashed rule through a
    # printed estimate reads as a strikethrough over the number the panel argues from, so
    # every line in these stacks knocks a white break out of whatever it crosses.
    halo = [patheffects.withStroke(linewidth=2.4, foreground='white')]

    def stack(key, lines, gap_pt=5.0):
        """Left-flush text under a summary row, in figure space, measured as it is laid.

        A line may ask for extra clear paper above it with a fifth element, in inches.
        """
        y_in = H - ax.transData.transform((0.0, summary_y[key] + OFF))[1] / fig.dpi
        y_in += gap_pt / 72
        for text, size, colour, fam, *lead in lines:
            y_in += lead[0] if lead else 0.0
            t = fig.text(HEAD_X['c'] / W, 1 - y_in / H,
                         wrap(fig, text, HEAD_W['c'], size), fontsize=size, color=colour,
                         fontfamily=fam, va='top', linespacing=1.35, zorder=5,
                         path_effects=halo)
            y_in += t.get_window_extent(r).height / fig.dpi + 0.030
            below.append(t)

    stack('pooled', [(numbers['pooled'], RESULT, blue, EMPH_CHAIN)])
    # What the row IS, directly under the row's own name, in the body ink.  A review read
    # the decisive row without knowing that BOTH variables are ranked inside each tissue
    # and the ranks then pooled; that definition used to sit in the pale header paragraph
    # above the whole forest, separated from the row by seven tissue lines.
    #
    # The qualification below the number sits with the number it qualifies, not in a
    # distant footer: n = 20 over a range restricted by construction cannot exclude a
    # within-tissue association, and the attenuation must not be read as absence.
    stack('within', [
        # At SMALL a review found that "the sentence needed to interpret the within-tissue
        # statistic requires close reading" at 170 mm, and asked for at least 7 pt.  The
        # house scale is 8, 6 and 5, so this takes BODY: the same size as the number under
        # it, in the regular cut and the body ink, so the blue heavier-cut number is still
        # the strongest thing in the block.  BODY is also a wider measure per character,
        # which is why the sentence lost "all 140 pairs": at 8 pt that wrapped to two
        # lines and the definition stopped sitting on one line under its own row name.
        ('Both axes ranked within tissue, then pooled.', BODY, STRUCT['text'], None),
        (numbers['within'], RESULT, blue, EMPH_CHAIN),
        # The limit on what the attenuation means, set at BODY rather than SMALL.  A
        # review found this line "approximately 6 pt at final size ... substantially
        # smaller than the construct and coverage qualifications below", which inverts the
        # page: a qualification that decides how the panel's own result may be read cannot
        # be the smallest type while a provenance note in the footer is larger.  It also
        # absorbed the selection rule that used to sit in the footer's Statistics line,
        # because the restricted range IS the top-20 selection and the two sat a page
        # apart.  The extra sixteenth of an inch above it separates it from the number it
        # qualifies, so it reads as a second statement rather than as a third line of one.
        (f"Uncertain, not excluded: n = {findings['n_per_tissue']} top-ranked "
         'peaks per tissue, a restricted range.', BODY, STRUCT['text'], None, 0.055),
    ])

    # Nothing below the blue summary marks may run into the x axis.  The block is measured
    # after it is drawn, because its height depends on where ``wrap`` broke each line.
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    # Display pixels, which run UP the page whatever the data axis does.
    low = min(t.get_window_extent(r).y0 for t in below)
    floor = ax.get_window_extent(r).y0
    assert low >= floor + 1, (
        f'the summary numbers run {(floor - low) / fig.dpi:.2f} in past the bottom of '
        'panel c; raise BOTTOM or cut a line')
    # And the summary block may not be loose either: a gap under it is room panel c owes
    # to the two results above, which a review found starved of space.
    assert (low - floor) / fig.dpi <= 0.26, (
        f'the summary block stops {(low - floor) / fig.dpi:.2f} in above the bottom of '
        'panel c; lower BOTTOM so the two results take the room')

    panel_header(
        fig, 'c', 'Pooled association attenuates within tissue',
        # "BH" was an abbreviation the page never expanded; the footer's Statistics line
        # names Benjamini-Hochberg, and "q" over 14 is what binds the two.
        f"No tissue test survives correction "
        f"(min q = {findings['min_q']:.2f} over {findings['within_tissue_tests']})",
        # What the row carries is now stated AT the row, so it is not repeated here.  What
        # is left is the one thing the marks cannot say: the amber and blue rows do not
        # share a background CONSTRUCTION, one being a single timepoint and the other a bin
        # pooled over 14-21 hpf.  Row order is a fact about the drawing and lives in
        # caption.md.
        # Three lines of 6 pt prose above the forest is room the two results below it
        # want, and a review asked for it back.  Every fact survives the cut: all three
        # denominators, what an open mark means, and that the amber and blue rows are
        # built against two different background CONSTRUCTIONS.
        f"Open marks: B = {findings['background_tasks']['zebrahub/19hpf']} at 19 hpf, not "
        f"{findings['background_tasks']['zebrahub/16hpf']}. Amber rows use one timepoint, "
        f"blue {findings['background_tasks']['daniocell/14-21']} heads pooled over "
        '14–21 hpf.')
    # Each series labelled beside its own marker on a key row above the first tissue.  No
    # legend box, and the key mark is the same circle the rows use.  The DOT carries the
    # hue and the NAME is set in the body ink: the dot is what the reader matches against
    # the rows, and amber lettering at 6 pt is the first thing an uncoated press loses.
    for model, x0 in (('zebrahub', -0.90), ('daniocell', 0.02)):
        ax.plot([x0], [-0.95], marker='o', ms=2.9, color=CHECKPOINT[model],
                mec='white', mew=0.35, clip_on=False, zorder=3)
        ax.text(x0 + 0.07, -0.95, MODEL_NAME[model], ha='left', va='center',
                fontsize=SMALL, color=STRUCT['text'], clip_on=False)
    return ax


def num(v, places=2, sign=True):
    """A signed number with a real minus sign, so the page is typographically one piece."""
    s = f'{v:+.{places}f}' if sign else f'{v:.{places}f}'
    return s.replace('-', '−')


def sci(p):
    """A p-value as m x 10^-k, so the page never prints '2e-07'."""
    exp = int(np.floor(np.log10(p)))
    mant = p / 10 ** exp
    sup = str(abs(exp)).translate(str.maketrans('0123456789', '⁰¹²³'
                                                '⁴⁵⁶⁷⁸⁹'))
    return f'{mant:.0f} × 10⁻{sup}'


def wrap_lines(fig, text, max_in, fontsize=SMALL, first_in=None):
    """Greedy word wrap, measured with the real renderer rather than by character count.

    A character-count wrap is wrong for a proportional face and silently runs text off the
    page, which is how the first build of this footer failed.

    *first_in* shortens the FIRST line only, for a label set inline ahead of the sentence.
    The continuation lines then run the full measure instead of hanging under the label,
    which in a 2.9 in footer column is the difference between a 43 and a 57 character line.
    """
    r = fig.canvas.get_renderer()
    probe = fig.text(0, -2, '', fontsize=fontsize)
    limit = max_in * fig.dpi
    first = limit if first_in is None else first_in * fig.dpi

    def width(s):
        probe.set_text(s)
        return probe.get_window_extent(r).width

    lines, cur = [], ''
    for word in text.split(' '):
        trial = f'{cur} {word}'.strip()
        cap = first if not lines else limit
        if cur and width(trial) > cap:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    over = max(width(s) - (first if i == 0 else limit) for i, s in enumerate(lines))
    widest = max(lines, key=width)
    probe.remove()
    assert over <= 1, (
        f'a line will not fit the {max_in:.2f} in column: {widest!r} '
        f'overruns by {over / fig.dpi:.3f} in')
    return lines


def wrap(fig, text, max_in, fontsize=SMALL):
    """:func:`wrap_lines` as one newline-joined string."""
    return '\n'.join(wrap_lines(fig, text, max_in, fontsize))


def line_height(fig, fontsize, linespacing):
    """Baseline-to-baseline distance in inches, measured rather than assumed."""
    r = fig.canvas.get_renderer()
    probe = fig.text(0, -2, 'Xg', fontsize=fontsize, linespacing=linespacing)
    one = probe.get_window_extent(r).height
    probe.set_text('Xg\nXg')
    two = probe.get_window_extent(r).height
    probe.remove()
    return (two - one) / fig.dpi


def footer(fig, findings):
    """The four commitments this figure has to keep, plus the one open question.

    Set in the body ink, not in a grey.  A review found the block "approximately 28% of the
    page ... in predominantly light grey" and the qualifications "difficult to absorb at
    170 mm", which is the same defect as the 6 pt revision before it: present without being
    readable.  Two changes.  The sentences take ``STRUCT['text']``, the ink the panel titles
    use, so only the heavier cut of the lead word separates a label from its statement.  And
    the block runs in two columns of about 2.9 in, so a line is roughly 55 characters rather
    than the 110 a single 6 in measure gave.

    Process narration is gone.  "Verified against the frozen as-run code" described the
    build, not the result; the assertions that do that verifying are in ``asrun_scaffold``
    and the method is in caption.md, which is where explanation belongs.
    """
    d = findings
    sz, sa = d['sensitivity']['daniocell']['eps'], d['sensitivity']['daniocell']['alt']
    cz, cd = d['coverage']['zebrahub'], d['coverage']['daniocell']
    sc = d['scaffold']
    pw = d['pooled']['daniocell']
    # (lead, sentence, column).  Column 2 is the full-width row under both.
    #
    # EVERY SENTENCE HERE IS AT ITS SHORTEST.  A review measured this block at "roughly the
    # bottom quarter of the page, with text comparable in size to the two decisive
    # numerical lines", and the fix is fewer words, not smaller ones: the caveats have to
    # stay at the size of the result to be read at all, so what makes them subordinate is
    # that there are four short ones rather than four long ones.  Each entry below is two
    # lines, and the build prints the line count so a sentence that grows back is visible.
    lines = [
        # The objective itself is the y axis label of panel a; it is not restated here.
        # The plotted RANGE at the alternative epsilon moved to caption.md.  The pooled rho
        # is the number this figure argues from, so it is the one the sensitivity reports.
        (f'ε = {EPS}',
         (f"ε is 0, {EPS} or {EPS_ALT} across this set, so log gaps do not compare "
          f"between items. At ε = {EPS_ALT}, pooled ρ is {num(sa['rho'])}."),
         0, STRUCT['text']),
        # The three denominators themselves are stated under the panel each one belongs
        # to, which is where a reader needs them.  What is left here is the definition of
        # B and the scale of each checkpoint, which is what stops "14-21 hpf" and
        # "16 hpf" being read as two windows on one atlas.  The stage COUNTS went with
        # them: the author note below states DanioCell's, and Zebrahub's was carrying no
        # argument on this page.
        # BOTH endpoints in dpf.  The two atlases are quoted in different units everywhere
        # else on the page -- 16 hpf against a 14-21 hpf bin -- and one unit here is what
        # makes "to 10" against "to 5" a contrast a reader can see without converting.
        # The lead is "T and B", not "Background", and the sentence runs straight out of
        # it.  A label is read, so it is part of the measure: "Background" spent a fifth
        # of the first line saying what the sentence then said again, and that fifth was
        # the line this entry had to wrap onto.
        ('T and B',
         (f"one head and the mean of the rest at that stage. Zebrahub: "
          f"{d['checkpoint_heads']['zebrahub']} heads to {cz['last_h'] / 24:.0f} dpf, "
          f"DanioCell: {d['checkpoint_heads']['daniocell']:,} to {cd['last_h'] / 24:.0f} "
          f"dpf."), 1, STRUCT['text']),
        # The 717 bp cargo length is in caption.md.  "A third construct" went with it: the
        # construct is NAMED and the comparison is REFUSED in the same sentence, which is
        # the whole of what the honesty rule asks for, and counting the constructs was
        # framing on top of both.
        ('Construct',
         (f"{sc['insertion_site']} + {sc['cargo']}, no minimal promoter. T is never "
          f"plotted and does not compare between items."),
         1, STRUCT['text']),  # under Background
        # NOT "Spearman rho; ...": panel c's own x axis already reads "Spearman rho
        # (95% interval)".  The three n values went to caption.md as well: n = 20 is
        # printed under the within-tissue estimate it qualifies and n = 140 in the headers
        # of a and b, so the only one this line was carrying alone was 133.
        # The SE is NAMED and all three n values are distinguished.  A review read
        # "Fisher-z intervals" and could not tell which of the three samples on the page
        # any one interval was built on, nor that the Spearman SE is Bonett-Wright rather
        # than the 1/(n-3) one a reader assumes from Pearson.  The three n values are the
        # three kinds of row: a tissue row, the pooled row, the ranked-within row.
        # The top-20 selection left this line for the within-tissue qualification in
        # panel c, where it explains the restricted range it causes.
        ('Statistics',
         # "pooled" and "within" are the two summary rows' own names, so the three n
         # values bind to the three kinds of row without spelling either out again.  That
         # is what keeps this entry to two lines; "133 ranked within" takes three.
         (f"Fisher-z (Bonett–Wright SE); n = {d['n_per_tissue']} per tissue, "
          f"{pw['within_n']} pooled, {pw['within_n_eff']} within. "
          f"Benjamini–Hochberg over {d['within_tissue_tests']} tests."),
         0, STRUCT['text']),
        # The accent is on the LABEL alone.  A whole vermillion sentence was the strongest
        # text on the page and outranked the scientific result above it.
        # Two things, and the second is a limit of this build rather than a defect in it.
        # Everything else on this page is re-derived from the frozen inputs beside it;
        # what eps and what construct the OTHER SI items used cannot be reached from here,
        # and a claim about another figure that this one cannot check has to say so.
        # "AUTHOR TO CHECK" in capitals was the strongest word on the page: a review found
        # it supplying "another strong focal point" beside the two results it is
        # subordinate to.  Capitals are a second emphasis on top of the accent hue and the
        # heavier cut, and the hue alone is enough to find the line.  The sentence keeps
        # every fact; only the shouting is gone.
        ('Author to check',
         (f"DanioCell's task table gives {cd['n_stages']} stage bins, not the 10 quoted "
          f"elsewhere in this SI set. ε and construct values quoted here for other items "
          f"come from the SI-set record, not from this build."),
         2, STRUCT['text']),
    ]

    r = fig.canvas.get_renderer()
    full = W - PAD_L - PAD_R
    col_w = (full - FOOT_GAP) / 2
    col_x = (PAD_L, PAD_L + col_w + FOOT_GAP)

    def lead_in(s):
        probe = fig.text(0, -2, s + '   ', fontsize=BODY, fontfamily=EMPH_CHAIN)
        w = probe.get_window_extent(r).width / fig.dpi
        probe.remove()
        return w

    # The label sits INLINE and only the first line clears it.  A hanging indent under a
    # 0.75 in label leaves 2.1 in of a 2.9 in column, which is a 43 character line; running
    # the continuations full measure gets 57 and takes two lines off this block.
    # 1.38, down from 1.45.  A footnote block set at the same leading as running prose
    # reads as a fifth paragraph of the figure; tighter leading is what says "subordinate"
    # without taking the type below the size at which it can be read at 170 mm.
    lh = line_height(fig, BODY, 1.38)
    y = {0: Y_FOOT, 1: Y_FOOT, 2: None}
    counted = {}
    for lead, text, c, colour in lines:
        if c == 2:
            y[2] = max(y[0], y[1]) + 0.055
            x0, wid = PAD_L, full
        else:
            x0, wid = col_x[c], col_w
        ind = lead_in(lead)
        assert ind < 0.62 * wid, (
            f'the footer label {lead!r} takes {ind:.2f} in of a {wid:.2f} in column; '
            'shorten it')
        fig.text(x0 / W, 1 - y[c] / H, lead, fontsize=BODY, fontfamily=EMPH_CHAIN,
                 va='top', color=WARN if c == 2 else STRUCT['text'])
        rows = wrap_lines(fig, text, wid, BODY, first_in=wid - ind)
        fig.text((x0 + ind) / W, 1 - y[c] / H, rows[0], fontsize=BODY, va='top',
                 color=colour)
        if len(rows) > 1:
            fig.text(x0 / W, 1 - (y[c] + lh) / H, '\n'.join(rows[1:]), fontsize=BODY,
                     va='top', color=colour, linespacing=1.38)
        y[c] += len(rows) * lh + 0.065
        counted[lead] = len(rows)
    bottom = y[2]
    assert bottom <= H - 0.04, (
        f'the footer runs {bottom - H + 0.04:.2f} in past the page bottom; raise H or cut '
        'a sentence that earns less than the ones above it')
    # Tighter than the 0.34 this used to allow.  A review measured the block at "roughly
    # the bottom quarter of the page", and a dead band under it is the cheapest quarter
    # inch of that quarter to give back.
    assert bottom >= H - 0.14, (
        f'the footer stops {H - bottom:.2f} in short of the page bottom; lower H so the '
        'figure carries no dead band')
    # The two columns must end level.  A column three lines longer than its neighbour
    # sets the height of the whole block and leaves the other one's room unused.
    assert abs(y[0] - y[1]) <= 1.2 * lh, (
        f'the footer columns end {abs(y[0] - y[1]):.2f} in apart; move a sentence or '
        'shorten the longer column')
    return bottom, counted


def count_words(fig):
    """How many words the page carries, excluding axis tick numerals.

    The skill's rule is that text stripped from a panel reappears in the caption unmeasured.
    The same trap applies inside one page: a caveat moved from a panel into a footer is only
    cheaper if somebody counts it.  Printed on every build.
    """
    skip = set()
    for ax in fig.axes:
        for t in list(ax.get_xticklabels()) + list(ax.get_yticklabels()):
            skip.add(id(t))
    n = 0
    for t in fig.findobj(matplotlib.text.Text):
        if id(t) in skip or not t.get_visible():
            continue
        n += len(t.get_text().split())
    return n


def assert_type_floor(fig, floor=SMALL):
    """Nothing a reader must read may fall below the house floor.

    The floor is SMALL, not TINY: TINY is for a unit or a scale bar, and every piece of
    type on this figure is a number or a name a reader has to read.
    """
    small = [(t.get_text()[:40], t.get_fontsize()) for t in fig.findobj(matplotlib.text.Text)
             if t.get_text().strip() and t.get_fontsize() < floor]
    assert not small, f'type below {floor} pt: {small}'


def assert_inside(fig):
    """No text may be clipped by the page edge."""
    r = fig.canvas.get_renderer()
    w, h = fig.get_size_inches() * fig.dpi
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_text().strip() or not t.get_visible():
            continue
        b = t.get_window_extent(r)
        assert b.x0 >= -1 and b.x1 <= w + 1, f'text runs off the page: {t.get_text()[:60]!r}'
        assert b.y0 >= -1 and b.y1 <= h + 1, f'text runs off the page: {t.get_text()[:60]!r}'


def draw(df, within, cent, findings):
    resolved = apply()
    fig = plt.figure(figsize=(W, H), facecolor='white')

    fig.text(PAD_L / W, 1 - Y_TITLE / H,
             'Supplementary Figure 6   Accessibility rank and predicted specificity',
             fontsize=BODY, fontfamily=EMPH_CHAIN, va='top', color=STRUCT['text'])
    # The subtitle is the one reading instruction the page carries, because there is no
    # legend: it says what a large mark is.  A review asked for that clause to move into
    # the caption entirely.  It is in the caption, and five words of it stay here: the two
    # mark sizes are the only encoding on the page that nothing else explains, and a
    # reader who meets 7 large marks over 140 small ones with no statement can read them
    # as a second dataset rather than as summaries of the first.  What did go is the
    # phrase "in a and b", which the panel letters say, and "seven", which the seven names
    # in each panel say.
    fig.text(PAD_L / W, 1 - Y_SUB / H,
             wrap(fig, '140 ATAC peaks scored by two DanioDecima checkpoints; large marks '
                       'are tissue means. Model predictions, not measurements.',
                  W - PAD_L - PAD_R),
             fontsize=SMALL, va='top', color=STRUCT['text'], linespacing=1.5)

    lo = min(-2.0, df.decima_log_gap.min() - 0.15)
    hi = max(2.3, df.decima_log_gap.max() + 0.15)
    pz, pd_ = findings['pooled']['zebrahub'], findings['pooled']['daniocell']
    fits = []
    fits.append(scatter_panel(
        fig, df, cent, 'zebrahub', 'a', AX_X['a'], (lo, hi),
        f"B: {findings['background_tasks']['zebrahub/16hpf']} heads at 16 hpf, "
        f"{findings['background_tasks']['zebrahub/19hpf']} at 19 hpf (open marks)",
        # "No pooled association" asserts an absence that p = 0.80 at n = 140 does not
        # establish.  The title now says where the estimate sits, which is what was
        # measured, and the interval in panel c carries how wide it is.
        'Zebrahub: pooled ρ near zero',
        f"ρ = {num(pz['rho'])}, p = {pz['p']:.2f}, n = {pz['n']} peaks"))
    fits.append(scatter_panel(
        fig, df, cent, 'daniocell', 'b', AX_X['b'], (lo, hi),
        f"B: {findings['background_tasks']['daniocell/14-21']} heads, pooled "
        "14–21 hpf bin",
        # NOT "the tissue means rise".  A review checked that claim against the panel and
        # it does not hold as drawn: optic cup's mean sits below several means to its
        # left, and hatching gland's below hemangioblasts'.  The pooled rank statistic is
        # positive; the sequence of seven means is not monotone, and the title may only
        # claim the statistic that was computed.
        'DanioCell: pooled ρ is positive',
        f"ρ = {num(pd_['rho'])}, p = {sci(pd_['p'])}, n = {pd_['n']} peaks"))
    forest_panel(fig, within, findings)
    bottom, foot_lines = footer(fig, findings)

    fig.canvas.draw()
    assert_type_floor(fig)
    assert_inside(fig)
    words = count_words(fig)
    paths = save_all(fig, OUT)
    plt.close(fig)
    return (resolved, paths, {k: d for (_, _, d), k in zip(fits, ('a', 'b'))},
            words, foot_lines, bottom)


def main():
    df, within, cent, findings = derive()
    within.to_csv(DATA / 'correlations_recomputed.csv', index=False)
    (DATA / 'statistics.json').write_text(json.dumps(findings, indent=2) + '\n')
    resolved, paths, fits, words, foot_lines, bottom = draw(df, within, cent, findings)
    print(json.dumps({'font': resolved, 'height_mm': round(H * 25.4, 1),
                      'width_mm': round(W * 25.4, 1),
                      'words_on_page': words,
                      # What the lower block costs the page, as a share of the height and
                      # as the wrapped line count of each entry.  A review measured this
                      # block by eye at "roughly the bottom quarter"; it is now measured
                      # on every build instead.
                      'footer_share': round((H - Y_FOOT) / H, 3),
                      'footer_lines': foot_lines,
                      'footer_slack_in': round(H - bottom, 3),
                      'outputs': {k: str(v) for k, v in paths.items()},
                      'centroid_labels': fits,
                      **{k: findings[k] for k in
                         ('epsilon', 'background_tasks', 'checkpoint_heads', 'coverage',
                          'scaffold', 'within_tissue_tests', 'nominal_p_lt_005',
                          'bh_q_lt_005')}},
                     indent=2))
    for m in MODELS:
        p = findings['pooled'][m]
        print(f"  {m:10s} pooled rho {p['rho']:+.4f} [{p['lo']:+.3f}, {p['hi']:+.3f}]  "
              f"within-tissue rho {p['within_rho']:+.4f} "
              f"[{p['within_lo']:+.3f}, {p['within_hi']:+.3f}]  p = {p['within_p']:.3f}  "
              f"(n_eff = {p['within_n_eff']})")


if __name__ == '__main__':
    main()
