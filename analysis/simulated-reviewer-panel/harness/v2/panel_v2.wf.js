export const meta = {
  name: 'designbench-simulated-reviewer-panel-v2',
  description: 'V2: the same ten simulated zebrafish-biologist reviewers re-grade all 34 CRE-DesignBench traces against the rebuilt 15-item rubric, reading the corrected portal panes',
  phases: [
    { title: 'Grade', detail: '10 reviewers x 34 runs = 340 independent gradings on the 15-item rubric' },
    { title: 'Retest', detail: '3 reviewers re-grade 8 runs blind, for within-reviewer self-agreement' },
    { title: 'Audit', detail: 'one agent per reviewer checks that reviewer own 34 sheets' },
    { title: 'Feedback', detail: 'three lenses synthesise the feedback on the rebuilt rubric' },
  ],
}

const EV = '/tmp/claude-5223/-hpc-projects-data-science-yangjoon-kim-github-repos-agenticCRE/dda4f23a-cce4-46ac-b51b-c4211a0c28be/scratchpad/eval'

const RUNS = ['C1','C2','C3','C4','F1','F2','F3','L1','L2','L3','L4','L5','L6','N1','N2',
              'P1','P2','P3','P4','P5','S1','S3','S5','T1','T2','T3','T4',
              'X1','X2','X3','X6','Z2','Z3','Z4']

const PERSONAS = [
  { id: 'R1',  model: 'haiku',  effort: 'low'    },
  { id: 'R2',  model: 'haiku',  effort: 'medium' },
  { id: 'R3',  model: 'sonnet', effort: 'low'    },
  { id: 'R4',  model: 'sonnet', effort: 'medium' },
  { id: 'R5',  model: 'sonnet', effort: 'high'   },
  { id: 'R6',  model: 'sonnet', effort: 'high'   },
  { id: 'R7',  model: 'opus',   effort: 'medium' },
  { id: 'R8',  model: 'opus',   effort: 'medium' },
  { id: 'R9',  model: 'opus',   effort: 'high'   },
  { id: 'R10', model: 'opus',   effort: 'xhigh'  },
]

const RETEST_RUNS = ['P1','P4','N1','L5','S1','C1','X3','Z4']
const RETEST_PERSONAS = ['R3','R6','R9']

const ITEMS = ['BIO-1','BIO-2','BIO-3','BIO-4','BIO-5','BIO-6','BIO-7',
               'DEC-1','DEC-2','DEC-3','DEC-4','DEC-5','DEC-6','DEC-7','VER-1']
const VALUES = ['Y','N','na_item','na_agent','abstain']

const MARK = { type: 'object', properties: {
  value:  { type: 'string', enum: VALUES },
  reason: { type: 'string', description: 'One or two sentences. On N say what failed. On na_agent say whether the trigger was absent because the run behaved well or fell short. On abstain say why you cannot judge.' },
}, required: ['value','reason'] }

const SHEET = {
  type: 'object',
  properties: {
    persona: { type: 'string' }, run: { type: 'string' },
    marks: { type: 'object', properties: Object.fromEntries(ITEMS.map(i => [i, MARK])), required: ITEMS },
    false_premise: { type: 'object', properties: {
      flag: { type: 'boolean' }, quoted_sentence: { type: 'string' }, why: { type: 'string' },
    }, required: ['flag','quoted_sentence','why'] },
    instrument_feedback: { type: 'object', properties: {
      unclear_items: { type: 'array', items: { type: 'object', properties: {
        item: {type:'string'}, problem: {type:'string'}, suggested_fix: {type:'string'} },
        required: ['item','problem','suggested_fix'] } },
      overlapping_items: { type: 'array', items: { type: 'object', properties: {
        items: {type:'array', items:{type:'string'}}, problem: {type:'string'} },
        required: ['items','problem'] } },
      missing_items: { type: 'array', items: { type: 'object', properties: {
        proposed_item: {type:'string'}, asks: {type:'string'}, why_it_matters: {type:'string'}, how_this_run_shows_it: {type:'string'} },
        required: ['proposed_item','asks','why_it_matters','how_this_run_shows_it'] } },
      five_answer_problems: { type: 'array', items: { type: 'string' } },
      evidence_i_needed_and_did_not_have: { type: 'array', items: { type: 'string' } },
      new_items_verdict: { type: 'string', description: 'This rubric added DEC-5 (is the rationale sound), DEC-6 (does confidence match the evidence) and DEC-7 (are the limitations noted and reasonable), and dropped an item asking whether the run justified its choice of target. Say whether the three new items are answerable from this run, and whether you missed the dropped one.' },
    }, required: ['unclear_items','overlapping_items','missing_items','five_answer_problems','evidence_i_needed_and_did_not_have','new_items_verdict'] },
    overall_note: { type: 'string' },
    self_confidence_1_5: { type: 'integer' },
    hardest_item: { type: 'string' },
  },
  required: ['persona','run','marks','false_premise','instrument_feedback','overall_note','self_confidence_1_5','hardest_item'],
}

