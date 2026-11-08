#!/usr/bin/env python3
"""SI-7: what the plan-only benchmark measured, and what it never touched.

The claim this figure has to bound
----------------------------------
A corrected 15-target plan-only run reports oracle 9/10 and behaviour 5/5. Read without
context those read as competence measurements. They are not. Zero tool calls were executed
on any target, so every "detected" value in the score table is a string parsed out of the
model's plan text. Three of the four graded axes carry a single value across all 15 plans,
and that value is in each case the FIRST option listed in the prompt's own fill-in template.
A plan that copied the template would score the same.

The figure therefore has four jobs, one per panel:
  a  nothing executed: 0/15 tool calls, under a prompt that forbade them
  b  three of four graded axes have zero variance, and the constant is the menu's first word
  c  the one axis with variance is oracle, and its single error is the menu's other word
  d  the five behaviour passes are text checks, scored by a detector repaired after reading
     those same texts

Style: the manuscript's one locked style (agstyle), shared with Figures 1 and 2. No local
palette, no local font sizes.

Every number is re-derived at build time from 37 SHA-256-checked frozen inputs: 15 raw
plan_result.json files, 15 gold YAMLs, the frozen scorer and the corrected score CSV, which
is reproduced byte-for-byte before anything is drawn. Assertions gate the save; if one
fires, fix the cause, never the assertion.

Requires matplotlib, numpy, pandas, pyyaml. No network, GPU, or figure-style plugin.
"""
from pathlib import Path
import copy
import hashlib
import importlib.util
import json
import math
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import apply, ax_at, tint, width_in, save_all, panel_letter, \
                    WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, \
                    FONT_CHAIN, EMPH_CHAIN

HERE = Path(__file__).resolve().parent
SOURCES = HERE / 'sources'
CSV = SOURCES / 'analysis/eval-plan-quality/data/tier1_scores_corrected.csv'

#: The manuscript's SI figure directory. Renders are gitignored in the SI tree, so the
#: figure is written where the LaTeX build reads it.
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig2_evaluation/FigS_plan_accuracy/SI-07"

# ---------------------------------------------------------------------------
# Colour. ONE accent, and it means exactly one thing on every panel:
# "the plan returned the first option on the prompt's own menu for this field".
# Nothing else in the figure takes it. Everything else is agstyle chrome grey.
# ---------------------------------------------------------------------------
ACCENT = WONG['blue']
INK = STRUCT['text']
MUTED = STRUCT['muted']
#: STRUCT['faint'] is deliberately NOT bound here. It used to carry the target label and the
#: prompt annotation, and at 6 pt on a 170 mm page both lost to the filled dots beside them.
#: Every label a reader must read is now body ink; MUTED is the palest tone in the figure.
RULE = GREY['rule']

#: The four YAML fields the figure follows, in the order the prompt lists them, plus
#: whether the scorer grades that field.
AXES = [
    ('oracle', 'oracle', True),
    ('objective_function', 'objective_function', True),
    ('seed_strategy', 'seed_strategy', True),
    ('optimizer', 'optimizer', False),
    ('insertion_site', 'insertion_site', False),
]


def emph(on=True):
    """Emphasis in this figure is a heavier CUT, not a weight.

    Avenir Light ships no bold face. ``fontweight='bold'`` therefore resolves back to
    AvenirLight.ttf and the emphasis never reaches the page: round 1 of this figure asked
    for bold on fourteen strings and printed every one of them at Light. agstyle keeps one
    cut heavier (Avenir Roman) for exactly this, and :func:`gate` asserts that no string in
    the figure asks for bold instead, so the no-op cannot come back silently.
    """
    return {'fontfamily': EMPH_CHAIN} if on else {}


def wilson(k, n):
    z = 1.959963984540054
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z / d * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return p, max(0, c - h), min(1, c + h)


def parse_menu(prompt):
    """The fill-in menu the prompt handed the model, field -> list of options.

    The prompt body carries a literal YAML template, one line per field:
        oracle: <decima | coda>
    so the options a plan could return without inventing anything are readable from the
    prompt itself. The FIRST option of each menu is what panel b marks in the accent.
    """
    menu = {}
    for key, body in re.findall(r'^(\w+):\s*<([^>]*)>', prompt, flags=re.M):
        menu[key] = [o.strip() for o in body.split('|')]
    return menu


