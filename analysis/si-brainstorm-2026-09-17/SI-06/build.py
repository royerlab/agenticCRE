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

#: The size the one decisive number is set at.  The author's ruling of 2026-11-08 gives
#: 8 pt to a panel letter and to a header and 6 pt to everything else, so a result line
#: takes SMALL like the rest of the page.  What separates it is the heavier cut, the
#: checkpoint hue and the fact that it is now the only number printed in the panel: the
#: sentences that used to outnumber it are in the legend.
RESULT = SMALL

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
#: Half-height, in points, of the band the T = B rule fences off for the label search.
#: A review found a name lying along that rule in panel b with the dashes running through
#: the word.  This is a constraint on the search like the three above, so it is kept small:
#: a name may sit beside the rule and may not sit on it.
ZERO_PAD = 2.0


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
#: PAD_L is the left edge of panel a's AXES.  Its y-axis label and tick numbers hang to
#: the left of it, and panel a's letter hangs to the left of those, at the page edge.
#: 0.40 in leaves the letter clear paper on both sides once the y label is one line.
PAD_L, PAD_R = 0.40, 0.10
PANEL_W, FOREST_W = 1.64, 1.19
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
Y_PANEL_TOP = 0.11                   # panel letter, top of its box
Y_AX = 0.29                          # axes top
#: Page height = the axes, plus the x tick numbers and the x-axis label under them.  The
#: title block, the three panel headers and the five-entry footer are gone: the author's
#: ruling of 2026-11-08 sends every sentence to the legend, and the page is not padded to
#: fill what they used to take.  The assert in ``draw`` measures what is actually below
#: the axes and fails if this term stops matching it.
H = Y_AX + PANEL_H + 0.30

#: Clear paper the checker wants between two panels: 4.2 to 8.1 mm, measured ink to ink.
#: Panel b's and panel c's leftmost ink is the panel LETTER, not the axes, so the axes
#: offsets below carry this plus LETTER_GAP.
#: 7.5 mm, the upper half of the band.  It was 6.5 and the widest white INSIDE panel c
#: measured 6.0, which leaves a reader nothing to see a panel edge by; the gap between
#: panels has to win that comparison with room to spare.
COL_GAP = 0.295

AX_X = {'a': PAD_L,
        'b': PAD_L + PANEL_W + COL_GAP + 0.145,
        'c': W - PAD_R - FOREST_W}
#: Panel c's row names hang this far left of its axes, as a fraction of the axes width.
#: They must clear panel b, which the layout assert below checks in inches.
#: The two SUMMARY row names now take SMALL like every other name on the page, so the
#: hang came in from -0.85: "Pooled across tissues" takes about 0.79 in at SMALL against
#: 1.05 in at BODY, and the quarter inch went to the three panels.
NAME_X = -0.706                      # 0.84 in of hang, measured at SMALL
#: Left edge of panel c's name column, and the width a line under a summary row may wrap
#: into.  Panel c is the only column that still prints anything other than a name, a
#: number or an axis, and this is what that one number is measured against.
LETTER_GAP = 0.145                   # panel letter sits this far left of its panel's ink
HEAD_X = {'a': AX_X['a'], 'b': AX_X['b'], 'c': AX_X['c'] + NAME_X * FOREST_W}
HEAD_W = {k: (HEAD_X[nxt] - LETTER_GAP - 0.06 if nxt else W - PAD_R) - HEAD_X[k]
          for k, nxt in (('a', 'b'), ('b', 'c'), ('c', None))}
#: Where each panel's letter sits.  Panel a's goes at the page edge, left of its own y
#: label; b's and c's sit LETTER_GAP left of their panel's leftmost ink, which for c is
#: its row names and not its axes.
LETTER_X = {'a': 0.02, 'b': AX_X['b'] - LETTER_GAP, 'c': HEAD_X['c'] - LETTER_GAP}

#: Ink to ink between two columns, which is what checker S1 measures.  Panel b's and
#: panel c's leftmost ink is the letter.  The band is 4.2 to 8.1 mm.
for _l, _r in (('a', 'b'), ('b', 'c')):
    _gap = LETTER_X[_r] - (AX_X[_l] + PANEL_W)
    assert 0.165 <= _gap <= 0.319, (
        f'the gap from panel {_l} to panel {_r} is {_gap * 25.4:.1f} mm; the checker '
        'wants 4.2 to 8.1 mm between columns')
assert all(v > 0.6 for v in HEAD_W.values()), f'a column collapsed: {HEAD_W}'