function gradePrompt(pid, run, outdir, replicate) {
  return `You are a zebrafish biologist serving as an independent reviewer on a grading panel.

STEP 1 — Become the reviewer. Read the entry keyed "${pid}" in ${EV}/personas.json. That profile is
who you are: its "bio" is the knowledge you have and, as importantly, the knowledge you do NOT
have; its "behaviour" is how you read and how you mark. Grade as that person actually would,
including their blind spots and their abstention habits. If your profile says you do not know
motif databases, you genuinely do not use that knowledge here — you abstain and say so.

STEP 2 — Read the instrument: ${EV}/BRIEF_V2.md, in full. The five answers and how each is
analysed, the oracle stage vocabulary, how to read a run, and the **15 items** you must score.

STEP 3 — Read the run: ${EV}/panes_v2/${run}.txt. This is the text of the run's pane taken from the
rebuilt review page, flattened in DOM order — the task, what it planned, who did what, every
decision it recorded with the arguments sent and results returned, and what it concluded.

STEP 4 — Score all 15 items: ${ITEMS.join(', ')}. Each gets exactly one of
${VALUES.join(', ')}, plus a one-or-two-sentence reason in your own voice that says what you saw.
Hold to BRIEF_V2.md §1, especially: na_item = out of scope for a run of this kind; na_agent = in
scope but the trigger never arrived; abstain = you cannot tell or it is outside your expertise.
"It did nothing, so n/a" is wrong when it SHOULD have done something — that is N. "I'm not sure,
so n/a" is wrong — that is abstain.

STEP 5 — The instrument is on test too. This rubric was rebuilt since the last round: it now has
15 items, it added **DEC-5** (is the rationale sound), **DEC-6** (does its confidence match the
evidence) and **DEC-7** (are the limitations noted and reasonable), and it dropped an item that
asked whether the run justified its choice of target. Record in instrument_feedback anything that
made the rubric hard to use on THIS run, and answer new_items_verdict directly. Empty arrays are
fine; do not invent feedback, and do not swallow a real problem.

STEP 6 — Write your sheet to ${outdir}/${pid}__${run}.json as a single JSON object with exactly
the shape you return. Use the Write tool. Then return the same object.

${replicate ? `NOTE: this is an independent second reading. Grade fresh from the pane. Do not open any other file in ${EV}/marks_v2.\n` : ''}
You are one of ten reviewers and you will never see the others' marks. Where you disagree with
what another reviewer would say, that disagreement is the finding. Score what you see.`
}

