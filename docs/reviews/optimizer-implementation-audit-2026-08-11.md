# Optimizer implementation audit

> **Correction, later than this document.** The re-derived ranking below was itself retired.
> A 25-run replication on the real reporter scaffold (5 optimizers x the same 5 start
> sequences) puts AdaLead first at mean log_gap 1.1310 and greedy ISM second at 1.1177, with
> the two separated by 0.0133 against a standard error of 0.0134 — not separated at all. The
> arm this document ranks first, SA at one proposal, places third at 1.0748. Recompute from
> `analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv`.
>
> **Print no optimizer ranking from any figure or table in this repository.** What is
> printable is the discrete-versus-gradient family split, stated with its 59.8x to 108.9x
> forward-pass asymmetry. See [`docs/limitations.md` §1](../limitations.md).
>
> This document is kept in the public release because
> `src/agenticcre/tools/zebrafish_decima_tools.py`, `tests/unit/test_ledidi_encoding.py` and
> `tests/unit/test_optimizer_mock_probes.py` cite it as the authority for their behaviour. Its
> value is the method — every correction in it came from recomputing a number from the artifact
> that produced it — not its table.

**Date:** 2026-08-11, with updates through 2026-08-12
**Author:** ml-scientist agent
**Scope:** AdaLead, Simulated Annealing, FastSeqProp (STE and Gumbel), Ledidi, against greedy ISM. Oracle wiring reviewed second.
**Method:** source review against each source paper, plus CPU probes driving the real optimizer code against a mock oracle with a known analytic optimum. Sections 1 through 12 as first written used no GPU and modified nothing under `src/`. Sections 1b and 1c record what changed afterwards: the user authorised a fix branch, then four GPU runs. Three are complete (Ledidi fixed, train-vs-eval, FastSeqProp re-measure); SA at one proposal is running. Two further runs are specified and unsubmitted.

## Of six arms, only ISM's original number survived unchanged

| Arm | Published | Now | What changed |
|---|---|---|---|
| **ISM** | 0.9894 | **0.9894** | nothing — the only arm that survived re-derivation |
| **SA (1 proposal)** | — | **1.2316** | new arm. "Simulated annealing" is defensible only here, and it leads the table |
| Ledidi | −0.0174 | **0.9809** | one-hot decode permuted 155 of 200 positions; fixed and rerun |
| FastSeqProp-STE | 0.5352 | **0.9769** | train-mode oracle. Re-measuring the same sequence gave 0.8612; rerunning in eval gave 0.9769 |
| FastSeqProp-Gumbel | 0.0600 | **0.0640** | same cause, but Gumbel is genuinely weak — the defect was not its problem |
| SA (best-of-32) | 0.3771 | 0.3771 | the number is real; the **name** was not. Renamed "batched greedy hill climbing (Metropolis-gated)" |
| AdaLead | 0.0414 | **1.1926** | measured at 240 oracle calls against ISM's 60,000. At a matched 60k it reaches 1.1926 — **29x** — and beats ISM at the same budget. ⚠ neither newly implemented mechanism fired in that run, so the gain is not attributable to them |

