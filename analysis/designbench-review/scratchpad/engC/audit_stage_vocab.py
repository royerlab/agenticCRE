"""Verify the stage vocabulary against the Zebrahub Decima checkpoint itself.

This is the source of the constants pinned in check_reviewer_claims.py. It is
NOT part of run_all.sh: the h5ad is 20 GB, sits on scratch, and needs the gReLu
env. Run it by hand to re-verify, or when the checkpoint changes.

    source /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/scripts/activate_grelu.sh
    python3 audit_stage_vocab.py

Three wrong zebrafish stage vocabularies have shipped in this project, so this
checks against the artifact rather than against CLAUDE.md or any doc.

Reads the task axis and confirms WHICH checkpoint it is before trusting anything:
  zebrafish_anatomy_ontology_class_fine + timepoint  -> Zebrahub  (V2)
  identity.super + stage.group                       -> DanioCell (V3)
Quoting a number from one as if it applied to the other has caused wrong figures
in a public-bound README before.
"""
from __future__ import print_function

import sys
from collections import Counter

H5AD = ("/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/"
        "decima_experiments_20250618_111138/"
        "pretrained_decima-human_rep0_lr3e-05_seed42/version_0/"
        "data_out_decima_pretrained_decima-human_rep0_lr3e-05_seed42_"
        "20250619_Human_Decima_0.h5ad")

EXPECTED_STAGES = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf',
                   '2dpf', '3dpf', '5dpf', '10dpf']
EXPECTED_HEADS = [12, 23, 25, 25, 27, 32, 41, 36, 38, 45]
EXPECTED_TOTAL = 304
EXPECTED_LABELS = 154

try:
    import anndata as ad
except ImportError:
    print('anndata not importable. Activate the gReLu env first:')
    print('  source .../agenticCRE/scripts/activate_grelu.sh')
    sys.exit(2)

a = ad.read_h5ad(H5AD, backed='r')
cols = list(a.obs.columns)

# Identify the checkpoint from its task axis before reading any number off it.
is_zebrahub = ('zebrafish_anatomy_ontology_class_fine' in cols
               and 'timepoint' in cols)
is_daniocell = 'identity.super' in cols and 'stage.group' in cols
print('checkpoint schema : %s' % ('Zebrahub (V2)' if is_zebrahub else
                                  'DanioCell (V3)' if is_daniocell else
                                  'UNRECOGNISED'))
if not is_zebrahub:
    print('FAIL  this is not the Zebrahub checkpoint; the page claims Zebrahub.')
    sys.exit(1)

LAB, TP = 'zebrafish_anatomy_ontology_class_fine', 'timepoint'
n_obs = a.n_obs
n_lab = a.obs[LAB].nunique()
counts = Counter(a.obs[TP].astype(str))
stages = list(counts)

fails = 0


def ok(cond, label, detail=''):
    global fails
    if cond:
        print('  PASS  ' + label)
    else:
        fails += 1
        print('  FAIL  ' + label + (' -- ' + str(detail) if detail else ''))


print('')
print('measured: n_obs=%d  labels=%d  stages=%d' % (n_obs, n_lab, len(stages)))
print('')
ok(n_obs == EXPECTED_TOTAL, 'total task heads is %d' % EXPECTED_TOTAL, n_obs)
ok(n_lab == EXPECTED_LABELS, 'unique anatomy labels is %d' % EXPECTED_LABELS, n_lab)
ok(len(stages) == 10, 'exactly 10 stages', len(stages))
ok(sorted(stages) == sorted(EXPECTED_STAGES),
   'the stage set matches the documented ten', sorted(stages))
ok('18hpf' not in counts, 'no 18hpf head exists')
got = [counts.get(s, 0) for s in EXPECTED_STAGES]
ok(got == EXPECTED_HEADS, 'heads per stage match', got)
ok(sum(got) == EXPECTED_TOTAL, 'heads per stage sum to the total', sum(got))
occ = 100.0 * n_obs / (n_lab * len(stages))
ok(abs(occ - 19.7) < 0.05, 'occupancy is 19.7%%', '%.2f%%' % occ)

print('')
print('heads per stage:')
for s, c in zip(EXPECTED_STAGES, got):
    print('  %-6s %d' % (s, c))

print('')
if fails:
    print('FAIL  %d check(s) failed -- the pinned constants in '
          'check_reviewer_claims.py are stale' % fails)
    sys.exit(1)
print('PASS  the pinned constants match the checkpoint')
sys.exit(0)