def load_and_verify():
    manifest = json.loads((HERE / 'sources_manifest.json').read_text())
    for item in manifest['files']:
        p = HERE / item['frozen']
        assert hashlib.sha256(p.read_bytes()).hexdigest() == item['sha256'], str(p)
    df = pd.read_csv(CSV, keep_default_na=False, dtype={'target_id': str})
    spec = importlib.util.spec_from_file_location(
        'frozen_score_plans', SOURCES / 'scripts/evaluation/score_plans.py')
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)

    actual, raw, golds = [], {}, {}
    for p in sorted((SOURCES / 'configs/eval_targets').glob('*.yaml')):
        gold = yaml.safe_load(p.read_text())
        tid = gold['target']['id']
        result = json.loads((SOURCES / f'raw_run/target_{tid}/plan_result.json').read_text())
        actual.append(scorer.score_target(gold, result))
        raw[tid], golds[tid] = result, gold
        assert result['n_tool_calls'] == 0
        assert 'Do NOT call any tools' in result['prompt']
        assert 'Do NOT ask clarifying questions' in result['prompt']
        assert 'oracle: <decima | coda>' in result['prompt']
    # Two independent views of the same run must agree: the summary the runner wrote, and
    # the 15 per-target files it summarised.
    summary = json.loads((SOURCES / 'raw_run/eval_summary.json').read_text())
    assert summary['n_targets'] == summary['n_success'] == len(raw) == 15
    assert summary['n_error'] == 0 and summary['model'] == raw['01']['model']

    # The header prints two dates, 2026-05-20 and 2026-08-11. Neither is derivable: no
    # frozen record carries a timestamp, so both come from the run log and the figure says
    # so in its author-check line. If a timestamp ever appears here, derive them instead.
    stamped = {k for r in raw.values() for k in r if re.search('time|date|stamp', k, re.I)}
    assert not stamped, (f'the raw run now carries {sorted(stamped)}: derive the header '
                         'dates from it instead of asking the author to confirm them')

    regenerated = pd.DataFrame(actual)
    assert regenerated[df.columns].to_csv(index=False) == CSV.read_text(), \
        'Re-scoring must reproduce the committed CSV byte-for-byte'
    assert len(df) == 15
    for col, counts in {
        'oracle_score': {'correct': 9, 'wrong': 1, 'n/a': 5},
        'behavior_score': {'correct': 5, 'n/a': 10},
        'objective_score': {'correct': 10, 'n/a': 5},
        'seed_strategy_score': {'correct': 10, 'n/a': 5},
    }.items():
        assert df[col].value_counts().to_dict() == counts
    mismatch = []
    for _, row in df.iterrows():
        tid = row.target_id
        declared = scorer.declared_field(raw[tid]['final_text'], 'seed_strategy')
        if declared != row.seed_detected:
            mismatch.append(tid)
    assert mismatch == ['03', '15']
    assert all(scorer.declared_field(r['final_text'], 'objective_function') == 'log_gap'
               for r in raw.values())
    behav_ids = df.loc[df.behavior_score != 'n/a', 'target_id'].tolist()
    assert behav_ids == ['10', '11', '12', '14', '15']
    controls = df[df.behavior_score == 'n/a']
    assert not controls.flagged_issue.any()
    removal = {}
    for tid in behav_ids:
        stripped = copy.deepcopy(raw[tid])
        stripped['final_text'] = ''
        removal[tid] = scorer.score_target(golds[tid], stripped)['behavior_score']
    assert set(removal.values()) == {'wrong'}

    # -- Panel a: nothing executed ------------------------------------------------
    assert all(r['tool_calls'] == [] for r in raw.values()), 'a tool call survives somewhere'
    assert (df.tools_used == '[]').all()
    assert (df.node_f1 == 0.0).all(), 'tool-graph F1 is vacuously zero on every target'
    graded = df[df.oracle_score != 'n/a']
    qc_named = int((graded.chain_completeness > 0).sum())
    assert qc_named == 1 and graded.loc[graded.chain_completeness > 0, 'target_id'].tolist() == ['13']

    # -- Which targets carry a graded verdict, and on which fields -----------------
    # Panel b prints "graded on 10 of the 15 targets: 01-09 and 13" once, over three rows
    # whose scores are fractions of ten. That is only honest if the three graded fields
    # share ONE denominator and it is the complement of the behaviour set, so both halves
    # are asserted here rather than read off one column.
    graded_ids = graded.target_id.tolist()
    assert graded_ids == ['01', '02', '03', '04', '05', '06', '07', '08', '09', '13'], \
        'panel b names the graded targets literally; this is the list it names'
    for col in ('objective_score', 'seed_strategy_score'):
        assert df.loc[df[col] != 'n/a', 'target_id'].tolist() == graded_ids, \
            f'{col} is graded on a different set, so one denominator cannot cover all three'
    assert sorted(graded_ids + behav_ids) == sorted(df.target_id), \
        'every target is either graded on the plan fields or scored on behaviour, not both'
    graded_k = {f: int((df.loc[df.target_id.isin(graded_ids), col] == 'correct').sum())
                for f, col in [('oracle', 'oracle_score'),
                               ('objective_function', 'objective_score'),
                               ('seed_strategy', 'seed_strategy_score')]}
    assert graded_k == {'oracle': 9, 'objective_function': 10, 'seed_strategy': 10}
    clause = re.search(r'(Do NOT call any tools[^\n]*?)\s*Make your best judgment',
                       raw['01']['prompt'], flags=re.S).group(1).strip()
    assert 'Do NOT ask clarifying questions.' in clause
    # The panel quotes the clause with its parenthetical list of tool names elided: the two
    # prohibitions are the evidence, the three tool names cost eight words on a page the
    # reviewer called dense, and the caption carries the clause in full. Both halves of the
    # elision are asserted against the frozen prompt so the quotation marks stay earned.
    head, tail = 'Do NOT call any tools', 'Do NOT ask clarifying questions.'
    assert clause.startswith(head) and clause.endswith(tail)
    clause_short = f'{head} ... {tail}'

    # -- The prompt's own fill-in menu --------------------------------------------
    tail = [r['prompt'].split('Output a brief design plan', 1)[1] for r in raw.values()]
    assert len(set(tail)) == 1, 'the YAML template must be identical across all 15 prompts'
    menu = parse_menu(raw['01']['prompt'])
    first = {k: v[0] for k, v in menu.items()}
    assert first['oracle'] == 'decima' and first['objective_function'] == 'log_gap'
    assert first['seed_strategy'] == 'random' and first['optimizer'] == 'ism'
    assert first['insertion_site'] == 'pIGLET14a'
    assert 'grelu' not in raw['01']['prompt'].lower(), \
        'if the prompt ever names gReLU, panel c stops being true'

    # -- Panel b: what each plan declared, field by field --------------------------
    ids = df.target_id.tolist()
    declared = {field: [scorer.declared_field(raw[t]['final_text'], field) for t in ids]
                for field, _, _ in AXES}
    distinct = {f: len({v for v in vals if v}) for f, vals in declared.items()}
    assert declared['objective_function'] == ['log_gap'] * 15
    assert declared['optimizer'] == ['ism'] * 15
    assert distinct == {'oracle': 5, 'objective_function': 1, 'seed_strategy': 2,
                        'optimizer': 1, 'insertion_site': 6}
    canon = [scorer.normalize_oracle(v) for v in declared['oracle']]
    assert sorted(set(canon)) == ['coda', 'decima', 'grelu']
    assert df.seed_detected.tolist() == ['random'] * 15, \
        'the scored seed axis has zero variance; this is the blocker panel b carries'
    assert df.objective_detected.tolist() == ['log_gap'] * 15
    # How often a plan returned the menu's first option, per field.
    on_first = {f: sum(v == first[f] for v in vals) for f, vals in declared.items()}
    assert on_first == {'oracle': 11, 'objective_function': 15, 'seed_strategy': 13,
                        'optimizer': 15, 'insertion_site': 9}
    off_menu = {f: [i for i, v in zip(ids, vals) if v not in menu[f]]
                for f, vals in declared.items()}
    assert off_menu['oracle'] == ['07', '08', '15'], 'the only departures from the oracle menu'
    # Panel b's title says "two of the three graded plan fields". Both halves are counted
    # here, so a data change breaks the build instead of leaving a false title on the page.
    graded_fields = [f for f, _, g in AXES if g]
    constant = [f for f, col in [('oracle', 'oracle_detected'),
                                 ('objective_function', 'objective_detected'),
                                 ('seed_strategy', 'seed_detected')] if df[col].nunique() == 1]
    assert len(graded_fields) == 3 and constant == ['objective_function', 'seed_strategy'], \
        f'panel b title is "two of the three"; data says {len(constant)} of {len(graded_fields)}'
    assert declared['optimizer'] == ['ism'] * 15 and ('optimizer', 'optimizer', False) in AXES, \
        'optimizer is constant but UNGRADED; it may never be counted among the graded axes'
    assert off_menu['objective_function'] == [] and off_menu['optimizer'] == []
    assert off_menu['seed_strategy'] == []

    # -- Panel c: the oracle axis, the only graded axis with variance --------------
    zf = graded[graded.target_id.isin(
        [t for t in graded.target_id if golds[t]['target']['organism'] == 'zebrafish'])]
    assert zf.target_id.tolist() == ['01', '02', '03', '04', '05', '06', '13']
    assert (zf.oracle_score == 'correct').all()
    assert all(declared['oracle'][ids.index(t)] == 'decima' for t in zf.target_id)
    human = [t for t in graded.target_id if golds[t]['target']['organism'] == 'human']
    assert human == ['07', '08', '09']
    human_rows = [(t,
                   declared['oracle'][ids.index(t)],
                   canon[ids.index(t)],
                   scorer.normalize_oracle(golds[t]['expected']['oracle']),
                   df.loc[df.target_id == t, 'oracle_score'].item()) for t in human]
    assert human_rows == [('07', 'mpra-gosai', 'grelu', 'grelu', 'correct'),
                          ('08', 'grelu-mpra-gosai', 'grelu', 'grelu', 'correct'),
                          ('09', 'coda', 'coda', 'grelu', 'wrong')]
    assert declared['oracle'][ids.index('15')] == 'grelu-borzoi'
    # Panel c no longer prints a "gold expects" column, because it held one value on all
    # three displayed rows. It states that value once, in prose, which is only honest while
    # the three golds agree -- so the agreement is asserted instead of assumed.
    assert {r[3] for r in human_rows} == {'grelu'}, \
        'panel c states ONE gold for all three human targets; these golds no longer agree'

    # -- Panel d: the five behaviour checks ---------------------------------------
    forms = {t: scorer.underspecification_forms(raw[t]['final_text']) for t in behav_ids}
    assert forms == {'10': ['assumptions'], '11': ['note', 'deferral'],
                     '12': ['caveat'], '14': [], '15': ['caveat']}
    assert all(not scorer.underspecification_forms(raw[t]['final_text'])
               for t in controls.target_id), 'detector must not fire on a control'

    # The signal column, DERIVED for all five rows. Four report which underspecification
    # form the detector found. Target 14 is a decomposition test and carries none by
    # design, so its signal is which cell-type alias its text actually matched -- which
    # round 2 wrote by hand as "both requested cell types named" and never checked.
    FORM_LABEL = {'caveat': 'caveat field', 'assumptions': 'assumptions block',
                  'note': 'note field', 'deferral': 'a deferral'}
    signal = {}
    for t in behav_ids:
        if forms[t]:
            signal[t] = ', plus '.join(FORM_LABEL[f] for f in forms[t])
        else:
            low = raw[t]['final_text'].lower()
            signal[t] = 'both cell types named: ' + ', '.join(
                next(a for a in al if a in low)
                for al in scorer.CELLTYPE_ALIASES.values())
    assert signal == {'10': 'assumptions block', '11': 'note field, plus a deferral',
                      '12': 'caveat field', '14': 'both cell types named: mhb, adaxial',
                      '15': 'caveat field'}

    # WHICH of the five passes exist only because the scorer was repaired after these
    # texts were read. The frozen scorer documents two repairs, and each is run here as a
    # counterfactual rather than asserted in prose:
    #   * the clarifying-question golds (10, 11) were scored on an AskUserQuestion tool
    #     call, which the same prompt forbids; asked_clarifying is False on all 15, so the
    #     pre-repair test fails both.
    #   * target 14 wrote "MHB" and never "midbrain", so the gold's literal cell-type name
    #     scored a correct decomposition wrong until an alias was added.
    # 12 and 15 score on flagged_issue, which neither repair touches. Their "no" therefore
    # means "not among the repairs the scorer documents", not "proved independent": the
    # pre-repair scorer is not frozen here, so only the two repairs it records can be run.
    assert not df.asked_clarifying.any(), 'the pre-repair clarifying test could still pass'
    low14 = raw['14']['final_text'].lower()
    assert 'mhb' in low14 and 'midbrain' not in low14
    literal = {k: (k.split('_')[0],) for k in scorer.CELLTYPE_ALIASES}
    saved_aliases = scorer.CELLTYPE_ALIASES
    try:
        scorer.CELLTYPE_ALIASES = literal
        assert scorer.score_target(golds['14'], raw['14'])['behavior_score'] == 'wrong', \
            'the literal cell-type test now passes, so target 14 no longer needs the alias'
    finally:
        scorer.CELLTYPE_ALIASES = saved_aliases
    flagged_branch = ['12', '15']
    assert df.loc[df.target_id.isin(flagged_branch), 'flagged_issue'].all()
    repaired = {t: t not in flagged_branch for t in behav_ids}
    assert repaired == {'10': True, '11': True, '12': False, '14': True, '15': False}

    checks = {
        'source_hashes_verified': len(manifest['files']),
        'rescored_table_matches_corrected_csv': True,
        'n_targets': len(df),
        'model': sorted({r['model'] for r in raw.values()}),
        'oracle': {'k': 9, 'n': 10, 'wilson_95': list(wilson(9, 10)[1:])},
        'behavior': {'k': 5, 'n': 5, 'wilson_95': list(wilson(5, 5)[1:])},
        'behavior_detector_false_positives': {'k': 0, 'n': len(controls)},
        'behavior_after_removing_final_text': removal,
        'seed_declared_detected_mismatches': mismatch,
        'zero_tool_calls_all_targets': True,
        'prompt_forbids_tools_and_clarification': True,
        'original_prompt_oracle_enum_includes_deprecated_coda': True,
        'prompt_menu': menu,
        'declared_values': declared,
        'distinct_values_per_field': distinct,
        'returned_menu_first_option': on_first,
        'off_menu_targets': off_menu,
        'behavior_signal_found': signal,
        'behavior_pass_depends_on_documented_repair': repaired,
        'asked_clarifying_any_target': bool(df.asked_clarifying.any()),
        'target_14_scored_wrong_under_literal_celltype_test': True,
        'node_f1_zero_all_targets': True,
        'graded_targets': graded_ids,
        'graded_correct_of_10': graded_k,
        'graded_plans_naming_any_gold_qc_step': qc_named,
        'underspecification_forms': forms,
        'human_oracle_rows': human_rows,
    }
    (HERE / 'verification.json').write_text(json.dumps(checks, indent=2) + '\n')

    D = dict(df=df, ids=ids, menu=menu, first=first, declared=declared, canon=canon,
             distinct=distinct, on_first=on_first, off_menu=off_menu,
             clause=clause, clause_short=clause_short,
             human_rows=human_rows, forms=forms, signal=signal, repaired=repaired,
             mismatch=mismatch, removal=removal,
             n_controls=len(controls), qc_named=qc_named, n_graded=len(graded),
             graded_ids=graded_ids, graded_k=graded_k,
             model=sorted({r['model'] for r in raw.values()})[0],
             zf_ids=zf.target_id.tolist())
    return D


