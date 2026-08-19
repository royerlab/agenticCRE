# Construct identity by insert md5

Folder labels do not identify constructs. Across the committed MHB pools, nine distinct
200 bp molecules answer to "seed42", six to "seed888" and four to "her5_c1_C", and every
md5 differs. The wet-lab tracker already holds two names truncated at an open parenthesis
(`ISMps-simple-seed_888 (`, `AD-exploit-her5_c1_C (`), and for `her5_c1_C` the missing tail
is exactly what separates four molecules.

**Key the manifest on the md5, not on the label.** Convention: md5 of the insert,
uppercased, whitespace stripped, no trailing newline. Supplied by the notochord-design
session, 2026-08-19.

| tracker row | name | bp | md5 |
|---|---|--:|---|
| 3 | `ISM-random_seed42` | 200 | `bf37a3530ffe1b212bd9e93ae3406cea` |
| 4 | `ISMps-simple-seed_888` | 200 | `ba892b87ef57ded9e01aedbd740b0350` |
| 5 | `AD-exploit-her5_c1_C` | 200 | `cc996309319459df250a439f47bc1257` |
| 6 | `MHB_rank1_joint_48-58` | 200 | `25cb5fbb633c222a5b9b4d2ea7114ae8` |
| 7 | `MHB_rank10_celltype_48-58` | 200 | `80a8a151c5d457b14dafeef86419fc4b` |

Rows 6 and 7: the **built** insert is that 200 bp plus 129 bp of beta-globin minimal
promoter, 329 bp total, in plasmids `U1351696G0-11` and `-13`.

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

## Known defect in this repo's own resolver

`_tracker.lookup_alias` resolves a hint in tiers with exact-slug first. That is the tier
which correctly resolved `tbxta` to `1_55_attB_1tbxta` in the notochord round, and it is
the same tier that would silently return one of the nine `seed42` molecules. It must fail
closed on any hint matching more than one pool entry and return the candidate list rather
than a winner. Until that lands, treat any MHB construct assignment from this side as
unverified.
