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

**These digests are of the 200 bp design element, not of the 329 bp plasmid insert.**
An earlier version of this page called them insert digests, which contradicted its own
`bp` column. The distinction is load-bearing rather than pedantic: a construct built with
the minimal promoter and one built without it share a design element, so they collide on
this digest. That is the exact difference between the two V1 arms, where embryo3 received
`U1351696G0-1` with no minP. A digest here identifies a design element; it does not
identify a plasmid.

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
promoter, 329 bp total, in plasmids `U1351696G0-11` and `-13`. Hashing that 329 bp returns
a digest in no row of this table, by design. For `MHB_rank1_joint_48-58` the insert folds to
`99377df96092c57a656290ff9c1efa3f`; the row below holds the design element's
`25cb5fbb633c222a5b9b4d2ea7114ae8`.

Two endogenous elements were derived from coordinate names rather than an order file, and
the name does not say whether its interval is inclusive or half-open, so both are given.
A construct matching neither is not that genomic window.

| row | name | 501 bp (inclusive) | 500 bp (half-open) |
|---|---|---|---|
| 1 | `peak1_MHB_5prime` `13:29766363-29766863` | `bb1568d3156e90fe09669f45c0646a62` | `b29826bcf3bc6b8d585e2e60c166d064` |
| 2 | `pax2a_promoter` `13:29768602-29769102` | `61c3721674ea40e17a3c614775401f00` | `f457e705cd7243df7a121df5263a5e0d` |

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