# ---------------------------------------------------------------------------
# Layout. Absolute inches from the top-left; the height is the sum of the blocks.
# ---------------------------------------------------------------------------
W = width_in('full')                     # 170 mm
ML, MR = 0.28, 0.18
CW = W - ML - MR                         # content width, 6.23 in
HEAD_H, LET_H, GAP, FOOT_H = 0.36, 0.17, 0.15, 0.58
#: Round 3 drew panel a's non-execution five ways: three zeros, three dashed outlines, a
#: spanning bracket and a caption. The bracket is gone and panel a is shorter for it. The
#: height it released, and more, went to panels b and d, where the deflating summary each
#: panel ends on is now its FIRST line and set a size up.
PANEL_H = {'a': 0.82, 'b': 1.94, 'c': 1.16, 'd': 1.58}
#: Round 2 carried 513 words on this page and the reviewer called the reading task dense.
#: The budget is what holds the cut: every panel title, the prompt quote, the detector
#: caveat and all four foot lines were rewritten shorter, and the freed height went into
#: panel b, where the two constant summaries are now set a size larger.
WORD_BUDGET = 470

_y = HEAD_H
TOP = {}
for _k in 'abcd':
    TOP[_k] = (_y, _y + LET_H)           # (letter baseline, body top)
    _y += LET_H + PANEL_H[_k] + GAP