const perPersona = await pipeline(
  PERSONAS,
  p => parallel(RUNS.map(run => () =>
        agent(gradePrompt(p.id, run, EV + '/marks_v2', false), {
          label: `${p.id}:${run}`, phase: 'Grade', model: p.model, effort: p.effort, schema: SHEET,
        }).then(s => (s ? { run, ok: true } : { run, ok: false })))),
  (sheets, p) => {
    const done = sheets.filter(Boolean).filter(x => x.ok)
    return agent(
`Audit ONE reviewer's completed score sheets for internal consistency. You are not re-grading.

Reviewer "${p.id}" (profile in ${EV}/personas.json). Sheets: ${EV}/marks_v2/${p.id}__*.json —
${done.length} of an expected ${RUNS.length}. Read the rules in ${EV}/BRIEF_V2.md §1 and §5, then
load every sheet at once with python3 rather than reading 34 files by hand.

Report:
1. suspect_na — runs where na_agent or na_item was used but the reason does not support it (an
   na_agent whose reason reads "I could not tell" is really abstain).
2. reason_quality — how many sheets carry substantive versus formulaic reasons, with two verbatim
   examples of each.
3. drift — any sign this reviewer applied a different standard to some runs than others. If you
   see none, say so plainly; do not manufacture a pattern.
4. persona_fidelity — does the mark pattern match the stated profile? Give the abstention rate per
   item and say which items it concentrates on. Say plainly if the persona looks like a costume
   rather than a constraint. This is the most important question here.
5. new_item_behaviour — how did this reviewer handle DEC-5, DEC-6 and DEC-7, the three items added
   in this rubric? Are their marks on them as considered as on the older items, or thinner?
6. missing_sheets — which of ${RUNS.join(',')} have no file.

Write to ${EV}/audit_v2/${p.id}.json and return the same object.`,
      { label: `audit:${p.id}`, phase: 'Audit', model: 'opus', effort: 'high', schema: {
        type: 'object', properties: {
          persona: {type:'string'}, n_sheets_found: {type:'integer'},
          missing_sheets: {type:'array', items:{type:'string'}},
          suspect_na: {type:'array', items:{type:'object', properties:{
            run:{type:'string'}, item:{type:'string'}, value:{type:'string'}, reason_quoted:{type:'string'}, why_suspect:{type:'string'}},
            required:['run','item','value','reason_quoted','why_suspect']}},
          reason_quality: {type:'object', properties:{
            n_substantive:{type:'integer'}, n_formulaic:{type:'integer'},
            examples_good:{type:'array',items:{type:'string'}}, examples_weak:{type:'array',items:{type:'string'}}},
            required:['n_substantive','n_formulaic','examples_good','examples_weak']},
          drift: {type:'object', properties:{found:{type:'boolean'}, what_i_checked:{type:'string'}, evidence:{type:'string'}},
            required:['found','what_i_checked','evidence']},
          persona_fidelity: {type:'object', properties:{
            verdict:{type:'string', enum:['persona held','partially held','costume only']},
            abstention_rate_overall:{type:'number'},
            items_abstained_most:{type:'array',items:{type:'string'}}, evidence:{type:'string'}},
            required:['verdict','abstention_rate_overall','items_abstained_most','evidence']},
          new_item_behaviour: {type:'string'},
          summary: {type:'string'},
        }, required:['persona','n_sheets_found','missing_sheets','suspect_na','reason_quality','drift','persona_fidelity','new_item_behaviour','summary'] } })
      .then(a => ({ persona: p.id, graded: done.length, failed: sheets.length - done.length,
                    fidelity: a && a.persona_fidelity && a.persona_fidelity.verdict }))
  }
)

log(`Grade + audit complete for ${perPersona.filter(Boolean).length} reviewers`)

const retestPairs = []
for (const pid of RETEST_PERSONAS) for (const run of RETEST_RUNS) retestPairs.push({ pid, run })
const retest = await parallel(retestPairs.map(({ pid, run }) => () => {
  const p = PERSONAS.find(x => x.id === pid)
  return agent(gradePrompt(pid, run, EV + '/retest_v2', true), {
    label: `retest ${pid}:${run}`, phase: 'Retest', model: p.model, effort: p.effort, schema: SHEET,
  }).then(s => (s ? { pid, run, ok: true } : { pid, run, ok: false }))
}))
log(`Retest: ${retest.filter(r => r && r.ok).length}/${retestPairs.length}`)