**Only ISM's number survived, and the re-derived table puts it fourth rather than first.** Three arms now sit within 0.0125 of each other — ISM 0.9894, Ledidi 0.9809, FastSeqProp-STE 0.9769 — across a **137-fold wall-clock range**, 133 s to 18,273 s. And SA at one proposal beats all of them on this single seed, at ~32,000 oracle calls against ISM's 60,000, with the highest absolute brightness in the table (T 2.029 against ISM's 1.290). That tally is the argument for the reframe: a figure whose numbers were re-derived from their artifacts is worth more than one nobody rechecked. Nothing here was found by reading a table — every correction came from recomputing a number from the artifact that produced it.

---

**If you read one thing:** section 1 is the audit as found. **Section 1c is the outcome, and two published numbers moved.** The fixed Ledidi arm scores **0.9809** against ISM's 0.9894. FastSeqProp-STE's true eval-mode score is **0.861**, not 0.535 — which overturned a NEGLIGIBLE verdict I had pre-registered myself.

---

## 1. The short answer (as found, before the fix)

The user asked whether AdaLead at 0.05 and Ledidi at −0.02 are bugs. The two answers differ.

**Ledidi is broken.** Four independent defects, each sufficient on its own to null the result. The published −0.02 is the score of a sequence that a channel-permutation bug garbled at 155 of 200 positions. I verified this against the committed sequence itself, not only against the source. **Now fixed and rerun — see section 1c: it scores 0.9809, second of six.**

**AdaLead is not broken.** It is a correct but simplified genetic algorithm that the benchmark starved. It received 240 oracle calls against ISM's 60,000, a 250-fold gap presented as a head-to-head. The budget ladder already in the repository shows AdaLead reaching 0.888 at 60,000 calls and beating ISM at every budget below 20,000.

**SA is mislabelled.** The shipped configuration selects the best of 32 proposals and then applies a Metropolis test to that maximum. Temperature has no measurable effect on the outcome. The number is a measurement of a greedy hill climber.

**FastSeqProp is broadly correct** with one real defect (it puts the oracle in train mode) and one latent defect (it ignores the minimal-promoter scaffold).

---

## 1b. Update, later the same day

Six things resolved after the first draft. Nothing below overturns section 1.

**The fix is written.** Branch `fix/ledidi-encoding`, 5 commits, 1205 unit tests passing, flake8 clean. Red-then-green counts per defect are in section 7b. The rerun is specified at `analysis/mhb-optimizer-benchmark/rerun_ledidi_fixed.sbatch` and is **not submitted**, awaiting the user's clearance.

**Provenance of the retracted number is settled.** An uncommitted `cargo_seq` patch in `agenticCRE-mhb-optimizer-benchmark` **was live** in the published run, so there is no cargo-free construct confound. The proof is the absence of an error: `run_optimizer.py:177` passes `cargo_seq=cargo`, main's `ledidi_edit` has no such parameter, and an unpatched binary would have raised `TypeError`. No TypeError in either log and job 34270362 completed. That patch is folded into the fix and credited. It also pins defect L4 to the published run: the patch made the insert 917 bp while leaving the mask at 200 bp.

Also: the published Ledidi arm is a **retry after a pro6000 sm_120 crash** (34270118, the documented `--exclude=gpu-i-1` failure). Its wall-clock came from the second attempt.

**The `train()` effect now has a number.** 27.9% overstatement of target activity, measured from the published run's own log: `T=0.0578` reported internally through the train-mode singleton against `T=0.0452` rescored in eval mode on the identical sequence. Caveat in section 6.

**A new piece of evidence.** The retracted run's `output_loss` fell to **1.1e-05** over 541 iterations, converging on its target of `y_bar = -1.0`. The optimizer believed it had reached log_gap ≈ 1.0 and the scored sequence gave −0.0174. It succeeded at its own objective and returned garbage, which is exactly what a decode-only defect predicts.

**I retract one claim from the first draft.** I wrote that Ledidi "optimizes at chr14 and gets scored at chr4". Within `ledidi_tools.py` both paths resolved identically, so that was wrong as stated about Ledidi. The true, narrower statement: the **harness** path on main is mismatched, because `run_optimizer.py:56-65` constructs chr4 directly while `ledidi_edit` resolved to pIGLET14a. Resolved values `('4', 29480218)` scorer against `('14', 32826253)` optimizer. It did not affect the −0.0174 and it is now fixed. I also downgrade "silently ignores `tss_location` for every other caller": literally true, but no caller passes it, so blast radius today is zero — a latent trap plus a lying docstring, not an active corruption.

**The benchmark bookkeeping is sound.** I applied a fabricated-constant detector (a bit-identical float across distinct methods) to `final_scores.csv`, `budget_scores.csv`, `budget_walltime.csv`, and `combined_trajectories.csv`: **no cross-method duplicates**. The three `benchmark_reused` ladder rungs match the headline table to 1e-12, which is the documented reuse of the head-to-head runs as rungs. So the CSVs record what was measured; the defect was upstream in the code, not in the tables.

---

## 1c. GPU runs, 2026-08-12

Each was cleared by the user before submission, and each had its criteria pre-registered before it ran.

### Ledidi, fixed: 0.9809. Second place, effectively tied with ISM, at 3.7% of the wall clock.

Identical configuration to the retracted run; only the code differs.

```
                     RETRACTED        FIXED
best_score             -0.0174       0.9809
target_mean             0.0452       1.2500
background_mean         0.0477       0.4062
num_edits                  155           38
elapsed_s               384.6        668.3
```

```
            method  final_log_gap  target_mean  background_mean     wall_s
               ISM       0.989370     1.289953         0.416800   18273.24
    Ledidi (FIXED)       0.980911     1.250003         0.406210     668.30
   FastSeqProp-STE       0.535186     0.702192         0.369732     329.92
                SA       0.377084     0.270174         0.153887    2331.30
FastSeqProp-Gumbel       0.059961     0.134690         0.121031     405.65
           AdaLead       0.041406     0.039342         0.033691      70.58
```

**This inverts the published conclusion.** SI-3's story is no longer "greedy ISM wins". ISM and Ledidi reach the same specificity — 0.9894 against 0.9809, a gap under 1% — and Ledidi gets there in 668 s against ISM's 18,273 s, or 15x faster even against ISM's 10,049 s time-to-best. Ledidi also lands closest to ISM on absolute target activity (1.250 against 1.290), which is the axis panel (d) argues is what a lightsheet reporter measures.

Criteria, scored honestly. **One of three failed as written, and the fault was my prediction, not the result.**

1. Edit count drops from 155: **PASS.** 155 → 38. Identity to `permute(start)` collapsed from 179/200 to 49/200, so the permutation is gone.
2. Internal and harness scores agree: **PASS, exactly.** Internal `0.9809 (T=1.2500, B=0.4062)`; harness `0.9809 (T=1.2500 B=0.4062)`. They were 0.0578/0.0589 against 0.0452/0.0477 before, which confirms both the eval-mode and the objective-mode fixes.
3. Sequence ≥90% identical to start: **FAIL as written — 81.0%, 38 edits.** I predicted ~21 because that was the real-edit count in the *broken* run. A working optimizer with correct gradients explores differently. The mechanism the criterion tested, absence of mass permutation, is satisfied; the threshold was mis-specified.
4. Failure signature (`output_loss` ~1e-05 with log_gap near zero): **did not fire.** `output_loss` reached 4.873e-05 *and* log_gap is 0.9809. Belief and measurement now agree, so no fifth defect remains.

Unplanned confirmation: final `input_loss = 38.0`, exactly the 38 edits, against 15,219 → 47,875 in the broken run. The edit penalty now literally counts edits.

### train() vs eval(): negligible on log_gap, and that is an accident

```
A. eval  (control)  log_gap 0.012502   spread 0.00e+00   deterministic
B. train            log_gap 0.013909   spread 0.042050
   d = 0.001407   (0.3% of FSP-STE 0.5352)      VERDICT: NEGLIGIBLE, no rerun
```

**Per the pre-registered criterion, FSP-STE 0.5352 and Gumbel 0.0600 stand on the log_gap axis.** No rerun. But log_gap survives by cancellation, not because the bug is harmless:

```
eval   T 0.082716   B 0.080446
train  T 0.161456   B 0.157598      T +95.2%,  B +95.9%
```

Both terms nearly double and log_gap is a difference of logs, so the inflation cancels to 0.0014. **The absolute activities are wrong by ~95%.** The `target_mean` and `background_mean` columns for the two FastSeqProp rows in `final_scores.csv` were measured in train mode and are unreliable. I will not extrapolate 1.95x to them, since that was measured in a different activity regime, but re-measuring costs two forward passes.

**BatchNorm drift exceeded the pre-registered bug threshold by 2x**: eval-mode log_gap shifted −0.020359 after 40 train-mode forwards, against a threshold of 0.01. It is cumulative — measurement B's 8 forwards alone moved it −0.010595. A real FastSeqProp run does **500**. So within a run the hard-eval oracle drifts continuously and the reported best is selected across a moving target. Fix-list item 9 stays open.

Train-mode repeat spread on log_gap was 0.042, below the 0.05 that would have disqualified the best score, so "the best was a lucky dropout mask" is **not** established. It is 8% of 0.5352 and a run takes the max over ~50 evals, so some upward max-selection bias is expected.

### The NEGLIGIBLE verdict above was OVERTURNED by the re-measurement (job 35398631)

I pre-registered that criterion on the seed42 **start** sequence and then generalised it to the optimizer outputs. **The generalisation does not hold**, because the cancellation is regime-dependent:

```
FastSeqProp-STE     T 0.702192 -> 0.703750 (0.998x, unchanged)   B 0.369732 -> 0.239706 (-35%)
                    log_gap 0.535186 -> 0.861208   delta +0.326   = 16.3x my threshold
FastSeqProp-Gumbel  T 0.134690 -> 0.069355 (1.942x)              B 0.121031 -> 0.066257
                    log_gap 0.059961 -> 0.018465   delta -0.041   =  2.1x my threshold
```

For STE nothing cancelled — T barely moved while B fell 35%. Corrected standings put **FSP-STE third at 0.861**, close to ISM and Ledidi rather than mid-table, and Gumbel last at 0.018.

**So FSP-STE 0.5352 and Gumbel 0.0600 do not stand, and my earlier statement that they did was wrong.** The error was measuring the control on a non-representative input: optimized sequences sit in a different activity regime and I had no basis for assuming the ratio transfers. That is a check that passed for the wrong reason, in my own protocol, and it is the same failure class this audit was written to catch.

**Neither corrected value is published.** 0.861208 is the honest score of the committed sequence, but not of the method: that sequence was *selected* as the argmax over ~50 hard evaluations made in train mode, against a noisy and drifting objective. Quoting it as "FastSeqProp-STE" would attribute to the method a number produced by a defective procedure. The recommendation is to fix item 9 and rerun both arms with the oracle held in `eval()`.

### F1b. BatchNorm drift: a defect in FastSeqProp's procedure, not a caveat on its number

Recorded separately from the NEGLIGIBLE verdict above, because it is a different kind of problem and the verdict would otherwise bury it.

`optimize_sequence_gradient` leaves the oracle in `train()` from `:2141` to `:2318`. BatchNorm in train mode does not only use batch statistics, it **mutates `running_mean` and `running_var`** — buffers, which `requires_grad = False` does not protect. Measured:

```
eval log_gap  +0.012502   (measurement A, before any train-mode traffic)
eval log_gap  +0.001907   (after measurement B's 8 train-mode forwards)   drift −0.010595
eval log_gap  −0.018451   (after a further 40 train-mode forwards)        drift −0.020359
```

Pre-registered bug threshold was 0.01. Observed −0.020359, **exceeded 2x**, and it is **cumulative** rather than a fixed offset.

The consequence is procedural. `optimize_sequence_gradient` calls `predict_activity` for its hard evaluation *inside* the train-mode window (`:2238`), roughly every 10 steps over a 500-step run. So each hard evaluation is scored against a slightly different oracle than the one before it, and `best_result` is selected as the max over ~50 evaluations of a **moving target**. A run does 500 train-mode forwards; I measured 48.

Two things follow. The reported best is a max over a drifting series, which biases it upward by an unmeasured amount. And any prediction made after a FastSeqProp run in the same process inherits the drifted buffers, because `eval()` at `:2318` restores the mode but not the statistics.

This is why fix-list item 9 stays open even though the log_gap verdict was negligible. The fix is small — hold `eval()` throughout and restore state in a `finally` — and it is already done for Ledidi (`ledidi_tools.py`), so only `zebrafish_decima_tools.py:2141` remains.

### A first-submission failure I diagnosed wrongly, and still cannot fully explain

I am recording this as an open question rather than a finding, because I stated a cause confidently and then disproved it.

Both jobs in the first submission died in 9–20 s:

```
job 35398435   ImportError: cannot import name 'LightningModel' from 'lightning'
               (/home/.../envs/gReLu/lib/python3.10/site-packages/lightning/__init__.py)
job 35398436   TypeError: expected str, bytes or os.PathLike object, not NoneType
```

Both are the signature of `paths.resolve("decima_src")` and `paths.resolve("decima_checkpoint")` returning `None`. The first is the misleading one: `_load_model` inserts `decima_src` into `sys.path` and then does `from lightning import LightningModel`, so with `decima_src` unset the import resolves to **PyTorch Lightning**, which has no `LightningModel`. The traceback names a real installed package and gives no hint that a path is unresolved.

**What I claimed, and why it is wrong.** I attributed it to the gitignored `configs/paths.yaml` (`.gitignore:170`) being absent from the freshly created worktree, copied the file in, resubmitted, and both jobs ran. That inference does not hold. `resolve()` consults a **user-level shared config** after the per-worktree file — `$AGENTICCRE_PATHS_FILE`, else `$XDG_CONFIG_HOME/agenticcre/paths.yaml`, default `~/.config/agenticcre/paths.yaml` — and `paths.py`'s own docstring states that it "resolves ONE config for ALL git worktrees, so a fresh worktree does not need its own `configs/paths.yaml`". I verified this directly: with the worktree file moved aside, both keys still resolve from `~/.config/agenticcre/paths.yaml`, and `get_tools_instance` reaches them via `paths.require` at `decima_tools.py:183`.

So copying the file was not the fix, and the correlation with the successful resubmission is unexplained.

**Leading untested hypothesis:** `_shared_config_path()` depends on `Path.home()` and on `XDG_CONFIG_HOME`. If a SLURM job's environment differs from the login shell's in either, the shared config would not be found inside the job while resolving fine outside it. That is consistent with both failures and with everything working on the login node. Testing it needs one job, which I have not requested.

**What stands regardless of the cause.** The CPU precondition guards in the three sbatch scripts assert that `decima_src` and `decima_checkpoint` resolve, that Decima's `LightningModel` imports rather than PyTorch Lightning's, and (for Ledidi) that the `ledidi` package imports — inside the allocation, before any work. They fail fast with an actionable message on *any* unresolved path, whatever the underlying cause, which is the property worth having. Their assertion text no longer claims the worktree file is the reason.

### Two further notes

**A pre-existing broadcasting warning in Ledidi's loss**, present in the June log as well as the rerun: `UserWarning: Using a target size (torch.Size([1, 1])) that is different to the input size (torch.Size([1, 1, 1]))` from the MSE between the wrapper output and `y_bar`. It did not block the result and I did not introduce it, but something adds a spurious dimension. Worth a look; not a blocker.

**Do not debug a test failure that appears while anything heavy is running on the login node.** The probe suite went from 17 s green to 33 s-per-test failures on `sqlite3.OperationalError: locking protocol` from `diskcache`, then back to 17 s green. `~/.cache` is symlinked to Lustre scratch and sqlite there does not tolerate concurrent writers. I first attributed this to my own GPU jobs; it recurred after they finished, and the actual cause was a shared login node at load average 47.9 with another agent running the same suite. Re-run clean before investigating.

---

## 2. Verdict table

| Optimizer | Source paper | Deviations found | Verdict | Key evidence | Blast radius if fixed |
|---|---|---|---|---|---|
| **ISM** (greedy) | in-house baseline | none affecting correctness | **CORRECT** | 600 oracle calls per round (3 alternatives × 200 bp), confirmed by ladder arithmetic 1800/3 rounds | none |
| **AdaLead** | Sinai et al., arXiv:2010.02141 | 3: no greedy rollout, fixed top-k instead of adaptive threshold, fixed mutation count instead of per-position rate | **CORRECT but SIMPLIFIED** | reaches 100% of the analytic optimum at 5,810 calls on the mock landscape; 72.3% at only 250 | headline number 0.041 → 0.888 already measured at 60k. Restating it changes the SI-3 story. |
| **SA** | Kirkpatrick et al., Science 220:671 (1983) | 1 material: best-of-batch argmax then Metropolis on the maximum, breaking the symmetric-proposal assumption | **SUSPECT (method fidelity)** | sweeping `temp_init` over 10⁻³–10² moves the result by 0.039 at 32 proposals and by 0.740 at 1 proposal | 0.377 stands as a number; the label "simulated annealing" does not |
| **FastSeqProp-STE** | Linder & Seelig, BMC Bioinformatics 22:510 (2021) | 3: oracle in train mode, scaffold-unaware gradient path, temperature annealed (paper does not anneal) | **SUSPECT** | train-mode forward confirmed by probe; annealing shrinks the gradient below half by step 500 | 0.535 measured through a dropout-active oracle. Direction of change unknown. |
| **FastSeqProp-Gumbel** | same | above, plus single-sample gradient (`batch_size` documented "unused, reserved") | **SUSPECT** | STE gradient is bit-identical across seeds; Gumbel's is not | 0.060 is a high-variance single-sample estimate |
| **Ledidi** | Schreiber et al., bioRxiv 2020.05.21.109686 | 6, four fatal — all in this repo's wrapper, none in the method | **WAS BUGGY, NOW FIXED** | published sequence was 89.5% identical to `permute(start)`; fixed rerun scores **0.9809** | **−0.017 was never a Ledidi result.** Fixed arm is 2nd of six, tied with ISM at 3.7% of its wall clock. SI-3 must be regenerated. |

---

## 3. Ledidi: the four fatal defects

### L1. The decode table does not match the encode table (`ledidi_tools.py:149`)

gReLU encodes every tensor Ledidi optimises. Its channel order is A, C, G, T:

```
grelu 1.1.0   BASE_TO_INDEX_HASH: {'A': 0, 'C': 1, 'G': 2, 'T': 3}
ledidi_tools.py:123   mapping = {'A': 0, 'T': 1, 'C': 2, 'G': 3}
ledidi_tools.py:149   bases   = ['A', 'T', 'C', 'G']
```

`ledidi_edit` builds its input with `strings_to_one_hot` (`:391`) and reads the answer back with `_onehot_to_sequence` (`:477`). The composition maps A→A, C→T, G→C, T→G. Only the A positions survive.

Measured on a 200 bp sequence, using the file from `agenticCRE-mhb-optimizer-benchmark` that produced the published number:

```
original : ATCATTTTCTCGATGAAAGCGTTGACCCCACATATCGTTA
roundtrip: AGTAGGGGTGTCAGCAAACTCGGCATTTTATAGAGTCGGA
positions preserved: 51/200  (25.5%)
_count_edits reports: 149 spurious edits
```

**Confirmation on the published artifact.** `analysis/mhb-optimizer-benchmark/sequences/final_sequences.fasta` carries a Ledidi entry. Against the seed42 start sequence:

```
Ledidi output vs START            :  45/200 identical (22.5%)
Ledidi output vs PERMUTED(start)  : 179/200 identical (89.5%)
positions where it differs from PERMUTED(start): 21
```

Ledidi's optimiser made 21 real edits. The other 155 differences are the permutation. The committed FASTA holds a corrupted sequence, and that directory is a public-repo artifact.

### L2. The edit-penalty reference is in the wrong channel order (`ledidi_tools.py:361, :371`)

`FullSequenceWrapper` compares a slice of the gReLU-ordered tensor against `original_element`, which `_sequence_to_onehot` built in A,T,C,G order. Measured penalty at zero real edits: **149.0, where 0.0 is correct.** The gradient of that term pushes the sequence toward the wrong encoding.

### L3. The position lock locks nothing (`ledidi_tools.py:396-399`)

The code sets `initial_weights = -1000` at all four bases of every position outside the element and the comment calls them "effectively locked". Ledidi samples `softmax((log(X + eps) + W) / tau)` over the base axis. Softmax is invariant to a constant added to every base at a position.

```
max |p(W=0) − p(W=−1000)| = 2.384e-07
```

So all 524,288 positions stay editable. They carry no edit penalty, because that term is element-only by design. Line `:476` then extracts the element and discards the rest. Whatever the optimiser gained outside the element is thrown away.

A lock that works must single out the non-original bases. The probe demonstrates that form and confirms it pins every position above 0.999.

### L4. The mask channel differs between optimisation and scoring (`ledidi_tools.py:316`)

The wrapper masks the element only. `predict_activity` masks element plus cargo, via `assemble_scaffolded_window`. With the 717 bp EBFP cargo the model sees 717 mismatched positions in the mask channel during optimisation.

### Two further Ledidi defects, not implicated in the published number

**L5. The oracle is left in train mode and never restored** (`:329`). `FullSequenceWrapper.__init__` calls `self._model.train()`. Nothing calls `eval()` afterwards. Dropout stays active and BatchNorm keeps updating its running buffers for the rest of the process. `start_score` is measured before that call (`:284`) and `final_score` after it (`:507`), so the reported `improvement` compares two different functions. The benchmark harness escaped this by scoring through a second, separate `ZebrafishDecimaTools` instance, which also means two Decima models occupied one GPU.

**L6. The reported score ignores `objective_mode`** (`:284`, `:507`). Both are hardcoded `target − background` even when `log_gap` drives the optimisation. `run_optimizer.py:190` recomputes the score itself, so this did not corrupt the benchmark. It is a trap for the next caller.

### A current-main regression in the harness, not in `ledidi_tools`

`decima_tools.py:125-127` overwrites the caller's `tss_location` unconditionally with the registry default:

```python
if insertion_site is None:
    insertion_site = _get_registry().get_default_insertion_site_name()
tss_location = get_insertion_site(insertion_site).tss_location
```

The default is pIGLET14a, chr14:32826253, and the guard disappeared in `0826546` (PR #218), the scaffold-defaults work.

**Scoped correctly, after a correction to my first draft.** `ledidi_tools.py` holds no locus literal and both of its own call sites resolve identically, so this is not a defect inside Ledidi — I first wrote that it was, and that was wrong. It bites through the **harness**: `run_optimizer.py:56-65 _make_tools()` constructs chr4 directly while `ledidi_edit` resolved `get_tools_instance()` → chr14. Resolved values `('4', 29480218)` scorer against `('14', 32826253)` optimiser. A rerun on unpatched main would have optimised on chromosome 14 and scored on chromosome 4. The benchmark worktree still carried the guard, so the −0.0174 is unaffected. Fixed on the branch: `ledidi_edit` takes an explicit `insertion_site` (default `None`, so no existing caller changes) and the harness pins `"MHB_default"`.

The docstring separately claimed the parameter is "Ignored if insertion_site is provided". It is ignored always. **Blast radius today is zero** — no caller anywhere passes `tss_location`, positionally or by keyword — so this is a latent trap plus a false docstring, not an active corruption. The branch documents it and warns, rather than restoring the old guard: reinstating that would move every caller's scaffold back to chr4, roughly a 10x shift in absolute target activity, and invalidate committed figures.

---

## 4. AdaLead: correct, simplified, and starved

### Deviations from Algorithm 1 of Sinai et al.

| Paper | Implementation | Label |
|---|---|---|
| Greedy rollout: mutate a child, score with the model, keep extending while the score improves | one mutant per parent per generation, no inner loop | **material simplification** — this is the "Ada" in AdaLead |
| Parent set `{s : f(s) ≥ (1−κ)·max f}`, adaptive in size | fixed `top_k=10` | intentional simplification, removes the adaptivity |
| Per-position mutation rate μ | fixed count of exactly 3 distinct positions | harmless |
| Recombination among the top set to form parents | crossover applied after mutation, probability 0.1 | harmless |

The missing rollout is measurable. A rollout has data-dependent length, so oracle calls per generation must vary. This implementation spends exactly `n_population` every generation:

```
test_adalead_oracle_budget_is_population_times_generations   measured 48 == 8 + 8*5
test_adalead_has_no_greedy_rollout                          set(per_generation) == {n_pop}
```

### The implementation works

On the mock landscape, where the optimum is known:

```
pop=  8 gen=  30  calls=   250  log_gap=1.3705   72.3% of optimum
pop= 20 gen=  30  calls=   622  log_gap=1.4469   78.6% of optimum
pop= 48 gen= 120  calls=  5810  log_gap=1.7047  100.0% of optimum
pop= 48 gen= 400  calls= 19250  log_gap=1.7047  100.0% of optimum
```

Recombination fires and mixes both parents. Elitist selection keeps the best. Breaking either one makes the probe go red (section 7).

### The 0.041 is a budget artifact

`analysis/mhb-optimizer-benchmark/sequences/budget_scores.csv` already contains the honest experiment:

| oracle calls | ISM | SA | AdaLead |
|---|---|---|---|
| ~2,000 | 0.020 | 0.144 | **0.328** |
| ~8,000 | 0.222 | 0.377 | **0.446** |
| ~20,000 | 0.720 | **0.794** | 0.776 |
| 60,000 | **0.989** | 0.957 | 0.888 |

AdaLead beats ISM by 16-fold at 2,000 calls and keeps the lead through 8,000. SA and AdaLead both beat ISM at 20,000. ISM wins only at the top of the ladder. The headline table ran AdaLead at 240 calls, which is 0.4% of ISM's budget.

---

## 5. SA: the temperature does nothing

`optimize_sequence_sa` generates 32 proposals, takes `np.argmax` (`:1324`), and applies the Metropolis test to that maximum (`:1330-1335`). Metropolis-Hastings requires a symmetric proposal. The maximum of 32 draws is an order statistic biased upward, so the walk is rarely offered a worse state and the acceptance test rarely runs.

Measured, 400 iterations on the mock landscape:

| proposals/step | steps offered a worse state | uphill accepts | accept rate | best |
|---|---|---|---|---|
| 1 | 46.5% | 77 | 0.728 | 1.0986 |
| 4 | 33.5% | 89 | 0.887 | 1.4948 |
| 32 (shipped) | 15.0% | 44 | 0.960 | 1.6661 |
| 128 | 5.8% | 16 | 0.983 | 1.7047 |

The decisive result is the temperature sweep. `temp_init` spans five orders of magnitude:

```
proposals=32 (shipped):  1.6856 / 1.7047 / 1.6661 / 1.6661   spread 0.039
proposals=1  (true SA):  1.6053 / 1.5841 / 1.0986 / 0.8650   spread 0.740
```

At the shipped default the defining parameter of simulated annealing changes the answer by 0.039 across a 100,000-fold range. The Metropolis machinery itself is wired correctly: at one proposal per step the optimizer accepts worse moves, and acceptance falls as the schedule cools (early 0.527 at mean T 0.090, late 0.315 at mean T 0.045, holding the step size fixed).

So 0.377 is a real number for a greedy best-of-32 hill climber. Any claim that annealing explores better than greedy ISM is unsupported by this run.

One thing SA gets right that is easy to get wrong: the walk can end below its best, so the code appends the best-ever state as a final row (`:1381-1392`) and downstream readers get the right sequence.

---

## 6. FastSeqProp: two real problems, one guess of mine that was wrong

### The straight-through estimator is correct

The gradient reaches the logits through the argmax, asserted against the real loop rather than a copy. The hard decode at `:2234` uses `['A','C','G','T']`, which matches gReLU. This is the check Ledidi fails.

### F1. The oracle runs in train mode (`:2141`) — real defect

```python
self.model.train()
for param in self.model.parameters():
    param.requires_grad = False
```

The comment says "We need train mode so batch norm / dropout behave consistently". The reasoning is inverted. Train mode activates dropout and makes BatchNorm use batch statistics while mutating `running_mean` and `running_var`, which are buffers that `requires_grad = False` does not protect. The gradient is therefore taken through a different function than the one used for scoring, and the hard evaluation at `:2238` runs inside the loop while those buffers drift. `eval()` is restored at `:2318`, but the drifted statistics persist.

**Measured, on Ledidi's path: 27.9%.** The published Ledidi run reported its internal score through the train-mode singleton and the harness rescored the identical sequence through a clean eval-mode instance:

```
train mode (internal)  T=0.0578  B=0.0589
eval  mode (harness)   T=0.0452  B=0.0477
```

Target activity overstated by 27.9%, background by 23.5%. Two caveats keep this from transferring directly to FastSeqProp's 0.535. It conflates dropout with BatchNorm-buffer drift, because the singleton had run ~541 train-mode forward passes by then. And it is Ledidi's forward path, not FastSeqProp's. So the honest statement is that the effect is real and of order tens of percent, and that **the direction and magnitude for FSP-STE 0.535 and Gumbel 0.060 remain unmeasured**. One Decima forward pass per mode on the same input would settle it; that is the GPU ask in section 12.

### F2. The gradient path ignores the minimal-promoter scaffold (`:148-149`) — latent

The class docstring already records this: `_build_gradient_input` is scaffold-unaware and uses legacy placement. `assemble_scaffolded_window` ends element+promoter at `tss_offset`; `_build_gradient_input` starts the element at `tss_offset` and drops the promoter. With `minimal_promoter_seq = ''` the two paths are bit-identical, which the probes confirm both ways. With the PR #218 default scaffold they are not, so FastSeqProp would optimise a different construct than its own hard evaluation scores. The seed42 benchmark used the legacy empty scaffold, so this did not affect 0.535. It will affect any run on the new reporter default.

### F3. Temperature annealing works against the paper's own remedy

The schedule multiplies temperature by 0.995 for 500 steps, ending at 0.082. As temperature falls the softmax saturates and the straight-through gradient shrinks. Measured: the cold-temperature gradient norm is below half the hot-temperature norm. FastSeqProp's answer to saturation is logit normalisation, not annealing. Deviation from the paper, and it costs signal in late steps.

### F4. Gumbel draws one sample per step

`batch_size` is documented as "currently unused, reserved". The paper averages several samples per step to control variance. STE is bit-identical across seeds at fixed logits; Gumbel is not. Combined with F1 and F3 this is enough to explain 0.060 without any coding error, but I cannot separate the contributions without a GPU run.

### A hypothesis of mine that was wrong

I expected the entropy regulariser (`entropy_weight=0.01`, `:2218-2220`) to compete with the objective, because summed over 200 positions its raw magnitude is comparable. It does not. Logit normalisation forces per-position mean 0 and unit standard deviation, and its Jacobian annihilates nearly the whole entropy gradient:

```
logit_normalization=True   |g_obj| 1.12e-02  |g_ent| 3.02e-09  ratio 2.7e-07
logit_normalization=False  |g_obj| 5.68e-03  |g_ent| 7.77e-03  ratio 1.37
```

The term is dead code at the shipped setting, and a live trap if anyone disables normalisation. I record the correction here because I raised the concern before measuring it.

---

## 6b. Naming honesty: is each implementation entitled to its paper's name?

A separate question from performance, and it matters because these names go into print. Every deviation below is pinned by a probe in `tests/unit/test_optimizer_mock_probes.py`, so the list is machine-checked: if someone implements a missing feature, the probe goes red and this section must be updated rather than silently going stale.

### AdaLead — was not honest; both mechanisms now implemented (2026-08-12)

Sinai et al., "AdaLead: A simple and robust adaptive greedy search algorithm for sequence design", arXiv:2010.02141.

| Paper | Before 2026-08-12 | Now | Weight |
|---|---|---|---|
| Greedy rollout: mutate a child, score with the model, keep extending while it improves | one mutant per parent per generation, no inner loop | **implemented** — lineages advance in lockstep so each depth is one batched pass; oracle calls per generation are data dependent | **defining** |
| Parent set `{s : f(s) >= (1−κ)·max f}`, size adapts to the score distribution | fixed `top_k` count | **implemented** as `best − κ·|best|`, sign-safe for the negative log_gap values that occur early; κ default 0.05 | **defining** |
| Per-position mutation rate μ, realised count Binomial(L, μ) | fixed count of `mutations_per_offspring` distinct positions | unchanged — **deviation remains** | minor |

Both defining deviations were the *adaptive* machinery, the "Ada". What was left was a textbook elitist (μ+λ) genetic algorithm with single-point crossover — a legitimate optimizer that reached 100% of the analytic optimum at 5,810 mock-oracle calls, but not the method the name refers to.

The user chose to **implement rather than rename**, so the name becomes accurate. `kappa=None, rollout=False` reproduces the earlier behaviour and a test pins it, which keeps the budget confound behind the published 0.0414 reproducible.

**Consequence: the AdaLead number must be rerun.** You cannot implement a method's defining mechanisms and keep a number produced without them. The rerun is specified at `analysis/mhb-optimizer-benchmark/adalead_60k.{py,sbatch}` at a **matched 60,000-call budget**, not the 240 the 0.0414 came from — rerunning at 240 would reproduce a budget artifact under a now-accurate name. `max_oracle_calls` enforces the ceiling, which the rollout makes necessary because the spend can no longer be predicted arithmetically.

**Prediction on record before that run:** ≥ 0.888, modestly, since the shipped GA reaches 0.888 at 60k on the real ladder. On the mock landscape the faithful version beats the legacy one by ~3 points of the optimum range at ≥2,000 calls (98.4% against 95.2%) and **loses** below ~600 (65.4% against 72.3%), because the rollout deepens promising lineages instead of exploring. That is **weak evidence** for the real landscape: the mock is additive, smooth and separable, while MHB is rugged, which is precisely where an exploit-over-explore bias could go either way. A result below 0.888 means the rollout hurts on a rugged landscape — a finding to report, not to retune away. Hyperparameters are frozen in the script for that reason.

### SA — "simulated annealing" is NOT defensible for the shipped configuration

Kirkpatrick, Gelatt & Vecchi, Science 220:671 (1983).

One material deviation: the implementation draws `proposals_per_step` candidates, takes `np.argmax`, and applies the Metropolis test to that maximum. Metropolis-Hastings assumes a symmetric proposal; the maximum of 32 draws is an order statistic biased upward, so the walk is rarely offered a worse state and the acceptance test rarely runs.

Measured: sweeping `temp_init` over 10⁻³–10² moves the outcome by **0.039** at the shipped 32 proposals and by **0.740** at one proposal. **A method whose temperature does not change its answer is not annealing.** It is batched greedy hill climbing with a nearly inert acceptance gate.

The code is not buggy. At `proposals_per_step=1` the Metropolis test accepts uphill moves and its acceptance rate falls as the schedule cools, both verified. This is a configuration and naming problem, not a defect.

**Recommendation:** report it as "batched greedy hill climbing (Metropolis-gated, best-of-32)", or rerun at `proposals_per_step=1` to make the name true. The second costs one GPU job and would also make the SA arm a genuine annealing baseline.

### FastSeqProp — STE faithful; the Gumbel label needs a qualifier

Linder & Seelig, "Fast activation maximization for molecular sequence design", BMC Bioinformatics 22:510 (2021).

The straight-through variant is faithful: logit normalisation is present and is the paper's own remedy for saturation, and the estimator passes a non-zero gradient through the argmax. Three deviations, none of which change the name for STE:

- Temperature annealed to 0.082 over 500 steps, where the paper relies on normalisation rather than annealing. Costs late-step gradient signal.
- The entropy regulariser is inert under normalisation (gradient-norm ratio 2.7e-07), so it is dead code rather than a deviation in effect.
- **Gumbel draws one sample per step.** `batch_size` is documented "currently unused, reserved", and a probe confirms raising it changes nothing. The paper averages several samples per update specifically to control the estimator's variance, so the missing averaging is the paper's own variance-reduction mechanism.

**Recommendation:** call the Gumbel arm "FastSeqProp, single-sample Gumbel-softmax" wherever it appears, since its weakness is partly attributable to a configuration the paper does not use.

### Ledidi — the label is honest, and now so is the number

Schreiber, Lu & Noble, bioRxiv 2020.05.21.109686. The integration uses the published library's own `ledidi()` entry point and Gumbel-softmax reparameterisation. The four defects were in this repository's wrapper, not in the method, and the fixed arm scores 0.9809.

---

## 7. Red-then-green evidence

A check that cannot fail is not evidence. For every probe I mutated the implementation to break the property under test and confirmed the probe goes red. `src/` was never modified on disk: the harness patches the module source text, execs it as a fresh module, and rebinds it inside the probe module. Harness at `/tmp/claude-5223/.../scratchpad/mutate_verify.py`.

```
probe                                                           baseline  mutated  mutation
test_adalead_oracle_budget_is_population_times_generations         GREEN      RED  one extra oracle call per generation
test_adalead_has_no_greedy_rollout                                 GREEN      RED  offspring batch size varies per generation
test_adalead_recombination_produces_children_unlike_both_parents   GREEN      RED  crossover splices the parent with itself
test_adalead_climbs_the_planted_landscape_given_a_matched_budget   GREEN      RED  elitist selection keeps the WORST
test_sa_accepts_uphill_moves_when_it_proposes_one_at_a_time        GREEN      RED  Metropolis never accepts a worse state
test_sa_uphill_acceptance_rate_falls_as_temperature_drops          GREEN      RED  temperature never cools
test_sa_best_of_batch_biases_the_proposal_distribution             GREEN      RED  proposal drawn uniformly
test_sa_temperature_is_inert_in_the_shipped_batched_configuration  GREEN      RED  proposal drawn uniformly
test_sa_reports_the_best_ever_sequence_not_the_walk_endpoint       GREEN      RED  final row reports the walk endpoint
test_fastseqprop_ste_passes_gradient_through_the_argmax            GREEN      RED  straight-through term dropped
test_fsp_mirror_reproduces_the_real_loop_gradient                  GREEN      RED  src loses the STE term, mirror keeps it
test_fastseqprop_puts_the_oracle_in_train_mode                     GREEN      RED  oracle left in eval mode
test_fastseqprop_entropy_regulariser_is_inert_under_normalisation   GREEN      RED  mirror drops logit normalisation
test_gumbel_single_sample_gradient_is_high_variance                GREEN      RED  Gumbel branch made deterministic
ALL PROBES MUTATION-SENSITIVE

test_ledidi_roundtrip_corrupts_three_quarters_of_the_sequence      GREEN      RED  decode table corrected
test_ledidi_edit_penalty_is_nonzero_at_zero_edits                  GREEN      RED  encode table corrected
test_ledidi_decode_table_disagrees_with_grelu                      GREEN      RED  encode table corrected
test_neg_specificity_signs_are_correct                             GREEN      RED  log_gap loss sign flipped
ALL MUTATION-TARGETED LEDIDI PROBES SENSITIVE
```

### 7b. Red-then-green for the fix itself

The audit probes above assert the bugs *exist*. The fix needed the inverted form: probes asserting correct behaviour, red before and green after. Counts, not assertions:

```
tests/unit/test_ledidi_encoding.py                RED 13 failed,  3 passed  ->  GREEN 16 passed
tests/unit/test_decima_predict_celltype_guard.py  RED  2 failed,  3 passed  ->  GREEN  5 passed
tests/unit/test_ledidi_locus_selection.py         RED  3 failed,  2 passed  ->  GREEN  5 passed

full unit suite after the fix:  1205 passed, 1 skipped in 218.82s
flake8 (max-line-length=120) on every changed file:  clean
```

The 3 that passed in the first red run are the parts that were already correct, including the internally-consistent ledidi-encode/ledidi-decode round trip. That round trip is *why nobody noticed*: the module agreed with itself and disagreed only with gReLU. A test suite confined to one module could never have caught this.

**One fixture failed the discipline and I fixed it before trusting the result.** The `decima_predict` guard test first went red on `AttributeError: 'numpy.ndarray' object has no attribute 'values'` — my fake returned a bare ndarray, so it failed on the fixture rather than on the NaN. Corrected to a real pandas frame, after which the red is `DID NOT RAISE ValueError` plus the genuine `RuntimeWarning: Mean of empty slice` from production code. The locus suite also carries two tests that guard the *premise* rather than the fix (that `MHB_default` is chr4:29480218, and that the registry default is a different locus), so it cannot pass by the two coinciding.

The four bug-documenting probes in `test_ledidi_encoding_probes.py` are superseded by the inverted `test_ledidi_encoding.py` and will fail against fixed code by design. That file should be deleted when the fix merges; its content is preserved in section 3.

### 7c. A pre-registered criterion measured on a non-representative input

The transferable lesson from this audit, and it is about my own protocol rather than anyone else's.

I pre-registered a numeric threshold for the `train()` effect and measured the control on the seed42 **start** sequence, because it is the shared reference point every arm begins from. T and B both inflated ~95% there, the inflation cancelled in a difference of logs, d came out at 0.0014, and I concluded NEGLIGIBLE and reported that FSP-STE 0.5352 and Gumbel 0.0600 stood.

They did not. On the optimizer *outputs* the cancellation does not hold, because it is regime-dependent: for FSP-STE T barely moved while B fell 35%, so log_gap shifted 0.326 — 16.3x my own threshold.

Pre-registration protects against moving the goalposts after seeing the result. **It does nothing about measuring the control on the wrong input.** A criterion is only as good as the representativeness of what it was measured on, and "the shared starting point" is not the same as "an input in the same regime as the thing being judged". The check passed for the wrong reason, which is the exact failure class this audit exists to document.

What caught it was a guard I had written into the re-measurement script for a different purpose: print a warning rather than silently update if a log_gap moves at or beyond 0.02. It fired. Cheap defensive output beat my own reasoning, which is the argument for writing it.

### Three probes of mine failed the discipline and I fixed them

**`test_sa_uphill_acceptance_rate_falls_as_temperature_drops` stayed green when I pinned temperature constant.** The original compared early against late acceptance over all worse-offered steps. `delta` itself drifts as the walk climbs, so the trend was not evidence about temperature; it passed by luck. Fixed by conditioning on a narrow delta band, which holds the offered penalty equivalent and isolates T.

**`test_ledidi_decode_table_disagrees_with_grelu` compared two literals.** It restated `["A","T","C","G"]` in the test instead of reading it from the module, so no mutation could reach it. Fixed by recovering the order from `_sequence_to_onehot` behaviour.

**`test_ledidi_reports_simple_score_regardless_of_objective_mode` called `inspect.getsource`.** That re-reads the file from disk, so patching the loaded module could not falsify it — the same cwd-shadowed-harness failure this project has hit before. Fixed by extracting the predicate to take source text as an argument, plus a guard test that exercises it against known-good and known-bad text.

### Suite status

```
$ TEST_MODE=fast python -m pytest tests/unit/test_optimizer_mock_probes.py \
      tests/unit/test_ledidi_encoding_probes.py -q
.............................                                            [100%]
29 passed in 14.90s

$ TEST_MODE=fast python -m pytest tests/unit/test_fastseqprop.py \
      tests/unit/test_ledidi_log_gap.py tests/unit/test_optimizer_benchmark_harmonize.py \
      tests/unit/test_optimizer_dive_hparams.py tests/unit/test_si3_panel.py -q
56 passed, 4 warnings in 22.00s
```

New files: `tests/unit/test_optimizer_mock_probes.py`, `tests/unit/test_ledidi_encoding_probes.py`.

The mock oracle plants a hidden 48 bp sequence and returns the fraction of matching positions, so the optimum is one known sequence and the landscape is additive and separable. Two sanity probes confirm the plant is the optimum and that single-base steps toward it never lower the score. Failure to climb it is a property of the optimizer.

---

## 8. Which reported numbers I believe

**I believe these.**

- ISM 0.9894 at 60,000 oracle calls. The score is real and the sequence in the FASTA is the one that scored it.
- The budget ladder in `budget_scores.csv`. It is the honest experiment and it is internally consistent.
- SA 0.3771 as the output of a greedy best-of-32 hill climber at 8,000 calls.
- FSP-STE 0.5352 and Gumbel 0.0600 as numbers, with the caveat that both were produced through an oracle running in train mode with dropout active. I cannot bound that effect without a GPU run.

**I do not believe these.**

- **Ledidi −0.0174.** It is the score of a garbled sequence. There is no Ledidi result.
- **AdaLead 0.0414 as a statement about AdaLead.** It is a statement about a 240-call budget.
- **"ISM is ~55× slower than the runner-up"** (`analysis/mhb-optimizer-benchmark/README.md:21`). `harmonize.py:45-56` takes the score at the argmax row but the wall time over the whole run:

```
ISM wall_s reported by harmonize (whole 100 rounds) :  18273.2s
ISM time at the row its score was taken from       :  10048.6s
FSP-STE wall_s                                     :    329.9s
18273/330 = 55.4x   <- the published figure
10049/330 = 30.5x   <- same operating point
scores compared: ISM 0.9894 vs FSP-STE 0.5352
```

  ISM found its best at round 55 of 100 and then spent 8,224 s not improving. The ratio divides a round-55 score by a round-100 time, and the two methods are at different scores anyway. Every method has this overshoot: ISM 1.82×, FSP-STE 1.91×, Gumbel 1.72×, SA 1.39×, AdaLead 1.03×.

- **Any claim that ISM is the slowest method.** At a matched 60,000-call budget, ISM reaches its best fastest: 10,049 s against SA 13,735 s and AdaLead 14,802 s.

---

## 9. Does PR #235's figure survive?

**Mostly yes, and better than the number it replaced.** The SI-3 panel is careful where the README is not. `make_si3_panel.py:179` titles panel (a) "at each method's own default budget (not iso-compute — see panel b)", and panel (b) is titled "crossover — sa/adalead beat ism below ~20k calls". `README.md:67` already carries the warning with the correct ladder figures. Whoever built #235 caught the budget confound.

**Two things in it are now wrong.**

1. **The Ledidi bar and point must go.** `make_si3_panel.py:94` states as a result that "Ledidi never beat its own start sequence". That is a property of the decode bug, not of Ledidi. Replace the bar with an explicit "integration defective, no result" annotation, or fix and rerun.
2. **`README.md:21`'s "~55× slower"** needs restating at one operating point, and `README.md:23-25` attributes AdaLead's showing to the method rather than to its budget, which contradicts `README.md:67` four lines of the same file later.

The figure's structure survives. Its six-method framing does not, because one of the six produced no measurement.

---

## 10. Ranked fix list

### Must fix before the preprint, because a published claim is wrong

| # | Fix | File | Cost | Why it blocks |
|---|---|---|---|---|
| 1 | Remove the Ledidi arm from SI-3 and from `final_scores.csv`, `final_sequences.fasta`, and the README table. Label it "integration defective". | `analysis/mhb-optimizer-benchmark/*`, PR #235 | 1 h | The preprint would otherwise report a decode bug as a method result, and ship a corrupted sequence in a public artifact. |
| 2 | Restate the AdaLead headline at matched budget, or drop the default-budget table in favour of the ladder. | `README.md:19-25` | 1 h | 0.041 vs 0.888 for the same method. The current text says the method is weak; the repo's own data says the budget was. |
| 3 | Recompute the speed claim at one operating point and say which. | `harmonize.py:45-56`, `README.md:21` | 2 h | "55× slower" mixes a round-55 score with a round-100 time. |
| 4 | Stop calling the SA arm simulated annealing, or rerun it with `proposals_per_step=1`. | `README.md`, SI-3 caption | 1 h relabel / 1 GPU run | Temperature moves the shipped result by 0.039 across a 100,000-fold sweep. |

### Correctness fixes — items 5-8 and 11 are DONE on `fix/ledidi-encoding`

| # | Fix | File:line | Status |
|---|---|---|---|
| 5 | Correct the Ledidi base tables. **Done differently and better:** the order is now *derived* from `grelu.sequence.format.STANDARD_BASES` instead of a corrected literal, which removes the failure class rather than one instance. | `ledidi_tools.py:123, :149` | **DONE** `a1abafc` |
| 6 | ~~Restore the `if insertion_site is not None` guard.~~ **Deliberately not done.** Restoring it would move every caller's scaffold back to chr4, a ~10x shift in absolute T, invalidating committed figures. Instead: `ledidi_edit` takes an explicit `insertion_site`, the harness pins `MHB_default`, and the false docstring is corrected with a `DeprecationWarning`. | `decima_tools.py:100-127`, `ledidi_tools.py`, `run_optimizer.py` | **DONE** `72169ef`, `16f2d14` |
| 7 | Replace the inert `initial_weights` lock with a per-base lock. | `ledidi_tools.py:396-399` | **DONE** `a1abafc` |
| 8 | Build the Ledidi wrapper mask over element plus cargo, cross-checked against `assemble_scaffolded_window`. | `ledidi_tools.py:316` | **DONE** `a1abafc` |
| 9 | Keep the oracle in `eval()` for **both** gradient optimizers. Done for Ledidi; **`zebrafish_decima_tools.py:2141` (FastSeqProp) is untouched** and still calls `train()`. | `zebrafish_decima_tools.py:2141` | **OPEN**, 1 h |
| 10 | Make `_build_gradient_input` scaffold-aware, or raise when `minimal_promoter_seq` is non-empty. | `zebrafish_decima_tools.py:1919`, note at `:148` | **OPEN**, 2 h |
| 11 | Report Ledidi's start and final score under the active `objective_mode`, sharing `_compute_objective`'s definition. | `ledidi_tools.py:284, :507` | **DONE** `a1abafc` |
| 12 | Assert the task-index invariant where `filter_celltypes` returns. | `zebrafish_decima_tools.py:425-432` | **OPEN**, 20 min |
| 12b | Raise instead of returning NaN from `decima_predict` / `decima_filter_tasks` on an unresolvable pair. Normal priority: no published result is contaminated (0 `NaN` tokens in `run3/`). | `decima_tools.py:276, :330` | **DONE** `72169ef` |
| 12c | Collapse the three `log_gap` definitions onto one, starting with `decima_predict`'s log2-without-ε. Required before any cross-oracle comparison. | `decima_tools.py:293`, `crested_objectives.py:61` | **OPEN**, 1 d |

### Would improve results, not correctness issues

| # | Change | Cost |
|---|---|---|
| 13 | Add AdaLead's greedy rollout and the adaptive `(1−κ)·max` parent threshold. Expect AdaLead to improve at fixed budget. | 1 day + GPU |
| 14 | Average several Gumbel samples per step by wiring the `batch_size` argument. | 4 h + GPU |
| 15 | Stop annealing the FastSeqProp temperature; rely on logit normalisation as the paper does. | 2 h + GPU |
| 16 | Delete `entropy_weight`, or document that it is inert under normalisation. | 15 min |
| 17 | Guard `log_gap` against `background_mean + eps <= 0`, which yields NaN and then wins `np.argmax`. Latent: no negative background appears in any committed trajectory (min B across all five methods is +0.024). | 30 min |

---

## 11. Oracles (Part A)

Reviewed second, and they are in better shape than the optimizers.

**Sound.** `grelu_tools.py` loads through `grelu.resources.load_model`, calls `eval()` (`:148`), validates sequence length against the registry's `seq_len` with an actionable error (`:244-248`), chunks prediction (`:508`), and uses gReLU's own encoders throughout, so no base-order risk. ISM there runs `grelu.design.evolve`, the library's implementation, not a hand-rolled copy. `mammalian_decima.py` calls `eval()` on load (`:212`) and restricts itself to human with an explicit error naming Borzoi as the mouse path (`:148-153`), which matches the repository's own record that Decima is human-only.

**The one systemic hazard.** `filter_celltypes` returns pandas index **labels** (`:425-432`) that `_compute_objective` consumes as numpy **positions** (`:1165-1166`). They agree only because `task_df` is built by `pd.DataFrame(data_params['tasks'])` and keeps a default RangeIndex aligned to model output order. Nothing checks that. If it ever breaks, the optimizer maximises the wrong cell types. The probe demonstrates the failure by shifting labels while leaving row order untouched. Fix 12 above.

I verified the invariant holds for the checkpoint in use: `data_params['tasks']` is a dict, so `pd.DataFrame` gives a RangeIndex 0..303, and the sibling `data_out_*.h5ad` `obs` is row-for-row identical in order (304/304 on a `(label, timepoint)` key).

### The checkpoint's real head list

Read from `ckpt['hyper_parameters']['data_params']['tasks']`, the object `_load_model` turns into `task_df`, so it is ground truth for head indexing rather than a doc or a prompt string.

```
304 heads. 10 timepoints: 10hpf 12hpf 14hpf 16hpf 19hpf 24hpf 2dpf 3dpf 5dpf 10dpf
154 levels of zebrafish_anatomy_ontology_class_fine. tissue and organ: 1 level each.
heads per timepoint: 12 / 23 / 25 / 25 / 27 / 32 / 41 / 36 / 38 / 45
304 distinct (label, timepoint) pairs, 0 duplicates
```

Three consequences. **`18hpf` does not exist.** The panel is **sparse at 19.7% occupancy**, so "304 = 154 x 10" is arithmetically false. And **16 hpf carries 25 heads**, against `prompts.py:870` telling the agent there are 304 per timepoint.

**This is the Zebrahub checkpoint, not DanioCell**, despite CLAUDE.md labelling the path "DanioDecima Model Checkpoint". It exposes the V2 schema (`zebrafish_anatomy_ontology_class_fine` + `timepoint`) that `filter_celltypes` keys on; DanioCell uses `identity.super` + `stage.group`. The two head spaces demonstrably differ, so these counts do not transfer. `compbio-v1` since established that the CRE-DesignBench run used Zebrahub exclusively (86 path references against 0 to DanioCell), so 304/154/25 are the correct denominators there.

### Three functions named `log_gap`, disagreeing by 4.07x

The most consequential Part A finding, because a cross-oracle claim rests on it.

| Where | Formula | Returns |
|---|---|---|
| `zebrafish_decima_tools.py:1169` `_compute_objective` | `ln(T+0.1) − ln(B+0.1)`, natural log, ε=**0.1** | a score |
| `decima_tools.py:293` inside `decima_predict` | `log2(max(T,1e-8)/max(B,1e-8))`, **log2, no ε** | a score |
| `crested_objectives.py:61` (worktree `agenticCRE-crested`) | `ln(clip(T,0)+1e-6) − ln(clip(B,0)+1e-6)`, ε=**1e-6** | an **argmax index** |

On the T/B from the one committed cross-oracle run:

```
T=0.056365  B=0.053535
_compute_objective  = 0.018261
decima_predict      = 0.074304
crested_objectives  = 0.051502      spread max/min = 4.07x
```

At real-reporter scale (T=1.1228, B=0.3697): 0.9568 / 1.6027 / 1.1109.

**CREsted objective parity is not wired**, and ε is the shallower half of it. CREsted's `log_gap` returns `int(np.argmax(...))` — an `EnhancerOptimizer` selector that picks the winning mutant for one evolution round. There is no CREsted log_gap *value* in existence to place beside a Decima one. A matched cross-oracle rerun therefore needs one shared scorer over both oracles' outputs at one stated ε, with CREsted's selector kept for driving evolution and never reported as a score. That is real work, not a configuration change, and the v1 plan's claim that parity "is already wired" is false.

`decima_predict`'s log2-without-ε version is a separate live trap: it is agent-facing, so an agent reading its `log_gap` field gets roughly 4x the optimizer's own value for the same sequence.

### Unguarded callers, and what they did not contaminate

`filter_celltypes` matches by exact equality and every optimizer guards `len(target_tasks) == 0` and raises. Two callers did not:

```
decima_tools.py:276  decima_predict        no guard
decima_tools.py:330  decima_filter_tasks   no guard
```

`decima_predict` then computed `np.mean(predictions[empty])`, which numpy makes silent: `nan` with only a RuntimeWarning, and `np.argmax([nan, 0.5, 0.2]) == 0`, so a NaN wins any downstream selection. Since an absent `(celltype, timepoint)` pair is ordinary on a 19.7%-occupied panel, and `decima_predict` is agent-facing, this deserved a hard error. Fixed on the branch.

**It did not contaminate the published benchmark.** `compbio-v1` grepped all of `results/cre-designbench/run3/` for the bare token `NaN` — Python's serialisation of float NaN — and found **0 files**. So this is a forward risk at normal priority, not a data-integrity incident. Their trap worth repeating: a case-insensitive `nan` grep hits 10 files on the substrings of "dominant" and "dominance" and looks alarming.

### The tables themselves are honest

I applied a fabricated-constant detector to the benchmark CSVs — the signature being a bit-identical float shared across *distinct* methods, which is how the polygraph contamination was caught elsewhere in this repo. `final_scores.csv`, `budget_scores.csv`, `budget_walltime.csv`, and `combined_trajectories.csv` show **no cross-method duplicates**. The three `benchmark_reused` ladder rungs match the headline table to within 1e-12, which is the documented reuse of the head-to-head runs as rungs. The CSVs record what was measured. The defect was upstream in the code.

**Not implicated but worth noting.** `coda_tools.py` uses A,T,G,C at `:62` and `:410` but A,C,G,T at `:473`. The first two feed random mutation choice and are order-insensitive. CODA is deprecated and quarantined, so this is a cleanup item.

**Cross-checkpoint comparison.** I found no code that averages or pools predictions across the DanioCell and Zebrahub checkpoints, which is the failure I looked for. The repository already records that the two agree only on the top three endogenous candidates and that log-gap signs flip on the rest. That constraint is documentation, not enforcement: nothing stops a caller from comparing numbers across checkpoints.

**CREsted** is gated behind `AGENTICCRE_ENABLE_CRESTED` and isolated in its own worktree. I did not audit it, on the grounds that nothing on main can reach it.

---

## 12. What I did not check

- **The size of the train-mode effect on FSP-STE 0.535 and Gumbel 0.060.** Now measured at 27.9% on Ledidi's path (section 6), but that conflates dropout with buffer drift and is a different forward path. One real Decima forward pass in each mode on the same input would settle it. Cheapest valuable GPU run available. Not requested.
- **Whether fixing Ledidi makes it competitive.** The rerun is specified and awaiting clearance, with success criteria pre-registered in the sbatch header and the message to the PI.
- **The Borzoi 524 kb flank synthesis path**, already recorded as not automatic.
- **Whether AdaLead with a rollout beats ISM at 60,000 calls.** Fix 13 would answer it.
- **The AdaLead / SA / Gumbel method-fidelity deep dive.** The mock-oracle harness and the mutation-verification pattern are committed, so this is extensible without rebuilding. Unstarted.

Two things I offered to check and then did not need to:

- **The DanioCell checkpoint's head list.** `compbio-v1` established that the CRE-DesignBench run referenced the Zebrahub checkpoint 86 times and DanioCell zero times, so the Zebrahub denominators are the correct ones for Figure 2a. A DanioCell read would matter only for the Figure 1 MHB-ceiling panel, whose 0.327745 comes from that checkpoint with 73 background tasks rather than 24. Not blocking.
- **Whether the missing `decima_predict` guard contaminated published results.** It did not: zero occurrences of the bare `NaN` token across `results/cre-designbench/run3/`.

Two GPU runs would settle the open questions. Neither is requested here, per the standing constraint that the user clears every GPU run personally.

| Run | Cost | What it decides |
|---|---|---|
| One Decima forward pass on one input, train mode vs eval mode | minutes, 1 GPU | whether FSP-STE 0.535 and Gumbel 0.060 need rerunning at all |
| Ledidi with fixes 5-8, seed42/MHB/log_gap, 1,000 iterations | ~7 min by the original timing | whether Ledidi has a real result worth a figure |