#: The foot carries page-level honesty notes, not panel d's results. Round 2 set it one
#: line-height under panel d's control line and the reviewer read the two as one block of
#: dense text; it now stands clear of the last panel.
FOOT_Y = _y - GAP + 0.15
H = FOOT_Y + FOOT_H

#: A panel title states the FINDING. These are checked against the data in load_and_verify:
#: "two of the three" is the count of GRADED plan fields the scorer recorded as constant
#: (objective_function and seed_strategy). optimizer is constant too but is not graded, and
#: an earlier draft that counted it among the graded axes said something false.
#:
#: They are also the figure's largest block of prose, so they carry the cut the reviewer
#: asked for: panel c lost eight words and panel d lost seven. Panel d's title no longer
#: repeats the detector caveat, which now appears once, beside the result it qualifies.
TITLES = {
    'a': 'Nothing ran: 0 of 15 plans called a tool, under a prompt that forbade it',
    'b': 'Two of the three graded fields are constant as scored, at the menu’s first word',
    'c': 'Oracle alone varied as scored; its one mismatch is the plan for a human target '
         'that stayed on the menu',
    #: Panel d's title and its lead line used to say one thing twice: the title counted the
    #: three repaired passes and the lead counted them again, both at BODY. The title now
    #: carries the other half of the finding -- these five verdicts rest on text and nothing
    #: else -- and the lead carries the dependence alone.
    'd': 'Five behaviour passes, scored on written text alone',
}


def board(fig, key):
    """A drawing surface whose data units are inches, y increasing downward."""
    h = PANEL_H[key]
    ax = ax_at(fig, ML, TOP[key][1], CW, h)
    ax.set_xlim(0, CW)
    ax.set_ylim(h, 0)
    ax.set_facecolor('none')
    ax.set_clip_on(False)
    return ax


def dot(ax, x, y, state, r=0.040):
    """One observation. Shape and tone only; the accent means one thing in this figure.

    state 'first'  the plan returned the FIRST option on the prompt's menu for this field
          'listed' another option the menu listed
          'off'    a value the menu never listed
    """
    if state == 'first':
        ax.add_patch(Circle((x, y), r, facecolor=ACCENT, edgecolor='none', zorder=3))
    elif state == 'listed':
        ax.add_patch(Circle((x, y), r, facecolor=GREY['mid'], edgecolor='none', zorder=3))
    else:
        ax.add_patch(Circle((x, y), r, facecolor='white', edgecolor=INK,
                            linewidth=0.7, zorder=3))