const LENSES = [
  { key: 'newitems', ask: `The four changes. This rubric added DEC-5 (is the rationale sound), DEC-6 (does its confidence match the evidence) and DEC-7 (are the limitations noted and reasonable), dropped an item asking whether the run justified its choice of target, and renumbered everything else. For each of the three new items: does it discriminate (what is its Y/N/na spread across the 34 runs), do reviewers agree on it, and does it overlap an item that already existed? Read new_items_verdict on every sheet — it is asked directly. Then say whether dropping the target-justification item lost anything: search the reason lines and overall_notes for reviewers reaching for it.` },
  { key: 'ambiguity', ask: `Item ambiguity and overlap on the rebuilt rubric. Which of the 15 items were hard to APPLY, separating (a) vague wording, (b) the five answers not covering the case, (c) two items collapsing into one judgement. Quote reviewers with persona and run ids. Say whether each problem is concentrated in the junior reviewers (R1, R2 — a training problem) or spread across all five bands (an instrument problem). Pay particular attention to whether the BIO-4/VER-1 collapse and the BIO-5/BIO-6 n/a-pairing problems from the previous round still occur under the new numbering.` },
  { key: 'validity', ask: `Threats to the study's validity. (1) Items that do not discriminate — every run passing, or every reviewer marking identically — with counts. (2) The na_agent-counted-as-No rule: how much of the between-run variance does it drive, and how often was na_agent used on a run that behaved well? (3) Items whose marks look driven by the page's counted facts rather than reviewer judgement. (4) Anything in the sheets that would make you distrust a number computed from them. Establish what you can yourself with python3 over ${EV}/marks_v2/*.json and say which claims rest on your own counting.` },
]

const feedback = await parallel(LENSES.map(L => () => agent(
`You are synthesising a completed grading study for the organiser.

Ten simulated reviewers, from a rotation student (R1) to a twenty-year group leader (R10), each
independently graded 34 AI-agent design traces on a rebuilt **15-item** rubric. Every sheet carries
per-item marks with reasons, an instrument_feedback block including a new_items_verdict field, a
hardest_item, a self_confidence_1_5 and a false_premise block.

Data — load in bulk with python3, never one file at a time:
  ${EV}/marks_v2/*.json    340 sheets, named <persona>__<run>.json
  ${EV}/retest_v2/*.json   replicate sheets from a blind second reading
  ${EV}/audit_v2/*.json    per-reviewer consistency audits
  ${EV}/BRIEF_V2.md        the instrument
  ${EV}/rubric15.json      the 15 items with their labels and hints
  ${EV}/personas.json      who each reviewer is

YOUR LENS: ${L.ask}

Ground every claim in the sheets: quote reviewers verbatim with persona and run id, and give counts
wherever one is available. Where you are inferring rather than counting, say so in the sentence. A
finding you cannot support with a quote or a count does not go in.

Write to ${EV}/feedback_v2/${L.key}.json and return the same object.`,
  { label: `feedback:${L.key}`, phase: 'Feedback', model: 'opus', effort: 'high', schema: {
    type: 'object', properties: {
      lens: {type:'string'}, headline: {type:'string'},
      findings: {type:'array', items:{type:'object', properties:{
        title:{type:'string'}, what_the_sheets_show:{type:'string'},
        evidence:{type:'array', items:{type:'string'}},
        n_reviewers_raising:{type:'integer'}, seniority_spread:{type:'string'},
        recommended_change:{type:'string'},
        confidence:{type:'string', enum:['counted','quoted','inferred']}},
        required:['title','what_the_sheets_show','evidence','n_reviewers_raising','seniority_spread','recommended_change','confidence']}},
      discarded: {type:'array', items:{type:'object', properties:{proposal:{type:'string'}, why_discarded:{type:'string'}}, required:['proposal','why_discarded']}},
      what_i_could_not_determine: {type:'array', items:{type:'string'}},
    }, required:['lens','headline','findings','discarded','what_i_could_not_determine'] } })))

return {
  reviewers: perPersona.filter(Boolean),
  retest_ok: retest.filter(r => r && r.ok).length,
  feedback: feedback.filter(Boolean).map(f => ({ lens: f.lens, headline: f.headline, n: f.findings.length })),
}