def place_letter(fig, letter):
    """The panel's letter, and nothing else above the panel.

    What stood here was a three-line header: the finding, the numbers line and the
    background denominator, once per panel, plus a figure title and subtitle above all
    three.  The author's ruling of 2026-11-08 removes every title and every sentence from
    an SI figure, so all of it is in ``legend.md`` verbatim and the panel keeps the one
    headline number a reader cannot reconstruct from the marks.

    All three letters share one baseline because all three read the same Y_PANEL_TOP.
    """
    panel_letter(fig, letter, LETTER_X[letter] / W, 1 - Y_PANEL_TOP / H)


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
        #
        # Each name carries a white halo.  A review read the names in panel b as competing
        # with the small marks they sit among, "visual noise around already small
        # lettering" at 170 mm.  The halo is not a box and encodes nothing; it knocks a
        # white break out of whatever crosses the glyphs, which is the same device the
        # summary number in panel c uses over the zero rule.  It changes no position: a
        # Text window extent ignores path effects, so the placement search below sees the
        # identical geometry with it and without it.
        #
        # 2.4 pt, up from 1.8.  A second review still found the names "competing directly"
        # with the cloud in panel b, where the search settles at the innermost ring and
        # every name therefore lands on points.  2.4 is the same stroke panel c's number
        # takes over the zero rule, which is 1.2 pt of clear paper around a 6 pt glyph.
        a = ax.annotate(LABEL[tissue], (row.x, row.y), textcoords='offset points',
                        xytext=(dx, dy), fontsize=SMALL, color=STRUCT['text'], zorder=5,
                        ha='right' if dx < 0 else ('center' if dx == 0 else 'left'),
                        va='top' if dy < 0 else 'bottom',
                        path_effects=[patheffects.withStroke(linewidth=2.4,
                                                             foreground='white')])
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