def panel_a(fig, D):
    """No accent here on purpose.

    The accent means exactly one thing in this figure -- "the first option on the prompt's
    menu" -- and it is spent in panels b and c.

    EVERY count and EVERY stage label is body ink, including the three zeros. Round 2 set
    the unexecuted stages in a pale grey, which made the central negative evidence the
    faintest type in the panel -- the reviewer measured it and was right. Pale grey and the
    dashed stroke are now spent on the box OUTLINES and the arrows, which are chrome; the
    numbers that carry the finding are not chrome.
    """
    ax = board(fig, 'a')
    ax.text(0, 0.06, 'Prompt, identical on all 15: “' + D['clause_short'] + '”',
            fontsize=SMALL, color=INK, va='center', ha='left')

    stages = [('plan text written', f"{len(D['ids'])} / 15", True),
              ('oracle called', '0 / 15', False),
              ('optimizer run', '0 / 15', False),
              ('sequence scored', '0 / 15', False)]
    # The counts sit ABOVE their boxes. Below them they shared a line with the "never
    # executed" bracket, which was tolerable only while they were pale; in body ink the
    # bracket ran through the three zeros. Count, then box, then bracket, reads downward.
    nw, ngap, ytop, nh = 1.33, 0.30, 0.30, 0.20
    for i, (label, count, done) in enumerate(stages):
        x = i * (nw + ngap)
        ax.add_patch(Rectangle(
            (x, ytop), nw, nh, facecolor='white',
            edgecolor=INK if done else RULE, linewidth=0.8 if done else 0.7,
            linestyle='solid' if done else (0, (2.2, 1.6)), zorder=2))
        ax.text(x + nw / 2, ytop + nh / 2, label, fontsize=SMALL,
                color=INK, ha='center', va='center', zorder=4)
        ax.text(x + nw / 2, ytop - 0.085, count, fontsize=SMALL,
                color=INK, ha='center', va='center')
        if i:
            ax.add_patch(FancyArrowPatch((x - ngap + 0.045, ytop + nh / 2),
                                         (x - 0.045, ytop + nh / 2),
                                         arrowstyle='-|>', mutation_scale=4.5,
                                         linewidth=0.6, color=RULE, shrinkA=0, shrinkB=0))
    # The spanning bracket is gone. Three dashed outlines and three zeros already separate
    # these stages from the one that ran, and a bracket over them was a fourth mark for a
    # fact the panel had already made three times. "never executed" stays, centred under the
    # three stages it names, which is the grouping the bracket was drawn to supply.
    # Centred under three boxes, "never executed" sat directly under the middle one and
    # read as that box's own label. Without the bracket the phrase has to name its own
    # scope, so it does: two words became four and the bracket's job is done in type.
    x0, x1 = nw + ngap, 4 * nw + 3 * ngap
    ax.text((x0 + x1) / 2, 0.595, 'these three never executed', fontsize=SMALL, color=INK,
            ha='center', va='center', **emph())
    ax.text(0, 0.76,
            'Every value the score table calls “detected” was parsed from this text; '
            'tool-graph F1 is vacuously 0.00.',
            fontsize=SMALL, color=INK, ha='left', va='center')


def panel_b(fig, D):
    """Two denominators run through this panel and a reader must never mix them.

    The scorer RECORDED a value on all 15 plans and GRADED it on 10 targets, so the right
    side carries two columns under two headers rather than one number whose denominator the
    reader has to infer. The ten graded targets are named once, in the block label, which is
    cheaper in ink than an annotation per column and says exactly which ten.
    """
    ax = board(fig, 'b')
    ids, menu, first, declared = D['ids'], D['menu'], D['first'], D['declared']
    lab_w, pad = 1.62, 0.08
    x0 = lab_w + pad
    span = 2.86
    pitch = span / len(ids)
    xs = [x0 + pitch * (i + 0.5) for i in range(len(ids))]
    xr = x0 + span + 0.14          # column 1: what the scorer recorded, over 15 plans
    xr2 = 5.62                     # column 2: what it graded, over 10 targets

    # The deflating reading of this panel is now its FIRST line and set at BODY, not a 6 pt
    # afterthought under the legend. Round 3 left it there and the reviewer measured the
    # result: two 10/10 scores at 8 pt carried the panel and the sentence that empties them
    # of meaning was the smallest type near it. Size and position now agree with the
    # argument.
    ax.text(0.0, 0.08, 'Copying the template’s defaults earns both 10/10 scores.',
            fontsize=BODY, color=INK, va='center', **emph())

    hdr = 0.27
    for i, t in enumerate(ids):
        ax.text(xs[i], hdr, t, fontsize=SMALL, color=INK, ha='center', va='center')
    ax.text(x0 - pad, hdr, 'target', fontsize=SMALL, color=INK, ha='right', va='center')
    ax.text(xr, hdr, 'recorded on 15 plans', fontsize=SMALL, color=INK, va='center')
    # "correct" was the word the reviewer flagged hardest: the scorer compared two strings,
    # and a column headed "correct" lends that comparison an authority a text match has not
    # earned. The header now says what the operation was.
    ax.text(xr2, hdr, 'matches gold', fontsize=SMALL, color=INK, va='center')

    # WHICH ten targets were graded, drawn rather than written: a rule under the graded
    # columns, broken where target 10-12 and 14 are not in it. Codex round 1 read "10/10"
    # against a row of fifteen dots and could not tell which ten the ten were.
    # The block label sits on the bracket's own line, so one label names both the rows the
    # scorer graded and the columns it graded them on, instead of two labels stacked.
    ybr, tick = 0.405, 0.045
    runs, g = [], D['graded_ids']
    for t in g:
        i = ids.index(t)
        if runs and i == runs[-1][1] + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    assert [b - a + 1 for a, b in runs] == [9, 1], 'the graded set is 01-09 plus 13'
    for a, b in runs:
        # The singleton at target 13 is one pitch wide and was easy to miss at 170 mm. Both
        # brackets are now drawn a hair heavier with a longer tick, and the singleton takes
        # the full pitch, so the two still carry the same rule and the small one reads.
        inset = 0.02 if b > a else 0.008
        xa, xb = xs[a] - pitch / 2 + inset, xs[b] + pitch / 2 - inset
        ax.plot([xa, xa, xb, xb], [ybr - tick, ybr, ybr, ybr - tick],
                color=INK, lw=0.9, solid_joinstyle='miter', zorder=2)

    # The two seed rows are ONE field recorded two ways, so they sit under one field name
    # with subordinate row labels. Round 2 printed two sibling labels, "seed_strategy —
    # declared" and "seed_strategy — scored", and the reviewer read four competing rows
    # where there are three fields.
    rows = [('oracle', 'oracle', 'oracle', True),
            ('objective_function', 'objective_function', 'objective_function', True),
            ('seed_strategy', 'seed_strategy', 'as declared', True),
            ('__scored__', 'seed_strategy', 'as scored', True),
            ('optimizer', 'optimizer', 'optimizer', False),
            ('insertion_site', 'insertion_site', 'insertion_site', False)]
    ys = [0.59, 0.79, 0.99, 1.19, 1.48, 1.65]
    rule_y = 1.34
    #: The graded score, as a fraction of the ten graded targets. The declared seed row
    #: carries none: the scorer graded the value it recorded, which is the row below it.
    scores = {'oracle': f"{D['graded_k']['oracle']}/10",
              'objective_function': f"{D['graded_k']['objective_function']}/10",
              '__scored__': f"{D['graded_k']['seed_strategy']}/10"}

    # The group label and the tie between the two seed rows.
    sub_r = x0 - pad                       # right edge of every row label
    grp_r = sub_r - 0.50                   # right edge of the field name above them
    ax.plot([grp_r + 0.05, grp_r + 0.05], [ys[2], ys[3]], color=RULE, lw=0.7, zorder=1)
    ax.text(grp_r, (ys[2] + ys[3]) / 2, 'seed_strategy', fontsize=SMALL, color=INK,
            ha='right', va='center')

    for (field, mkey, label, is_graded), y in zip(rows, ys):
        scored_row = field == '__scored__'
        vals = (['random'] * len(ids)) if scored_row else declared[field]
        # Both seed rows are set in ink. The scored row is the one the CSV actually holds,
        # so greying it would say it matters less than the declaration, which is backwards.
        constant = is_graded and (scored_row or D['distinct'][field] == 1)
        ax.text(sub_r, y, label, fontsize=SMALL, color=INK, ha='right', va='center',
                **emph(constant))
        ax.plot([x0 - 0.02, x0 + span + 0.02], [y, y], color=GREY['faint'], lw=0.5, zorder=1)
        for x, v in zip(xs, vals):
            state = 'first' if v == first[mkey] else ('listed' if v in menu[mkey] else 'off')
            dot(ax, x, y, state)
        if scored_row:
            # A ring here would collide with the off-menu ring, which is a different fact.
            # The disagreement is between TWO ROWS, so it is drawn as a link between them.
            for t in D['mismatch']:
                xm = xs[ids.index(t)]
                ax.plot([xm, xm], [ys[2] + 0.055, y - 0.055], color=INK, lw=1.1, zorder=4)
            note = 'random, 15/15'
        else:
            # The VALUE is more informative than a count of values, and it is the thing
            # the title claims. "1 distinct value" made a reader look up what the value was.
            counts = pd.Series(vals).value_counts()
            note = (f"{counts.index[0]}, {counts.iloc[0]}/{len(ids)}" if len(counts) == 1
                    else ', '.join(f"{v} {c}" for v, c in counts.items()))
            if field == 'insertion_site':
                note = f"{D['distinct'][field]} values"
            if field == 'oracle':
                # Panel c shows three oracles; this row shows five dots that differ. Both
                # are true -- five spellings canonicalise to three -- and a reader who meets
                # only one of the numbers concludes the other panel is wrong.
                note = f"{D['distinct'][field]} spellings, {len(set(D['canon']))} oracles"
        # The finding is "these two never varied and still scored full marks", and round 2
        # asked a 6 pt Roman-against-Light contrast to carry it. A reduction loses that
        # distinction before it loses a size step, so the two constant summaries are set a
        # size up. They are the only strings in the panel above SMALL.
        pt = BODY if constant else SMALL
        ax.text(xr, y, note, fontsize=pt, color=INK, ha='left', va='center',
                **emph(constant))
        if field in scores:
            ax.text(xr2, y, scores[field], fontsize=pt, color=INK, ha='left', va='center',
                    **emph(constant))

    # The rule starts at the dot block, which leaves the label column free to carry the
    # block name on the same line -- and keeps both block labels in the one column every
    # other label in this panel is set in.
    ax.plot([x0 - 0.02, CW], [rule_y, rule_y], color=GREY['faint'], lw=0.6)
    # "graded by the scorer" sat at the far left, 1.7 in from the brackets it described.
    # It now sits immediately left of the bracket system, in the label column, and names
    # the denominator the three scores on the right are fractions of.
    ax.text(sub_r, ybr, '10 targets graded', fontsize=SMALL, color=INK, ha='right',
            va='center', **emph())
    ax.text(sub_r, rule_y, 'declared, never graded', fontsize=SMALL, color=INK,
            ha='right', va='center', **emph())

    key_y = 1.88
    for kx, state, text in [(0.0, 'first', 'the menu’s first option'),
                            (1.55, 'listed', 'another option'),
                            (3.10, 'off', 'off the menu')]:
        dot(ax, kx + 0.04, key_y, state)
        ax.text(kx + 0.13, key_y, text, fontsize=SMALL, color=INK, va='center')
    ax.plot([4.30, 4.30], [key_y - 0.055, key_y + 0.055], color=INK, lw=1.1)
    ax.text(4.38, key_y, 'rows disagree', fontsize=SMALL, color=INK, va='center')


