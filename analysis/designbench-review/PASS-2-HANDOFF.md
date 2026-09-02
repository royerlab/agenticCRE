# What is left, and how to pick it up

Two evidence blocks are absent from the shipped instrument. Both have resolving
fallbacks, so every rubric item is answerable; four are answerable from thinner
evidence than designed. The reviewer instructions tell people to **abstain and flag**
on those rather than guess, which also tells you which block to finish first — build
whichever one the abstentions actually land on.

| absent block | items that read it | fallback that resolves today |
|---|---|---|
| marker block (`.mkblock`) | BIO-4a, BIO-6 | `.verdict` |
| turn grouping in block 3 | DEC-3 | `block3`, ungrouped but present |

## The marker block

**Recover it:**

```bash
git show 319c7b1^:analysis/designbench-review/make_review_v2.py
```

Verified: the command works and all eleven functions are present in that blob.

321 lines over 11 functions — `markerBlock` 144, `quoteMarkerOutput` 86, `classify` 21,
`fillMarkerRaw` 13, `labelAliases` 12, `pullNumbers` 14, `normLabel` 10, `pullStrings` 7,
`bareLabel` 6, `decodeEntities` 5, `stageTitle` 3.

**Wiring is one line** in `pane_html`, beside `stage_strip(decs)[0]`. `evTarget` already
resolves `.mkblock`, so nothing else needs touching. `check_vocab` currently asserts
`markerBlock` is **absent** — remove it from that list when it returns, or the build goes
red on the correct code.

**The standard is `_validate_caveat_quotes`, and this block needs it more than most.**
Its entire value is that it quotes rather than paraphrases: full float precision, the
tool's own ordering, and — for BIO-6 — the *absence* of "myeloid" is the finding. A
paraphrase here is invisible to a reviewer and silently changes the answer.

So: every quoted fragment must trace to the run's own text; normalisation tolerant of
trimming and intolerant of rewording; a number that cannot be derived prints **nothing,
never a zero**. Reproduce any documented defect before fixing it, so you know the fix acts.

## Why it was not done

It is larger than the stage strip and it is a verbatim quoter. A half-ported quoter that
paraphrases under load is worse than an absent block, because BIO-4a and BIO-6 are answered
from it and the paraphrase does not announce itself. Stopping was the right call; do not
start this without room to finish and verify it.

## Before you trust any measurement of this page

Three copies exist — the build output, `testrun/dist/`, and whatever a server is serving.
Three confident wrong readings came from measuring the wrong one. Run
`./testrun/check_served.sh` first; `./testrun/build_bundle.sh` now invokes it and refuses
to declare a bundle ready when the copies disagree.

Count in a **script-stripped** copy, and separate code from comments. A bare class-name
grep will always differ from a markup-shaped one, permanently, because code has to name
the class it looks for.
