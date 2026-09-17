# Animal ethics statement

**Status: incomplete. Do not submit this document as written.**

This repository records live zebrafish experiments. It records no ethics approval for them. This
file collects what the repository does record, and marks every gap that a person must fill in.
The gaps are marked because an invented approval number, committee name or protocol identifier
would be a research-integrity failure. A blank is safe. A plausible-looking fabrication is not.

This is a journal and funder requirement for reporting animal work. It is not a security
control. For the software's scope and limits, read [responsible-use.md](responsible-use.md).

## What the repository records

Every row cites the file and line it was read from on 2026-09-17.

| Item | What the repository says | Source |
|---|---|---|
| Species | Zebrafish | `analysis/wetlab-validation-imaging/README.md:3` |
| Line | Written as `EKW WT` and `EKW #077` for the control arms. The repository expands `EKW` nowhere. | `analysis/wetlab-validation-imaging/c03-negative-result.md:69` |
| Procedure | Microinjection of a Tol2 construct, producing F0 transgenics | `analysis/wetlab-validation-imaging/README.md:17` |
| Stage at injection | 1-cell stage | `analysis/wetlab-validation-imaging/README.md:294` |
| Stage at imaging | About 48 to 53 hpf. The range reflects an injection hour that is recorded nowhere. | `analysis/wetlab-validation-imaging/README.md:294` |
| Collection and injection date | 2026-08-10, read from the folder prefix | `analysis/wetlab-validation-imaging/README.md`, "Acquisition date" section |
| Imaging date | 2026-08-12, read from `Summary.StartTime` | same section |
| Personnel | "Vera Janssen and Gordon injected six synthetic notochord enhancers into zebrafish, raised the embryos, and imaged two of them" | `docs/lessons/2026-08-19-wetlab-imaging-sprint-retrospective.md:3` |
| Constructs | Six synthetic notochord enhancer designs, plus two `tbxta` control constructs, `1_55_attB_1tbxta` and `3_56_attB_Hs_T3_tbxta` | retrospective line 3; `analysis/wetlab-validation-imaging/c03-negative-result.md:27` |
| Construct synthesis | GenScript order `U1351696G0` | `analysis/wetlab-validation-imaging/README.md:226` |
| Procedure endpoint | Live imaging in brightfield and fluorescence on a Micro-Manager rig and a Leica microscope | `analysis/wetlab-validation-imaging/README.md`, "Pipeline" section |
| Second round | A midbrain-hindbrain-boundary round was recorded as being injected when that note was written | `analysis/wetlab-validation-imaging/c03-negative-result.md:128` |

### Animals scored, as recorded

`curation.csv` on scratch holds a by-eye clutch screen from 2026-08-10. The counts reproduced in
`analysis/wetlab-validation-imaging/c03-negative-result.md:24` give healthy embryos per arm:

| Arm | Healthy embryos scored |
|---|---:|
| `ISM_random_seed_42` | 43 |
| `ISM_NOTO16_C02_noto_v2` | 25 |
| `ISM_NOTO16_C03_foxa2` | 35 |
| `1_55_attB_1tbxta` (control) | 13 |
| `3_56_attB_Hs_T3_tbxta` (control) | 15 |

Those five arms sum to 131 healthy embryos scored. A reporter-free control arm was scored
separately at 0 GFP-positive of 64 healthy embryos on 2026-08-12, and was never imaged. The two
sources disagree on which arm that 64 belongs to:
`analysis/wetlab-validation-imaging/c03-negative-result.md:69` attributes it to `EKW WT` and
`EKW #077` together, and `docs/lessons/2026-08-19-wetlab-imaging-sprint-retrospective.md:96`
attributes it to `EKW #077` alone. A person must resolve that before either figure is reported.

Read every figure above as a scored subset, not as a count of animals used. "Healthy" is the
screening category the wet lab applied. The repository records no number of eggs collected, no
number injected, and no attrition. The retrospective describes the whole sprint as covering 3
embryos and 20 single-plane Leica series
(`docs/lessons/2026-08-19-wetlab-imaging-sprint-retrospective.md:468`).

## What the repository does not record

Each item below is absent from this repository as of 2026-09-17. Where the absence was
established by a search, the item names the terms searched; the rest were established by reading
the files cited in the table above. Each item needs a person.

1. **Ethics approval.** A case-insensitive search for `IACUC`, `ethics`, `animal care` and
   `protocol number` matches zero files. No approval is named anywhere.
2. **The approving body.** No committee, panel or competent authority is named.
3. **The protocol identifier.** None appears.
4. **The institution and the animal facility.** The repository names a compute site, CZ Biohub
   HPC, and never names where the fish were housed or injected. Do not infer one from the other.
5. **Anaesthesia and humane endpoints.** A search for `tricaine`, `anaesthe`, `anesthe` and
   `euthan` matches zero files. No anaesthetic, no analgesic and no endpoint is recorded.
6. **Housing and husbandry.** No temperature, no water quality, no stocking density, no light
   cycle.
7. **The number of animals used.** Only scored healthy embryos are recorded. See the paragraph
   under the table above.
8. **The second experimenter's full name.** The repository gives "Gordon" with no surname and no
   affiliation.
9. **Staged age per specimen.** `manifest.csv` has no staged-age column
   (`analysis/wetlab-validation-imaging/README.md`, "Acquisition date" section). The 48-to-53 hpf
   figure is derived from timestamps, not read from a record.
10. **The reporter protein.** The acquisition metadata names the channel `GFP` and the V1 panel
    captions describe mNeonGreen (`analysis/wetlab-validation-imaging/README.md`, figure table
    and the V1 section). The repository does not settle which fluorophore each construct carried.
11. **Whether the second, midbrain-hindbrain-boundary round was completed**, and how many animals
    it used.

## What a person must supply before publication

Answer each question in writing and record the answer here, with the document it came from.

1. Which body approved this work, under what protocol identifier, valid over what dates?
2. Which institution and which animal facility housed and injected the animals?
3. Do the stages used fall inside or outside your institution's protocol requirement? That is a
   question for the approving body. This repository does not answer it and neither does this
   document.
4. What were the anaesthesia, analgesia and humane-endpoint procedures?
5. How many eggs were collected, how many were injected, and how many animals were used in total
   across both rounds?
6. What are Gordon's full name and affiliation, and the role of each person in the procedures?
7. Which fluorophore did each construct carry?
8. Who owns this document, and when is it next reviewed?

## Why the gaps are left blank

The project has a documented history of plausible figures that nobody checked, across four
successive layers of correction. An approval number is the highest-cost example of that failure
mode: a reader cannot audit it, a journal will accept it, and a reviewer who checks it finds a
fabrication in a compliance statement. This document therefore names no approval it did not
read. Fill each blank from the approval document itself.

---

Last reviewed 2026-09-17. Every citation above was read on that date against this tree.
