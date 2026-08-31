# Construct identity by design-element md5

Folder labels do not identify constructs. Across the committed MHB pools, nine distinct
200 bp molecules answer to "seed42", six to "seed888" and four to "her5_c1_C", and every
md5 differs. The wet-lab tracker already holds two names truncated at an open parenthesis
(`ISMps-simple-seed_888 (`, `AD-exploit-her5_c1_C (`), and for `her5_c1_C` the missing tail
is exactly what separates four molecules.

**Key the manifest on the md5, not on the label.** Convention: md5 of the sequence,
uppercased, whitespace stripped, no trailing newline. Supplied by the notochord-design
session, 2026-08-19. Implemented as `_tracker.design_md5`, with the table as
`_tracker.MHB_DESIGN_MD5`.

**These digests are of the design element, not of the plasmid insert.** An earlier version
of this page called them insert digests, which contradicted its own `bp` column. Two
plasmids carrying the same design element collide on a design digest, whatever else differs
between them, so a design digest identifies a design element and not a plasmid. The insert
digests are in the table further down; prefer them when identifying a tube.

The live collision case is one design rebuilt on a second scaffold, which this project did
in the V1-to-V2 transition. Checked 2026-08-22 across the seven committed GenBank files:
**no two resolvable design elements collide today**, so this is a hazard to design against
rather than an active mismatch.

> **Correction.** An earlier version of this section, and of the docstring it came from,
> gave the two V1 arms as the example of that collision. That was wrong: those arms differ
> in enhancer as well as promoter, so a design digest separates them. The promoter
> difference is real and is recorded in the README, but it is not an instance of this
> collision. Caught by the notochord-design session, 2026-08-22.

Case folding matters for the same reason. The 200 bp of `ISM_random_seed_42` folds to
`85c88ae60aa1ece866904eb9ba1d1e2a`, and unfolded it hashes to
`80ff3255c46e5d0e5142d90e9591f040`. Both values have been quoted in this project as though
each were the md5 of that sequence. Two digests for one molecule reads as two molecules,
which is the failure this table exists to prevent. The folded value is the convention.
`run_pipeline.py --selftest` pins it, and the pin was checked by mutation: re-keying the
table on an insert digest, removing the case fold, and stripping the diagnostic each turn
the test red.

| tracker row | name | bp | md5 |
|---|---|--:|---|
| 3 | `ISM-random_seed42` | 200 | `bf37a3530ffe1b212bd9e93ae3406cea` |
| 4 | `ISMps-simple-seed_888` | 200 | `ba892b87ef57ded9e01aedbd740b0350` |
| 5 | `AD-exploit-her5_c1_C` | 200 | `cc996309319459df250a439f47bc1257` |
| 6 | `MHB_rank1_joint_48-58` | 200 | `25cb5fbb633c222a5b9b4d2ea7114ae8` |
| 7 | `MHB_rank10_celltype_48-58` | 200 | `80a8a151c5d457b14dafeef86419fc4b` |

Rows 6 and 7: the **built** insert is that 200 bp plus 129 bp of beta-globin minimal
promoter, 329 bp total, in plasmids `U1351696G0-11` and `-13`. Hashing an insert returns a
digest in no row of the table above, by design.

## Insert digests, per built plasmid

Read from the `Insert Sequence` feature of each committed GenBank file, folded uppercase.
Computed independently by two sessions from the same files; all twelve digests agree.
**Element and insert length are not fixed** — `-3` carries a 409 bp element in a 538 bp
insert, the other five a 200 bp element in 329 bp. Read the length off the feature.

| plasmid | construct | element bp | insert bp | design md5 | insert md5 |
|---|---|--:|--:|---|---|
| `-5` | `ISM_NOTO16_C02_noto_v2` | 200 | 329 | `0f387eebf4eee8da2d8a085fa447081b` | `6670c605e90d329a68919c11664eebd8` |
| `-7` | `ISM_NOTO16_C03_foxa2` | 200 | 329 | `e75dc5c4961f807bb735450943024036` | `bfb4cd142279fe1ac0fecb5b9f6ae243` |
| `-9` | `ISM_random_seed_42` | 200 | 329 | `85c88ae60aa1ece866904eb9ba1d1e2a` | `c17d28de1a8b456cd2351b355cb339a9` |
| `-11` | `MHB_rank1_joint_48-58` | 200 | 329 | `25cb5fbb633c222a5b9b4d2ea7114ae8` | `99377df96092c57a656290ff9c1efa3f` |
| `-13` | `MHB_rank10_celltype_48-58` | 200 | 329 | `80a8a151c5d457b14dafeef86419fc4b` | `a6a6c8463f8dba43b2a4b4895b0a954f` |
| `-3` | `Hs_T3_tbxta` | 409 | 538 | `4a728cc12ee445701b8f72327bfe2b3e` | `16dd409c11a6f5ae7ae771d83bf6b0f3` |

### `U1351696G0-1`: insert reconstructed, `8e98d4b18870bade88b4918ccc6d49b9`

