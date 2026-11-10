"""The notochord panel holds six rows and five molecules, and the data says so.

``ISM_random_seed_42`` and ``ISM_random_seed_777`` are one sequence. The greedy
ISM path behind that campaign (``decima_optimize``) took no seed argument, so the
two names describe one deterministic search that ran twice. The stored scores
differ in the fourth decimal (T = 1.1187 against 1.1182) because each run scored
its own forward pass, not because the molecules differ.

``analysis/scaffold-campaigns/notochord_report.md`` has recorded this since the
campaign, and the Fig 1c and SI harnesses both assert it on every build. The two
data files did not carry it: a reader of
``sequences/notochord_final_sequences.fasta`` met six records with six score
headers and nothing to say that two of them are one plasmid. That is the shape
of the error this module exists to stop, and it reached a collaborator once.

Both files now carry a ``duplicate_of`` field. The tests below check the
annotation against the sequences rather than trusting it, so an annotation that
stops being true fails here.

THE CONTROL MATTERS AS MUCH AS THE CHECK. A uniqueness test that cannot fire is
indistinguishable from a panel with no duplicates, so
``test_the_mhb_panel_has_no_duplicate_pair`` runs the same function over the
146-sequence MHB panel, where the seeds do reach the optimiser and every
sequence is distinct. One panel returns a pair and the other returns none, which
is what makes either answer evidence.
"""

import collections
import csv
import hashlib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

NOTO_FASTA = REPO_ROOT / "analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta"
NOTO_RANKED = REPO_ROOT / "analysis/scaffold-campaigns/sequences/notochord_ranked.csv"
MHB_FASTA = REPO_ROOT / "analysis/pareto_master_mhb/all_seqs.fasta"

#: The one pair the notochord panel is known to hold, as {duplicate: original}.
#: A second pair, or this pair ceasing to be one, is a finding and fails a test.
KNOWN_DUPLICATES = {"ISM_random_seed_777": "ISM_random_seed_42"}


def read_fasta(path):
    """Sequences by id, where the id is the first token of the ``>`` line.

    The same rule as the Fig 1c and SI harnesses, so a header annotation cannot
    change an id here while leaving it alone there.
    """
    seqs, name = {}, None
    for line in path.open():
        line = line.strip()
        if line.startswith(">"):
            name = line[1:].split()[0]
            assert name not in seqs, f"{path.name} repeats the id {name}"
            seqs[name] = []
        elif name and line:
            seqs[name].append(line)
    return {k: "".join(v) for k, v in seqs.items()}


def header_fields(path):
    """The ``key=value`` tokens of each ``>`` line, by id."""
    out = {}
    for line in path.open():
        line = line.strip()
        if not line.startswith(">"):
            continue
        toks = line[1:].split()
        out[toks[0]] = dict(t.split("=", 1) for t in toks[1:] if "=" in t)
    return out


def duplicate_groups(seqs):
    """Ids sharing one sequence, as a sorted list of sorted id lists."""
    by_seq = collections.defaultdict(list)
    for name, seq in seqs.items():
        by_seq[hashlib.md5(seq.encode()).hexdigest()].append(name)
    return sorted(sorted(v) for v in by_seq.values() if len(v) > 1)


def test_the_notochord_panel_holds_exactly_the_known_duplicate_pair():
    groups = duplicate_groups(read_fasta(NOTO_FASTA))
    expected = sorted(sorted([dup, orig]) for dup, orig in KNOWN_DUPLICATES.items())
    assert groups == expected, (
        f"the notochord panel's duplicate groups changed: {groups}. A new pair is a "
        "design-run defect; a vanished pair means the files were edited and the "
        "manuscript harnesses, which assert six rows and five molecules, will fail."
    )


def test_the_panel_holds_six_rows_and_five_molecules():
    seqs = read_fasta(NOTO_FASTA)
    assert len(seqs) == 6, sorted(seqs)
    assert len({hashlib.md5(s.encode()).hexdigest() for s in seqs.values()}) == 5


@pytest.mark.parametrize("dup,orig", sorted(KNOWN_DUPLICATES.items()))
def test_the_duplicate_is_byte_identical_to_its_original(dup, orig):
    seqs = read_fasta(NOTO_FASTA)
    assert seqs[dup] == seqs[orig], (
        f"{dup} is annotated as a duplicate of {orig} and is no longer the same "
        "sequence. Remove the annotation or restore the sequence; do not leave both."
    )


def test_the_fasta_header_names_the_original():
    fields = header_fields(NOTO_FASTA)
    annotated = {k: v["duplicate_of"] for k, v in fields.items() if "duplicate_of" in v}
    assert annotated == KNOWN_DUPLICATES, annotated
    for dup, orig in annotated.items():
        assert orig in fields, f"{dup} points at {orig}, which is not in the file"


def test_the_ranked_csv_agrees_with_the_fasta():
    """Two files state the same fact, so disagreement between them is the test."""
    rows = list(csv.DictReader(NOTO_RANKED.open()))
    assert "duplicate_of" in rows[0], "notochord_ranked.csv has no duplicate_of column"
    from_csv = {r["id"]: r["duplicate_of"] for r in rows if r["duplicate_of"].strip()}
    assert from_csv == KNOWN_DUPLICATES, from_csv
    assert {r["id"] for r in rows} == set(read_fasta(NOTO_FASTA)), (
        "the ranked table and the FASTA no longer hold the same ids"
    )


def test_the_mhb_panel_has_no_duplicate_pair():
    """The control: the same function over a panel whose seeds did reach the optimiser.

    Without this, a zero from ``duplicate_groups`` would prove nothing, because a
    broken reader returns zero on every input.
    """
    seqs = read_fasta(MHB_FASTA)
    assert len(seqs) > 100, f"only {len(seqs)} MHB sequences; the control got weaker"
    assert duplicate_groups(seqs) == [], duplicate_groups(seqs)
