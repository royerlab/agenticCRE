# Vendored from main

This directory contains a vendored copy of `src/agenticcre/sdk/tools/comp_bio_tools.py`
from origin/main (PR #131, May 8 2026).

**Why vendored**: The ISM-design-daniocell branch was forked before PR #131 landed
and is now 191 commits behind main. Rebasing was deferred until after wet-lab
synthesis. This vendored copy lets us use the production `fimo_scan` (with CisBP
zebrafish default) for last-mile motif annotation of the wet-lab candidates.

**Delete after rebase onto main.**

Source: https://github.com/royerlab/agenticCRE/blob/main/src/agenticcre/sdk/tools/comp_bio_tools.py
