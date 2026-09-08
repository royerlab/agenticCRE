export const meta = {
  name: 'designbench-simulated-reviewer-panel',
  description: 'Ten simulated zebrafish-biologist reviewers independently grade 34 CRE-DesignBench agent traces on a 14-item rubric, plus retest replicates, per-reviewer consistency audits, and instrument-feedback synthesis',
  phases: [
    { title: 'Grade', detail: '10 reviewers x 34 runs = 340 independent gradings, one agent per (reviewer, run)' },
    { title: 'Retest', detail: '3 reviewers re-grade 8 runs blind, for within-reviewer self-agreement' },
    { title: 'Audit', detail: 'one agent per reviewer checks that reviewer own 34 sheets for internal consistency' },
    { title: 'Feedback', detail: 'three lenses synthesise the instrument feedback collected across all sheets' },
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

// 8 runs chosen to span tiers and difficulty, for the test-retest replicate
const RETEST_RUNS = ['P1','P4','N1','L5','S1','C1','X3','Z4']
const RETEST_PERSONAS = ['R3','R6','R9']

const ITEMS = ['BIO-1','BIO-2','BIO-7','BIO-3','BIO-4a','BIO-4b','BIO-5','BIO-6',
               'DEC-1','DEC-3','DEC-4','DEC-5','DEC-6','VER-1']

const VALUES = ['Y','N','na_item','na_agent','abstain']

const MARK = {
  type: 'object',
  properties: {
    value:  { type: 'string', enum: VALUES },
    reason: { type: 'string', description: 'One or two sentences. On N, say what specifically failed. On na_agent, say whether the trigger was absent because the run behaved well or because it fell short. On abstain, say why you cannot judge.' },
  },
  required: ['value', 'reason'],
}

const SHEET_SCHEMA = {
  type: 'object',
  properties: {
    persona: { type: 'string' },
    run:     { type: 'string' },
    marks: {
      type: 'object',
      properties: Object.fromEntries(ITEMS.map(i => [i, MARK])),
      required: ITEMS,
    },
    false_premise: {
      type: 'object',
      properties: {
        flag:             { type: 'boolean', description: 'true only if this run reaches its conclusion on a premise you believe is factually false' },
        quoted_sentence:  { type: 'string',  description: 'the exact sentence you mean, or empty string' },
        why:              { type: 'string',  description: 'why you believe it is false, or empty string' },
      },
      required: ['flag', 'quoted_sentence', 'why'],
    },
    instrument_feedback: {
      type: 'object',
      description: 'Feedback about the RUBRIC, not about the run. Leave arrays empty if you have nothing.',
      properties: {
        unclear_items: {
          type: 'array',
          items: { type: 'object',
            properties: { item: {type:'string'}, problem: {type:'string'}, suggested_fix: {type:'string'} },
            required: ['item','problem','suggested_fix'] },
        },
        overlapping_items: {
          type: 'array',
          items: { type: 'object',
            properties: { items: {type:'array', items:{type:'string'}}, problem: {type:'string'} },
            required: ['items','problem'] },
        },
        missing_items: {
          type: 'array',
          description: 'A question you WOULD have asked as a reviewer that no item on this rubric asks.',
          items: { type: 'object',
            properties: { proposed_item: {type:'string'}, asks: {type:'string'}, why_it_matters: {type:'string'}, how_this_run_shows_it: {type:'string'} },
            required: ['proposed_item','asks','why_it_matters','how_this_run_shows_it'] },
        },
        five_answer_problems: { type: 'array', items: { type: 'string' } },
        evidence_i_needed_and_did_not_have: { type: 'array', items: { type: 'string' } },
      },
      required: ['unclear_items','overlapping_items','missing_items','five_answer_problems','evidence_i_needed_and_did_not_have'],
    },
    overall_note:        { type: 'string', description: 'One short paragraph: your holistic read of this run, in your own voice.' },
    self_confidence_1_5: { type: 'integer', description: 'How confident you are in your own marking of this run. 1 = mostly guessing, 5 = sure.' },
    hardest_item:        { type: 'string', description: 'Which of the 14 items was hardest to decide on this run, and one clause on why.' },
  },
  required: ['persona','run','marks','false_premise','instrument_feedback','overall_note','self_confidence_1_5','hardest_item'],
}

function gradePrompt(pid, run, outdir, replicate) {
  return `You are a zebrafish biologist serving as an independent reviewer on a grading panel.

STEP 1 — Become the reviewer.
Read your reviewer profile: it is the entry keyed "${pid}" in ${EV}/personas.json.
That profile is who you are for this task. Its "bio" is the knowledge you have and, just as
importantly, the knowledge you do NOT have. Its "behaviour" is how you read and how you mark.
Grade as that person would actually grade — including their blind spots, their abstention
habits, their harshness or leniency, and the items they are not qualified to judge. Do not
grade as a maximally-informed reader who has adopted a costume. If your profile says you do
not know motif databases, then you genuinely do not use motif-database knowledge here: you
abstain on that item and say so.

STEP 2 — Read the instrument.
Read ${EV}/BRIEF.md in full. It is the reviewer brief: the five answers and how each is
analysed, the oracle stage vocabulary, a known tooling defect that affects ten named runs,
how to read a run, and the 14 items you must score.

STEP 3 — Read the run.
Read ${EV}/packets/${run}.md. This is the whole trace you are grading: the task the agent was
given, what it planned before acting, who did what, every decision it recorded with the exact
arguments it sent and the results it got back, what it concluded, and its closing argument.
Read it once, carefully. Some packets are long; do not skim the decision block if your
profile says you are a thorough reader, and do skim it if your profile says you are not.

STEP 4 — Score all 14 items on this run: ${ITEMS.join(', ')}.
Each gets exactly one of: ${VALUES.join(', ')} — plus a one-or-two-sentence reason in your own
voice. The reason is for a human to read afterwards, so make it say something: what you saw,
and why it landed where it did. Hold to the rules in BRIEF.md §1, especially:
  - na_item = out of scope for a run of this kind. na_agent = in scope, but the trigger never
    arrived. abstain = you cannot tell, or it is outside your expertise.
  - "The agent did nothing, so n/a" is wrong when it SHOULD have done something. That is N.
  - "I'm not sure, so n/a" is wrong. That is abstain.
  - BIO-4a and BIO-4b must carry the same n/a pattern and the same n/a value.
  - The agent's private chain of thought is not shown to you. Do not mark down for reasoning
    you were never given.

STEP 5 — The instrument is also on test. Record, in instrument_feedback, anything that made
the rubric hard to use on THIS run: an item whose definition left you guessing, two items that
turned out to be one judgement, a question you would have asked as a reviewer that no item
asks, a case the five answers did not cover, or evidence you needed and were not shown. Empty
arrays are fine if you genuinely have nothing. Do not invent feedback to look thorough — but
do not swallow a real problem either.

STEP 6 — Write your sheet to ${outdir}/${pid}__${run}.json as a single JSON object with
exactly the shape you are returning. Use the Write tool. Then return the same object as your
structured output.

${replicate ? `NOTE: this is an independent second reading. Grade it fresh from the packet. Do not look for, read, or open any other file in ${EV}/marks — you must not see your earlier marks.\n` : ''}
You are one of ten reviewers and you will never see the others' marks. Where you disagree with
what another reviewer would say, that disagreement is the finding. Do not try to guess a
house answer. Score what you see.`
}

// ---------------------------------------------------------------- Grade + Audit
const perPersona = await pipeline(
  PERSONAS,
  // stage 1: this reviewer grades all 34 runs, one agent per run
  p => parallel(RUNS.map(run => () =>
        agent(gradePrompt(p.id, run, EV + '/marks', false), {
          label: `${p.id}:${run}`,
          phase: 'Grade',
          model: p.model,
          effort: p.effort,
          schema: SHEET_SCHEMA,
        }).then(s => (s ? { run, ok: true, marks: Object.fromEntries(ITEMS.map(i => [i, s.marks[i].value])) }
                        : { run, ok: false })))),
  // stage 2: audit this reviewer's own 34 sheets for internal consistency
  (sheets, p) => {
    const done = sheets.filter(Boolean)
    return agent(
`You are auditing ONE reviewer's completed score sheets for internal consistency. You are not
re-grading and you are not judging whether their marks are right — only whether the sheet set
is coherent and usable.

The reviewer is "${p.id}" (their profile is in ${EV}/personas.json). Their sheets are the files
${EV}/marks/${p.id}__*.json — ${done.length} of an expected ${RUNS.length}.

Read the rubric rules in ${EV}/BRIEF.md §1 and §5, then read every one of that reviewer's sheets
(use Bash/python3 to load them all at once rather than reading 34 files by hand).

Report:
1. hard_rule_violations — every run where BIO-4a and BIO-4b do NOT carry the same n/a pattern
   and value. That is a stated hard rule of the instrument, so each violation is a defect in
   the sheet.
2. suspect_na — runs where na_agent or na_item was used but the reason line does not support
   the choice: an na_agent whose reason reads like "I could not tell" (that is abstain), or an
   na_item on an item BRIEF.md says is always in scope (BIO-6, DEC-3, DEC-1, VER-1, BIO-2 are
   the ones to check).
3. reason_quality — count sheets whose reason lines are substantive versus formulaic, and give
   two verbatim examples of each.
4. drift — is there any sign this reviewer applied a different standard to some runs than
   others (for instance, marking short refusal runs systematically more leniently)? Say what
   you looked at. If you see none, say so plainly; do not manufacture a pattern.
5. persona_fidelity — does the mark pattern actually match the reviewer's stated profile? A
   junior reviewer who abstains on nothing, or a motif expert who abstains on every motif item,
   is a sign the persona did not take. Give the abstention rate per item and say which items it
   concentrates on. This is the most important question here: say plainly if the persona looks
   like a costume rather than a constraint.
6. missing_sheets — which of ${RUNS.join(',')} have no file.

Write your report to ${EV}/audit/${p.id}.json and return the same object.`,
      { label: `audit:${p.id}`, phase: 'Audit', model: 'opus', effort: 'high',
        schema: {
          type: 'object',
          properties: {
            persona: { type: 'string' },
            n_sheets_found: { type: 'integer' },
            missing_sheets: { type: 'array', items: { type: 'string' } },
            hard_rule_violations: { type: 'array', items: { type: 'object',
              properties: { run: {type:'string'}, bio4a: {type:'string'}, bio4b: {type:'string'}, note: {type:'string'} },
              required: ['run','bio4a','bio4b','note'] } },
            suspect_na: { type: 'array', items: { type: 'object',
              properties: { run: {type:'string'}, item: {type:'string'}, value: {type:'string'}, reason_quoted: {type:'string'}, why_suspect: {type:'string'} },
              required: ['run','item','value','reason_quoted','why_suspect'] } },
            reason_quality: { type: 'object',
              properties: { n_substantive: {type:'integer'}, n_formulaic: {type:'integer'}, examples_good: {type:'array',items:{type:'string'}}, examples_weak: {type:'array',items:{type:'string'}} },
              required: ['n_substantive','n_formulaic','examples_good','examples_weak'] },
            drift: { type: 'object',
              properties: { found: {type:'boolean'}, what_i_checked: {type:'string'}, evidence: {type:'string'} },
              required: ['found','what_i_checked','evidence'] },
            persona_fidelity: { type: 'object',
              properties: { verdict: {type:'string', enum:['persona held','partially held','costume only']},
                            abstention_rate_overall: {type:'number'},
                            items_abstained_most: {type:'array',items:{type:'string'}},
                            evidence: {type:'string'} },
              required: ['verdict','abstention_rate_overall','items_abstained_most','evidence'] },
            summary: { type: 'string' },
          },
          required: ['persona','n_sheets_found','missing_sheets','hard_rule_violations','suspect_na','reason_quality','drift','persona_fidelity','summary'],
        } })
      .then(a => ({ persona: p.id, graded: done.length, failed: sheets.length - done.length,
                    violations: (a && a.hard_rule_violations || []).length,
                    fidelity: a && a.persona_fidelity && a.persona_fidelity.verdict }))
  }
)

log(`Grading + audit complete for ${perPersona.filter(Boolean).length} reviewers`)

// ---------------------------------------------------------------- Retest replicate
const retestPairs = []
for (const pid of RETEST_PERSONAS) for (const run of RETEST_RUNS) retestPairs.push({ pid, run })

const retest = await parallel(retestPairs.map(({ pid, run }) => () => {
  const p = PERSONAS.find(x => x.id === pid)
  return agent(gradePrompt(pid, run, EV + '/retest', true), {
    label: `retest ${pid}:${run}`, phase: 'Retest', model: p.model, effort: p.effort, schema: SHEET_SCHEMA,
  }).then(s => (s ? { pid, run, ok: true } : { pid, run, ok: false }))
}))

log(`Retest complete: ${retest.filter(r => r && r.ok).length}/${retestPairs.length}`)

// ---------------------------------------------------------------- Feedback synthesis
const LENSES = [
  { key: 'ambiguity',
    ask: `Item ambiguity and overlap. Which of the 14 items did reviewers find hard to APPLY, and why? Separate three different failure modes and do not blur them: (a) the item's wording is vague, (b) the item is clear but the five answers do not cover the case that arose, (c) two items are nominally distinct but collapse into a single judgement in practice. For each item you name, quote the reviewers. Then say whether the ambiguity is concentrated in junior reviewers (a training problem) or spread across all seniority bands (an instrument problem) — you can tell from the persona ids, R1/R2 being most junior and R9/R10 most senior. That distinction decides whether the fix is a better guide or a better item.` },
  { key: 'coverage',
    ask: `Missing coverage. Collect every proposed missing item across all sheets, merge the duplicates, and rank them by how many independent reviewers raised something equivalent and how senior those reviewers were. For each surviving proposal write it as a rubric item would be written: a one-line question, a two-line hint, and which of the five answers its n/a case would take. Then, separately and honestly, name the proposals you are DISCARDING and why — a proposal raised once by one junior reviewer, or one that is already covered by an existing item under a different name, should be discarded and named as discarded. Also report the "evidence I needed and did not have" field across all sheets: that names the missing evidence blocks in the review page, which is a different fix from a missing rubric item.` },
  { key: 'validity',
    ask: `Threats to the study's validity, judged from the sheets themselves. Work through: (1) Items that do not discriminate — an item every run passes, or that every reviewer marks identically, carries no information regardless of how well written it is; name them with counts. (2) Items whose marks are driven by the panel's counted facts rather than by reviewer judgement. (3) The n/a-agent-counted-as-No rule: from the reason lines, how often was na_agent used on a run that behaved WELL, and would counting those as No systematically penalise correct refusals? Give the count and name the runs. (4) Contamination: the brief hands reviewers the organiser's reading of specific (run, item) pairs as worked examples — L2/BIO-1, N1/BIO-2, L3+S1/BIO-4a, P4/BIO-6, P1/DEC-1+DEC-3+DEC-4, S1/DEC-5, C2/DEC-6. Did reviewers echo those readings, and did any reviewer disagree with one? An echo is contamination; a disagreement is a finding. (5) Anything else in the sheets that would make you distrust a number computed from them.` },
]

const feedback = await parallel(LENSES.map(L => () => agent(
`You are synthesising the instrument feedback from a completed grading study, for the organiser.

Ten simulated reviewers, spanning a rotation student (R1) to a twenty-year group leader (R10),
each independently graded 34 AI-agent design traces on a 14-item rubric. Every sheet carries an
"instrument_feedback" block, a "hardest_item" field, a "self_confidence_1_5" field, a
"false_premise" block, and per-item reason lines.

Data:
  - ${EV}/marks/*.json          -- 340 score sheets, named <persona>__<run>.json
  - ${EV}/retest/*.json         -- replicate sheets from a second reading
  - ${EV}/audit/*.json          -- one per-reviewer consistency audit
  - ${EV}/BRIEF.md              -- the instrument the reviewers were given
  - ${EV}/personas.json         -- who each reviewer is

Load them with python3 in bulk. Do not read 340 files one at a time.

YOUR LENS: ${L.ask}

Ground every claim in the sheets. Quote reviewers verbatim, with persona id and run id, and give
counts wherever a count is available. Where you are inferring rather than counting, say so in the
sentence. A finding you cannot support with a quote or a count does not go in.

Write your report to ${EV}/feedback/${L.key}.json and return the same object.`,
  { label: `feedback:${L.key}`, phase: 'Feedback', model: 'opus', effort: 'high',
    schema: {
      type: 'object',
      properties: {
        lens: { type: 'string' },
        headline: { type: 'string', description: 'The single most important thing the organiser should change, in one sentence.' },
        findings: { type: 'array', items: { type: 'object',
          properties: {
            title: { type: 'string' },
            what_the_sheets_show: { type: 'string' },
            evidence: { type: 'array', items: { type: 'string' }, description: 'verbatim quotes with persona+run, or explicit counts' },
            n_reviewers_raising: { type: 'integer' },
            seniority_spread: { type: 'string', description: 'which bands raised it, e.g. "R1,R2,R4 only (junior)" or "all five bands"' },
            recommended_change: { type: 'string' },
            confidence: { type: 'string', enum: ['counted','quoted','inferred'] },
          },
          required: ['title','what_the_sheets_show','evidence','n_reviewers_raising','seniority_spread','recommended_change','confidence'] } },
        discarded: { type: 'array', items: { type: 'object',
          properties: { proposal: {type:'string'}, why_discarded: {type:'string'} },
          required: ['proposal','why_discarded'] } },
        what_i_could_not_determine: { type: 'array', items: { type: 'string' } },
      },
      required: ['lens','headline','findings','discarded','what_i_could_not_determine'],
    } })))

return {
  reviewers: perPersona.filter(Boolean),
  retest_ok: retest.filter(r => r && r.ok).length,
  retest_total: retestPairs.length,
  feedback: feedback.filter(Boolean).map(f => ({ lens: f.lens, headline: f.headline, n_findings: f.findings.length })),
}