`-1` is the **imaged positive control**, and its GenBank annotation is broken: the
`Insert Sequence` feature reads `1..193` on a 5589 bp circular plasmid while the mNeonGreen
CDS starts at position 28, so the annotated span contains 166 bp of the reporter. That span
is not a truncation of the right answer, it is a different region.

The real insert **wraps the sequence origin**: `4562..5589` + `1..21`, **1049 bp**, md5
`8e98d4b18870bade88b4918ccc6d49b9`. Reconstructed by the notochord-design session and
confirmed here on four independent lines:

| line | evidence |
|---|---|
| backbone geometry | On all six intact plasmids, `attB_end + 231 = insert_start` and `CDS_start − 7 = insert_end`, exactly. Derived excluding `-1`, and it reproduces `-3`'s 538 bp as well as the five 329 bp cases, so it is not fitted to one length. Applied to `-1`: 4331 + 231 = 4562, and 28 − 7 = 21. |
| junction bases | Positions 22..27 of `-1` read `gcaaac`, character-identical to `-9`'s 2602..2607. The boundary was predicted from geometry, not from this sequence. |
| plasmid length | `-1` is 5589 bp against 4869 for the design plasmids, a 720 bp excess, and 329 + 720 = 1049. The same arithmetic gives `-3`'s 538 from its 209 bp excess, where the answer is annotated. |
| **genome alignment** | The 1049 bp is an **exact, 100%-identity, full-length** match to **GRCz11 chr19:14,191,517-14,192,565**, reverse-complement. `tbxta` occupies 14,187,540-14,191,592 on the **minus** strand, so its TSS is 14,191,592 and this fragment spans **973 bp upstream of the TSS plus 76 bp into the gene body** — a promoter-proximal fragment. |

The fourth line settles what the other three could not: `-1` carries genuine zebrafish
`tbxta` promoter-proximal sequence, driving mNeonGreen with **no minimal promoter** (the
129 bp β-globin minP is absent from the reconstruction; GC 38.3%).

**The boundaries are pinned to the base, in both directions.** Walking each end outward one
base at a time, the extension to 1050 bp stops aligning on **either** side — so the plasmid's
contiguous genomic stretch is exactly 1049 bp, and the genomic/non-genomic transition falls
exactly on both coordinates the geometry predicted.

The mismatch signature is what makes it a boundary rather than a bad alignment: extending
one end gives exactly one mismatch, at that end, with the interior 1049 bp still perfect;
extending both gives two, one at each end.

| extension | plasmid base | forward-strand genome base | position |
|---|---|---|---|
| 5' by one | `4561` = **C** | `T` | chr19:14,192,566 |
| 3' by one | `22` = **G** | `T` | chr19:14,191,516 |

**Both bases are quoted on the forward strand.** The insert is the reverse complement of the
genome, so the same two genome positions read **A** if quoted in the plasmid's orientation.
Two sessions computing this independently reported `T` and `A` for the same base and it took
a check to establish that neither was wrong. State the strand with any base call here, for
the same reason the md5 convention has to be stated with any digest.

That distinction matters, because "a wrong span would not align full-length at 100%" only
bounds the span from being too *large*: a truly larger insert would contain this 1049 bp as
a perfect substring and it would still align. The base-walk is what closes the other
direction. With both closed, the geometry caveat is retired — this is no longer three
consistent inferences but a verified span, and an order sheet could add provenance for the
ordering event without changing what the sequence is.

One caveat stands, narrowed. The alignment fixes the genomic stretch, not GenScript's
definition of "insert". If the ordered insert included non-genomic linker bases, they fall
outside this 1049 bp by construction.

> **Superseded.** An earlier version of this section said `-1` had no digest at either
> level and could not be identified. That was true of what either session had then, not of
> the file. The digest of the annotated span, `c2a5a0764a9deb4f1f07f3dd2f152357`, is
> recorded here **only** so nobody recomputes it and mistakes it for an identifier — it
> hashes 21 bp of real insert plus 166 bp of reporter CDS. Use
> `8e98d4b18870bade88b4918ccc6d49b9`.

## Tracker row 8 is unidentified

Row 8's `construct_name` cell contains only the word `claude`, at 407.5 ng/uL. No sequence
in any committed pool matches it. It cannot be identified from the record, and it should not
be injected until a person states what it is.

## Correction: the resolver defect described here did not exist

An earlier version of this page stated that `_tracker.lookup_alias` would silently return
one of the nine `seed42` molecules, and told the reader to treat every MHB construct
assignment from this side as unverified. That was wrong, and the instruction it carried was
wrong with it.

Tested against a tracker fixture holding nine planted `seed42` constructs: one call returns
`resolved=None`, `slug=None`, `ambiguous=True`, and a warning naming all nine. It fails
closed, and it did so before this page was written. The claim was published without being
checked, and it was passed to another session, which acted on it.

What `lookup_alias` does now, after the fix that followed: the pre-existing refusal covers
several constructs tying at one match tier. `strict=True` adds a refusal for the case where
a hint resolves on a strong tier while the same string also appears in weaker matches,
where the old code returned the strong hit. That is a narrowing of a working refusal.

Use `lookup_by_md5` anyway, for the reason at the top of this page rather than for a defect
in the resolver: a name is not an identifier when nine molecules answer to one.