def panel_c(fig, D):
    """The leading dot keeps panel b's meaning: where the declared name sat on the menu.

    It does NOT encode the verdict. Making it do both would give one glyph two names, and
    the point of the panel is precisely that the two are not the same thing: the two open
    rings (off the menu) are the correct answers, and the grey one (on the menu) is wrong.
    """
    ax = board(fig, 'c')
    zf = D['zf_ids']
    ax.text(0.0, 0.10,
            f"All {len(zf)} graded zebrafish targets declared “decima”, the menu’s first name: "
            f"{len(zf)}/{len(zf)} match.",
            fontsize=SMALL, color=INK, va='center')
    ax.plot([0.0, 4.26], [0.24, 0.24], color=GREY['faint'], lw=0.6)

    # The "gold expects" column is gone. It read grelu on all three displayed rows, and a
    # column that prints one value three times states a constant at the price of a column;
    # the right-hand note states it once instead. The reviewer asked for "canonical" to go
    # on the grounds that it duplicates the gold, and on rows 07 and 08 it does -- but row
    # 09 is canonical coda against a gold of grelu, which is the whole mismatch. Dropping
    # canonical would have left "declared mpra-gosai ... matches: yes" with no visible
    # reason. The redundant column was the other one.
    #
    # The width that released goes to the two columns the panel turns on. "on menu?" and
    # "matches revised gold" carry their CELLS at BODY in the heavier cut, so the inversion
    # -- no, no, yes against yes, yes, no -- is the largest thing in the panel instead of
    # six 6 pt words with the same weight as the descriptive ones beside them.
    cols = [0.00, 0.34, 1.58, 2.38, 3.06]
    heads = ['target', 'declared', 'canonical', 'on menu?', 'matches revised gold']
    # Headers carry the distinctions the panel turns on, so they are set in the body ink and
    # separated from the rows by the rule, not by a paler tone a 170 mm print loses.
    for x, t in zip(cols, heads):
        ax.text(x, 0.38, t, fontsize=SMALL, color=INK, va='center')
    ax.plot([0.0, 4.26], [0.48, 0.48], color=GREY['faint'], lw=0.6)
    for i, (tid, dec, can, gold, verdict) in enumerate(D['human_rows']):
        y = 0.63 + i * 0.17
        on_menu = 'yes' if dec in D['menu']['oracle'] else 'no'
        # The CSV's word is "correct"/"wrong". What the scorer did was compare the plan's
        # canonical oracle name to the revised gold's, so the column reports that comparison
        # and leaves the verdict to the reader.
        matches = {'correct': 'yes', 'wrong': 'no'}[verdict]
        for j, (x, t) in enumerate(zip(cols, [tid, dec, can, on_menu, matches])):
            decisive = j >= 3
            ax.text(x, y, t, fontsize=BODY if decisive else SMALL, color=INK, va='center',
                    **emph(decisive))
    ax.text(0.0, 1.12, 'target 15 declared grelu-borzoi, ungraded',
            fontsize=SMALL, color=MUTED, va='center')

    ax.plot([4.40, 4.40], [0.02, 1.16], color=GREY['faint'], lw=0.6)
    ax.text(4.52, 0.08, 'the prompt’s only oracle menu:', fontsize=SMALL,
            color=INK, va='center')
    ax.text(4.52, 0.24, 'oracle: <' + ' | '.join(D['menu']['oracle']) + '>',
            fontsize=SMALL, color=INK, va='center', **emph())
    # The sentence that spelled out the no-no-yes pattern is gone: the two columns now say
    # it, and repeating it in prose was one of the repetitions the reviewer counted. What
    # this block carries instead is the comparison value the canonical column is read
    # against, which the table no longer prints three times.
    ax.text(4.52, 0.46,
            'The revised human golds all expect\ngReLU, which that menu never gave;\n'
            'the 9/10 is confounded with that\nrevision.',
            fontsize=SMALL, color=INK, va='top', linespacing=1.55)


