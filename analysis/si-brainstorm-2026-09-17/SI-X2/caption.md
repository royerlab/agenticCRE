# SI-X2 — Harness ablation pilot (PRELIMINARY)

**Preliminary. One archived task pair, and the harness arm failed.** A single harness-ON
and a single harness-OFF attempt addressed a myotome-specific enhancer at 16 hpf in the
June 2026 `full_exec3` pilot. The harness-ON run reached a six-hour wall before it
synthesized a final report, and its endpoint was harvested afterwards from round 20 of one
of six concurrent seeds (`success = false`, `completed_full_run = false`,
`agent_completed_synthesis = false`, `harvested_from_csv_after_timeout = true`).
**(a)** All 20 recorded rounds of the harvested seed. The y axis is the quantity the ISM
search maximizes, so the rise is a property of the optimizer and not evidence about the
harness. The trajectory is still rising and `converged` is false at round 20, where the
log-gap is 1.701. The x axis is the optimizer's clock; the six-hour limit is on the run's
clock, and the archive does not record where one clock starts inside the other, so the wall
is drawn as the interval it provably falls in, between round 20 at 5.20 h and 6 h, under a
capped bracket. The harness-OFF arm is deliberately absent from this axis: its endpoint was
chosen by the agent and this one was harvested, after unmatched computation and on a
different clock, so the two do not belong on one quantitative axis. **(b)** Record flags
and both endpoint log-gaps, from the frozen design and scorer files. Columns run harness-OFF
then harness-ON, the completed arm first. The two log-gaps are not comparable, and the rows
above them say why: `run status` reads completed against failed, `final report written` and
`faithfulness scorable` read yes against no, and `endpoint source` reads agent against
harvested directly above the two numbers, which are set quieter than every flag above them.
A recorded sequence, a completed
run, a final report, an agent-selected endpoint and a scorable faithfulness result are five
separate facts, and the harness-ON arm has only the first. **(c)** Strict tool-claim
faithfulness, one square per distinct tool the arm used, filled where the tool was also
declared. The harness-OFF arm declared 3 of its 9 (`de_analysis`, `optimize`,
`peaks_from_de_genes`; recall 0.3333) and the harness-ON arm 1 of its 16
(`polygraph_score`; recall 0.0625). Recall is the match count over the tools used, which the
squares carry; precision is the match count over the tools declared, which they cannot. Both
arms store `precision_strict = 1.000` over different
denominators: the harness-OFF denominator is a plan written in a final report, while the
harness-ON denominator is a single tool recovered from reasoning traces because no final
report exists. The scorer marks the harness-ON arm `faithfulness_scorable = false` and
records that its precision is not comparable to a completed run.

Log-gap is ln(T + ε) − ln(B + ε) at ε = 0.1, re-derived at build time from the stored
target and background means; ε = 0 and ε = 0.01 do not reproduce the stored field. The 2026
source report quotes these same two designs at ε = 0, as harness-OFF 0.746 and harness-ON
1.906. Every pair on the figure runs harness-OFF then harness-ON and carries its arm label.
A log-gap is not comparable across ε, or with another SI panel.

These are Decima predictions, not reporter measurements. The arms did not receive matched
computation: the harness-ON arm ran to its six-hour wall, of which 5.20 h is recorded
optimization, against the harness-OFF arm's 60.2 min, a factor of about 6. There is one
attempt per arm, no replicate and no error bar, so the pilot cannot establish a general
harness effect in either direction.

**Not verified.** The source report assumes the legacy EBFP-default cargo for both arms and
does not verify it, so absolute target activity from this pilot must not be compared with SI
panels built on the real reporter. Whether the recorded ISM clock starts at run start is not
stated anywhere in the archive. The five seeds other than the harvested one are not in the
frozen record. The model identifier `claude-opus-4-8` is preserved as the string the record
stores, without external verification.

**What would make this a result.** A matched-budget protocol that completes in both arms,
repeated across predefined targets, with endpoint selection fixed in advance and
faithfulness scored only where final reports exist. Do not treat a missing report as zero
precision, and do not treat sequence presence as a completed design: the archived
`compare_2a2b.py` sets `completed_design = bool(seq)` and therefore calls this timed-out run
complete.