def scatter_panel(fig, df, cent, model, letter, x_in, ylim, rho_text):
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
        # One line, not two.  A two-line rotated label is two lines WIDE, and the second
        # line reached 1.2 mm from the page edge, which left no paper for panel a's own
        # letter to the left of it.  The panel is 2.72 in tall and the line is 1.5 in, so
        # the measure was never the constraint; the width was.
        ax.set_ylabel(f'Predicted specificity, ln(T + {EPS}) − ln(B + {EPS})',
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

    # The one number the panel keeps.  The ruling lets a figure hold the headline
    # statistic a reader needs and sends the test name, the sample size and the p value
    # to the legend, so what is left is the estimate itself, set inside the axes at the
    # top left where neither checkpoint puts a mark.  It is a fixture for the
    # name-placement search below, like the T = B annotation.
    #
    # In the BODY ink, not the checkpoint hue.  The panel holds one checkpoint, so the
    # hue would encode nothing a reader cannot already see, and amber at 6 pt is the
    # weakest ink on the page.  Panel c's number is blue because its row carries two
    # marks and the number has to say which one it belongs to.
    rho = ax.text(0.025, 0.975, rho_text, transform=ax.transAxes, ha='left', va='top',
                  fontsize=SMALL, fontfamily=EMPH_CHAIN, color=STRUCT['text'])

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    # The T = B rule is an obstacle for the placement search, not only its label.  A
    # review found "Epidermis" lying along the dashed line in panel b, with the rule
    # running through the word: a label that sits ON a reference line reads as annotating
    # the line rather than its own mark.  The band is the rule plus ZERO_PAD of paper, so
    # a name may come close to it and may not lie on it.
    clip = ax.get_window_extent(r)
    y0 = ax.transData.transform((XMIN, 0.0))[1]
    half = ZERO_PAD / 72 * fig.dpi
    obstacles = [tb.get_window_extent(r).padded(TB_PAD),
                 rho.get_window_extent(r).padded(MARK_PAD),
                 matplotlib.transforms.Bbox.from_extents(
                     clip.x0, y0 - half, clip.x1, y0 + half)]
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

    place_letter(fig, letter)
    return ax, len(labels), dict(labels=len(labels), ring=depth,
                                 furthest_name_pt=far, worst_binding_pt=bind,
                                 shortest_leader_pt=lead)


def forest_panel(fig, within, findings):
    ax = ax_at(fig, AX_X['c'], Y_AX, FOREST_W, PANEL_H, frame=True)
    order = findings['row_order']
    ypos = {t: i for i, t in enumerate(order)}
    #: The rule between the tissue rows and the summaries, 0.10 of a row pitch below the
    #: last tissue.  Down from 0.45: the summary block lost four of its five lines, so the
    #: whole lower half came up, and the gaps inside the panel now have to stay UNDER the
    #: gap between panels (checker S2).  Every gap below is read against the 1.00 row
    #: pitch for that reason.
    sep = len(order) - 0.10
    #: The summary pair still carries the panel's whole argument, and it still takes about
    #: a third of the plotting height.  It takes it now by having room around two rows
    #: rather than by holding five lines of type.
    summary_y = {'pooled': sep + 0.95, 'within': sep + 2.20}
    #: Room below the within-tissue row, in data units, for the ONE line printed under it.
    #: Down from 5.60, because four of the five lines that used to sit in this block are
    #: sentences and are now in the legend: the pooled number, which panel b already
    #: prints; what the row is; and the limit on reading the attenuation as an absence.
    #: Nothing is printed below the within-tissue row at all now: the one number it keeps
    #: sits ON the row, beside the mark it names.  So the bottom margin is one row pitch.
    BOTTOM = summary_y['within'] + 1.00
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
    # The summary pair still may not be the leftover under seven tissue rows.  The old
    # floor was 0.30 of the plotting height and it measured a block of five printed lines;
    # the block is two rows now, so what says "a different kind of row" is the room around
    # each one.  Both halves are checked: the share below the rule, and the pitch.
    assert (BOTTOM - sep) / span > 0.25, (
        f'the summary block is {(BOTTOM - sep) / span:.0%} of the plotting height; it '
        'carries the panel argument and may not be the leftover under seven tissue rows')
    assert gap >= 1.20, (
        f'the two summary rows sit {gap:.2f} apart against a tissue pitch of 1.00; they '
        'have to read as a different kind of row')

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
    # The two summary names take SMALL, like every other name on the page: the author's
    # ruling of 2026-11-08 keeps 8 pt for a letter and a header and gives 6 pt to the
    # rest.  What makes these two rows read as the panel's result is no longer their size
    # but the heavier cut, the rule above them and the fact that the four sentences that
    # used to crowd them are in the legend.
    # They are set FLUSH LEFT at NAME_X, where the number below them starts, so each
    # summary row reads as one block.  The seven tissue names stay flush against the axis,
    # beside the marks they belong to.
    summary_names = []
    for key, text in (('pooled', 'Pooled across tissues'), ('within', 'Ranked within tissue')):
        t = ax.text(NAME_X, summary_y[key], text, transform=tr, ha='left',
                    va='center', fontsize=SMALL, color=STRUCT['text'],
                    fontfamily=EMPH_CHAIN, clip_on=False)
        names.append(t)
        summary_names.append(t)
    fig.canvas.draw()
    # The names hang to the left of the axes, and the number under the within-tissue row
    # is placed against the same NAME_X.  If a name ever reaches further left than that,
    # the column reads as two ragged blocks.
    left_in = min(t.get_window_extent(r).x0 for t in names) / fig.dpi
    assert left_in >= HEAD_X['c'] - 0.02, (
        f"panel c's longest row name starts at {left_in:.2f} in, left of the name column "
        f"at {HEAD_X['c']:.2f} in; make NAME_X more negative or shorten the name")
    # ...and the hang has to be wide enough that a summary name stops before the axes.
    # It runs rightwards from NAME_X across the gutter, and the first mark it would meet
    # is a tissue interval's left end.
    right_in = max(t.get_window_extent(r).x1 for t in summary_names) / fig.dpi
    assert right_in <= AX_X['c'] + 0.02, (
        f"panel c's longest summary name ends at {right_in:.2f} in, past its axes at "
        f"{AX_X['c']:.2f} in; make NAME_X more negative")

    # The one number panel c keeps: the DanioCell estimate after both axes are ranked
    # inside each tissue.  It is the number this figure exists to put beside the pooled
    # +0.43 that panel b prints, and the only one on the page a reader cannot read off a
    # mark, because the two summary rows carry two checkpoints and a reader has to be
    # told which mark the number belongs to.  The DanioCell hue does that.
    #
    # Its interval and its p value are NOT printed.  The interval is drawn, on an axis
    # that reads "Spearman rho (95% interval)", and the ruling of 2026-11-08 allows one
    # statistic per panel and sends the test name, the sample size and the correction to
    # the legend.  All three are in legend.md, under c.
    pb = findings['pooled']['daniocell']
    blue = CHECKPOINT['daniocell']

    # ON the row, just past the right end of the blue interval, not under the row name.
    # A review measured the old position at "roughly 37 mm from the blue estimate at print
    # size" and found the binding carried by colour alone.  It is a five-character number
    # now that the interval and the p value are in the legend, so it fits beside the mark
    # it belongs to, which is the only placement that does not ask a reader to match a
    # hue across a panel.  The halo keeps the dashed zero rule out of the glyphs.
    rho = ax.text(pb['within_hi'] + 0.08, summary_y['within'] + OFF,
                  f"ρ = {num(pb['within_rho'])}", ha='left', va='center',
                  fontsize=RESULT, color=blue, fontfamily=EMPH_CHAIN, zorder=5,
                  path_effects=[patheffects.withStroke(linewidth=2.4, foreground='white')])

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    box = rho.get_window_extent(r)
    frame = ax.get_window_extent(r)
    assert box.x1 <= frame.x1 - 1, (
        f'the within-tissue number runs {(box.x1 - frame.x1) / fig.dpi:.2f} in past the '
        'right edge of panel c; widen FOREST_W or move the number under its row')
    # It sits on the blue row, so it must start right of where the AMBER within-tissue
    # interval on the same row ends, or a reader can read it as naming that one.
    # Measured rather than assumed: both estimates move with the data.
    amber_hi = findings['pooled']['zebrahub']['within_hi']
    assert box.x0 > ax.transData.transform((amber_hi, 0))[0] + 2, (
        'the within-tissue number starts left of where the amber interval on its own row '
        'ends; it would read as naming the amber estimate')

    place_letter(fig, 'c')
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


def assert_type_sizes(fig):
    """Two sizes on the page, and the larger one only on a panel letter.

    The author's ruling of 2026-11-08.  A header or a title would also be allowed BODY,
    and this figure has neither, so BODY belongs to the three letters alone.  Written as a
    measurement rather than as a convention, because the sizes are set in four functions.
    """
    letters = set('abc')
    sizes = {}
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_text().strip() or not t.get_visible():
            continue
        sizes.setdefault(round(t.get_fontsize(), 1), []).append(t.get_text()[:40])
    assert set(sizes) <= {float(SMALL), float(BODY)}, (
        f'the page sets {sorted(sizes)} pt; the ruling allows {SMALL} and {BODY} only')
    big = [s for s in sizes.get(float(BODY), []) if s not in letters]
    assert not big, f'{BODY} pt is for a panel letter, and these take it too: {big}'


def assert_page_fits(fig):
    """The page is as tall as its ink and no taller.

    H is written as a sum of named terms, so a change to any of them can leave a dead
    band at the foot of the page.  The rule is the author's: never pad a figure to fill a
    page, let it be shorter.
    """
    r = fig.canvas.get_renderer()
    low = min(t.get_window_extent(r).y0 for t in fig.findobj(matplotlib.text.Text)
              if t.get_text().strip() and t.get_visible())
    slack = low / fig.dpi
    assert 0.02 <= slack <= 0.10, (
        f'the lowest ink stops {slack:.3f} in above the page foot; change the last term '
        'of H so the page carries no dead band')
    return slack


def draw(df, within, cent, findings):
    resolved = apply()
    fig = plt.figure(figsize=(W, H), facecolor='white')

    # No figure title, no subtitle and no panel headers.  Rule 3 of the author's ruling of
    # 2026-11-08 removes every title from an SI figure, and rule 4 sends every sentence,
    # footnote, denominator and flag to the legend.  legend.md carries each removed string
    # verbatim under the panel it came from.

    lo = min(-2.0, df.decima_log_gap.min() - 0.15)
    hi = max(2.3, df.decima_log_gap.max() + 0.15)
    pz, pd_ = findings['pooled']['zebrahub'], findings['pooled']['daniocell']
    fits = []
    fits.append(scatter_panel(
        fig, df, cent, 'zebrahub', 'a', AX_X['a'], (lo, hi),
        f"ρ = {num(pz['rho'])}"))
    fits.append(scatter_panel(
        fig, df, cent, 'daniocell', 'b', AX_X['b'], (lo, hi),
        f"ρ = {num(pd_['rho'])}"))
    forest_panel(fig, within, findings)

    fig.canvas.draw()
    assert_type_floor(fig)
    assert_type_sizes(fig)
    assert_inside(fig)
    slack = assert_page_fits(fig)
    words = count_words(fig)
    paths = save_all(fig, OUT)
    plt.close(fig)
    return (resolved, paths, {k: d for (_, _, d), k in zip(fits, ('a', 'b'))},
            words, slack)


def main():
    df, within, cent, findings = derive()
    within.to_csv(DATA / 'correlations_recomputed.csv', index=False)
    (DATA / 'statistics.json').write_text(json.dumps(findings, indent=2) + '\n')
    resolved, paths, fits, words, slack = draw(df, within, cent, findings)
    print(json.dumps({'font': resolved, 'height_mm': round(H * 25.4, 1),
                      'width_mm': round(W * 25.4, 1),
                      'words_on_page': words,
                      # Clear paper under the lowest ink.  The footer it used to measure
                      # is gone; what this now watches is that the page stays as short as
                      # its content.
                      'page_slack_in': round(slack, 3),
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