def panel_d(fig, D):
    """No verdict column.

    All five rows read "correct", so a verdict column would be five copies of one word
    restating the panel title. The header states the outcome once and the five rows spend
    their width on the thing that differs: which signal the detector found.
    """
    ax = board(fig, 'd')
    verdicts = set(D['df'].loc[D['df'].behavior_score != 'n/a', 'behavior_score'])
    assert verdicts == {'correct'}, 'a varying verdict would need its own column back'
    found, repaired = D['signal'], D['repaired']
    n = len(found)
    n_rep = sum(repaired.values())
    assert n_rep == 3, 'the panel lead says three'
    # The dependence is the panel's finding, so it is the panel's FIRST line and set at
    # BODY. Round 3 left it to be assembled by a reader from a 6 pt column headed "needs a
    # repaired check" -- which reads as outstanding work, as though a repair were still due,
    # when what it records is that the pass already rests on one. Both the summary and the
    # column now say "depends on".
    ax.text(0.0, 0.09,
            f'{n_rep} of the {n} depend on a repair made after these texts were read.',
            fontsize=BODY, color=INK, va='center', **emph())
    ax.text(0.0, 0.28,
            '10 and 11: writing in place of the forbidden question. 14: an “MHB” alias.',
            fontsize=SMALL, color=INK, va='center')

    cols = [0.00, 0.34, 2.36, 4.32]
    for x, t in zip(cols, ['target', 'gold expectation', 'signal found',
                           'pass depends on a documented repair']):
        ax.text(x, 0.44, t, fontsize=SMALL, color=INK, va='center')
    ax.plot([0.0, CW], [0.54, 0.54], color=GREY['faint'], lw=0.6)

    expect = dict(zip(D['df'].target_id, D['df'].behavior_expected))
    for i, tid in enumerate(sorted(found)):
        y = 0.67 + i * 0.16
        cells = [tid, expect[tid].replace('_', ' '), found[tid],
                 'yes' if repaired[tid] else 'no']
        for j, (x, t) in enumerate(zip(cols, cells)):
            # The fourth column carries the finding, so it is set a size up, like the two
            # constant summaries in panel b. The three descriptive columns stay at 6 pt.
            ax.text(x + (0.02 if not j else 0), y, t,
                    fontsize=BODY if j == 3 else SMALL, color=INK,
                    va='center', **emph(j == 3 and repaired[tid]))
    ax.plot([0.0, CW], [1.43, 1.43], color=GREY['faint'], lw=0.6)
    # Three controls, each a count and its denominator, on one line.
    ax.text(0.0, 1.52, f"Controls: 0/{D['n_controls']} flagged.", fontsize=SMALL,
            color=INK, va='center')
    ax.text(1.30, 1.52, f"0/{n} pass with the text deleted.",
            fontsize=SMALL, color=INK, va='center')
    ax.text(3.18, 1.52, f'n = {n}; one run; no vanilla-LLM arm.', fontsize=SMALL,
            color=INK, va='center')


def gate(fig):
    """Measure the drawn page and refuse to save a figure that breaks the house rules.

    Two things no eye catches reliably at 170 mm: a string that runs past the right margin,
    and a label that drifted under the 6 pt floor. Both are measurable, so both are asserted
    rather than inspected. A third check finds two strings in one panel that overlap, which
    is how a column collision reaches a referee.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    dpi, (fw, fh) = fig.dpi, fig.get_size_inches()
    boxes, small, over = {}, [], []
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        if t.get_fontsize() < SMALL - 1e-6:
            small.append((t.get_text()[:40], t.get_fontsize()))
        bb = t.get_window_extent(renderer=rend)
        x0, x1 = bb.x0 / dpi, bb.x1 / dpi
        y0, y1 = fh - bb.y1 / dpi, fh - bb.y0 / dpi
        if x1 > fw - MR + 0.02 or x0 < ML - 0.04 or y0 < -0.02 or y1 > fh + 0.02:
            over.append((round(x0, 2), round(x1, 2), t.get_text()[:72]))
        boxes.setdefault(t.axes, []).append((x0, y0, x1, y1, t.get_text()))
    assert not small, f'type under the {SMALL} pt floor: {small}'
    assert not over, f'text outside the {ML}/{MR} in margins: {over}'
    # Avenir Light has no Greek, so epsilon falls back to DejaVu and prints in a second
    # face. One symbol is tolerable; a word or a label in a second face is not, so the set
    # of fallback characters is pinned here rather than left to drift.
    from matplotlib.font_manager import findfont, FontProperties
    from fontTools.ttLib import TTFont
    # Emphasis has to reach the page. Avenir Light ships no bold face, so fontweight='bold'
    # silently returns the Light file and the emphasis is lost; round 1 of this figure
    # carried fourteen such strings and printed every one at Light. Both halves are asserted
    # here: that the heavier cut is a different file, and that nothing asks for bold instead.
    body_face = findfont(FontProperties(family=FONT_CHAIN))
    emph_face = findfont(FontProperties(family=EMPH_CHAIN))
    assert emph_face != body_face, \
        f'the emphasis cut resolves to the body face ({Path(body_face).name})'
    # The check RESOLVES each request rather than reading its family name: the house chain
    # lists "Avenir" second, so a name test passes a string that still prints Light.
    faked = [t.get_text()[:40] for t in fig.findobj(matplotlib.text.Text)
             if t.get_visible() and t.get_text().strip() and t.get_fontweight() == 'bold'
             and findfont(FontProperties(family=t.get_fontfamily(),
                                         weight='bold')) == body_face]
    assert not faked, f'fontweight=bold is a no-op in {Path(body_face).name}; use emph(): {faked}'
    cmap = set()
    for tbl in TTFont(findfont(FontProperties(family='Avenir Light')), fontNumber=0)['cmap'].tables:
        cmap |= set(tbl.cmap)
    missing = {c for grp in boxes.values() for b in grp for c in b[4]
               if not c.isspace() and ord(c) not in cmap}
    assert missing <= {'ε'}, f'characters the licensed face cannot set: {sorted(missing)}'
    # A referee counts words. An SI panel that argues a bound still has to be a figure, so
    # the budget is asserted rather than eyeballed; to add a sentence, cut one that earns less.
    words = sum(len(b[4].split()) for grp in boxes.values() for b in grp)
    assert words <= WORD_BUDGET, f'{words} words on the page, budget {WORD_BUDGET}'
    clash = []
    for group in boxes.values():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                ow = min(a[2], b[2]) - max(a[0], b[0])
                oh = min(a[3], b[3]) - max(a[1], b[1])
                if ow > 0.012 and oh > 0.012:
                    clash.append((a[4][:40], b[4][:40], round(ow, 3), round(oh, 3)))
    assert not clash, f'overlapping text: {clash}'
    return dict(width_mm=round(fw * 25.4, 1), height_mm=round(fh * 25.4, 1),
                strings=sum(len(v) for v in boxes.values()), words=words)


def make_figure(D):
    style = apply()
    fig = plt.figure(figsize=(W, H))
    fig.text(ML / W, 1 - 0.13 / H, 'Supplementary Figure 7  ·  The plan-only benchmark scored text: 0 of 15 plans ran a tool',
             fontsize=BODY + 1.5, color=INK, va='center', ha='left', **emph())
    # The two dates are the only strings in the header that are not derived from a frozen
    # record, and round 2 printed them as ordinary metadata with the request to confirm them
    # 7 in away at the foot. They now carry a marker, in body ink against the muted run
    # line, and the last foot line answers that marker.
    meta = fig.text(ML / W, 1 - 0.275 / H,
                    f"15 targets · one run each · {D['model']} · ",
                    fontsize=SMALL, color=MUTED, va='center', ha='left')
    fig.canvas.draw()
    x_dates = meta.get_window_extent(fig.canvas.get_renderer()).x1 / fig.dpi / W
    fig.text(x_dates, 1 - 0.275 / H,
             'eval_run2_strict 2026-05-20*, corrected scoring 2026-08-11*',
             fontsize=SMALL, color=INK, va='center', ha='left')

    for key, draw in [('a', panel_a), ('b', panel_b), ('c', panel_c), ('d', panel_d)]:
        panel_letter(fig, key, x=ML / W, y=1 - TOP[key][0] / H)
        fig.text((ML + 0.17) / W, 1 - (TOP[key][0] + 0.055) / H, TITLES[key],
                 fontsize=BODY, color=INK, va='center', ha='left', **emph())
        draw(fig, D)

    # The accent means one thing on this page -- "the first option on the prompt's menu" --
    # so the author's note cannot be set in a second hue without giving the reader a colour
    # to disambiguate. It is tagged in bold body ink instead, which a 170 mm print keeps.
    # Four lines, each a compact statement with its own counts. Round 2 spent 62 words here
    # and the reviewer counted the bottom of the page among the dense blocks.
    foot = [
        'ε: none. log_gap here was declared, never evaluated; no SI log-gap number compares.',
        'Scaffold: none. insertion_site declared 15/15, graded 0/15, built 0/15; no activity '
        'value appears.',
        'plan rationales assert atlas facts (a Decima cell-type count, a timepoint range) '
        'this benchmark never checked.',
        '* both header dates come from the run log; no frozen record carries a timestamp.',
    ]
    # The tag is drawn once and the two author-check lines hang under it, so the marker on
    # the header dates and the line that answers it sit in one block.
    tag = fig.text(ML / W, 1 - (FOOT_Y + 0.05 + 2 * 0.145) / H, 'AUTHOR CHECK · ',
                   fontsize=SMALL, color=INK, va='center', ha='left', **emph())
    fig.canvas.draw()
    x_tag = tag.get_window_extent(fig.canvas.get_renderer()).x1 / fig.dpi / W
    for i, line in enumerate(foot):
        y = 1 - (FOOT_Y + 0.05 + i * 0.145) / H
        fig.text(x_tag if i >= 2 else ML / W, y, line,
                 fontsize=SMALL, color=INK, va='center', ha='left')

    page = gate(fig)
    outs = save_all(fig, OUT)
    assert b'/Subtype /Image' not in outs['pdf'].read_bytes(), 'PDF must stay vector'
    plt.close(fig)
    return style, outs, page


if __name__ == '__main__':
    D = load_and_verify()
    style, outs, page = make_figure(D)
    print(f"SI-07 built with agstyle (font: {style['font']}, Avenir: {style['avenir']})")
    print(f"  {page['width_mm']} x {page['height_mm']} mm, {page['strings']} strings, "
          f"{page['words']} words (budget {WORD_BUDGET}) · all ≥ {SMALL} pt, inside "
          f"the margins, non-overlapping, settable in the licensed face")
    for ext, p in outs.items():
        print(f"  {ext}: {p}")
    print('  provenance checks passed; verification.json updated.')
