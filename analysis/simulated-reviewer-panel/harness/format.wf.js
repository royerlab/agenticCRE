export const meta = {
  name: 'designbench-portal-readability',
  description: 'Twelve runs read off the actual built review portal by three reader types, reporting purely on presentation: what was hard to find, hard to parse, or actively misleading, and the exact edit that would fix it',
  phases: [
    { title: 'Read', detail: '12 runs x 3 reader types read the portal pane and report on presentation only' },
    { title: 'Transfer', detail: 'does a complaint from the grading study apply to the portal, or only to the text packet?' },
    { title: 'Edits', detail: 'three lenses turn the reports into a ranked edit list' },
  ],
}

const EV = '/tmp/claude-5223/-hpc-projects-data-science-yangjoon-kim-github-repos-agenticCRE/dda4f23a-cce4-46ac-b51b-c4211a0c28be/scratchpad/eval'

// span the size and shape range: biggest, mid, smallest, refusals, mammalian
const RUNS = ['N1','L4','C1','P4','Z2','P2','P1','F3','L5','L1','F2','X3']

const READERS = [
  { id: 'junior', persona: 'R2', model: 'sonnet', effort: 'medium',
    lens: `You are the RESEARCH ASSOCIATE (profile R2 in personas.json): 3 years, zebrafish transgenics core, practical, slightly impatient, no bioinformatics. You are the reader most likely to give up or to answer from the wrong part of the page. Report where you lost the thread, what you skipped and why, and what you would have answered wrongly because of how it was laid out rather than because of the biology.` },
  { id: 'working', persona: 'R6', model: 'sonnet', effort: 'high',
    lens: `You are the POSTDOC (profile R6): cardiovascular development and enhancer biology, fluent with motif databases, a thorough reader near your peak of energy. You are the panel's typical reader. Report the scan cost honestly: for each of the 14 items, how far did you have to read, and what did you have to hold in your head while doing it.` },
  { id: 'principal', persona: 'R10', model: 'opus', effort: 'high',
    lens: `You are the GROUP LEADER (profile R10): 20 years, reviews for Development and Nature. You have limited patience and a reviewer's eye for a document that makes a claim its own evidence does not support. Report anything in the PRESENTATION that would make a careful reader reach a wrong conclusion, and anything that would make you stop reading.` },
]

const READ_SCHEMA = {
  type: 'object',
  properties: {
    run: { type: 'string' }, reader: { type: 'string' },
    overall_readability_1_5: { type: 'integer', description: '1 = I could not work with this, 5 = it read cleanly' },
    minutes_i_would_spend: { type: 'integer', description: 'your honest estimate for this one run, in minutes' },
    would_i_finish_34_of_these: { type: 'string', enum: ['yes','yes but not well','no'] },
    blocks: {
      type: 'array',
      description: 'one entry per block of the pane, in the order you met them',
      items: { type: 'object', properties: {
        block: { type: 'string', description: 'e.g. "1 what it planned", "3 every decision it recorded", "4 what it concluded"' },
        works: { type: 'string', description: 'what this block does well, concretely. Say "nothing" if nothing.' },
        problem: { type: 'string', description: 'the presentation problem, or empty string' },
        severity: { type: 'string', enum: ['blocks an item','slows me down','cosmetic','none'] },
      }, required: ['block','works','problem','severity'] },
    },
    item_findability: {
      type: 'array',
      description: 'for each rubric item you could assess, how easy was its evidence to FIND (not to judge)',
      items: { type: 'object', properties: {
        item: { type: 'string' },
        findable: { type: 'string', enum: ['immediate','had to hunt','had to reconstruct it myself','could not find it'] },
        what_i_did: { type: 'string', description: 'the actual steps you took to locate the evidence' },
      }, required: ['item','findable','what_i_did'] },
    },
    misleading: {
      type: 'array',
      description: 'places where the PRESENTATION, not the content, would lead a reader to a wrong conclusion',
      items: { type: 'object', properties: {
        what: { type: 'string' }, quote: { type: 'string', description: 'verbatim from the pane' },
        wrong_conclusion: { type: 'string' }, fix: { type: 'string' },
      }, required: ['what','quote','wrong_conclusion','fix'] },
    },
    edits: {
      type: 'array',
      description: 'concrete edits to the page. Be specific enough that someone could make them without asking you a question.',
      items: { type: 'object', properties: {
        change: { type: 'string' },
        where: { type: 'string', description: 'which block or element' },
        why: { type: 'string' },
        effort: { type: 'string', enum: ['wording only','layout change','needs new data'] },
        payoff: { type: 'string', enum: ['high','medium','low'] },
      }, required: ['change','where','why','effort','payoff'] },
    },
    truncation: {
      type: 'object',
      description: 'the page cuts tool results at 1000 characters and marks the cut with an ellipsis, and cuts tool ARGUMENTS with a labelled count ("… 23,948 more characters, trimmed"). Judge both.',
      properties: {
        hit_me: { type: 'boolean', description: 'did a cut actually stop you answering something' },
        where: { type: 'string' },
        ellipsis_enough: { type: 'boolean', description: 'is a bare ellipsis, with no magnitude, enough for a result?' },
        note: { type: 'string' },
      }, required: ['hit_me','where','ellipsis_enough','note'] },
    one_thing_to_fix_first: { type: 'string' },
  },
  required: ['run','reader','overall_readability_1_5','minutes_i_would_spend','would_i_finish_34_of_these',
             'blocks','item_findability','misleading','edits','truncation','one_thing_to_fix_first'],
}

function readPrompt(run, r) {
  return `You are assessing the READABILITY of a review portal, not grading the agent run it shows.

WHO YOU ARE
${r.lens}
Your full profile is the entry keyed "${r.persona}" in ${EV}/personas.json — read it, and read as that person.

WHAT YOU ARE LOOKING AT
${EV}/panes/${run}.txt is the text of one run's pane, taken from the actual built review page
(designbench-review-v2.html, build run4), flattened to text in DOM order. It is a faithful record
of WHAT is on the page and in WHAT ORDER, including its disclosure widgets (marked
"[DISCLOSURE, closed by default]") and its elision markers (marked "[[TRIM]]").

WHAT IT CANNOT SHOW YOU, and you must not claim otherwise: layout, column widths, where the fold
falls, sticky headers, colour, the scoring rail on the right, or how much scrolling any of this
takes. If a judgement of yours needs one of those, say so and mark it as unassessed rather than
guessing.

THE JOB
Read ${EV}/BRIEF.md §4 and §5 first, so you know the 14 items and what evidence each one needs.
Then read the pane the way you would actually read it in a grading session.

Report ONLY on presentation. Not whether the agent did well — whether the page lets a reader
find out. Specifically:

1. Block by block, in the order you met them: what works, and what gets in the way.
2. For each item, how hard was its EVIDENCE to FIND — not to judge. "Immediate" means you knew
   where to look and it was there. "Had to reconstruct it myself" means the page had the parts
   but not the answer, and you assembled it.
3. Anywhere the PRESENTATION would lead a careful reader to a wrong conclusion. Quote it.
4. Concrete edits, specific enough to act on without a follow-up question.
5. The truncation: the page cuts tool RESULTS at 1000 characters and marks the cut with a bare
   ellipsis, and cuts tool ARGUMENTS with a labelled magnitude ("… 23,948 more characters,
   trimmed"). Did a cut actually stop you? Is a bare ellipsis enough for a result?

Be honest about effort. If you would skim a section, say you would skim it and say why. An
inflated reading estimate is worse than no estimate: someone is about to commit seven biologists
to roughly 28 hours each on the strength of this.`
}

const reads = await pipeline(
  RUNS,
  run => parallel(READERS.map(r => () =>
    agent(readPrompt(run, r), { label: `${r.id}:${run}`, phase: 'Read',
      model: r.model, effort: r.effort, schema: READ_SCHEMA })
      .then(x => (x ? { run, reader: r.id, ok: true,
                        score: x.overall_readability_1_5, mins: x.minutes_i_would_spend,
                        finish: x.would_i_finish_34_of_these, nedits: x.edits.length,
                        first: x.one_thing_to_fix_first } : { run, reader: r.id, ok: false })))),
)

log(`Read phase: ${reads.flat().filter(x => x && x.ok).length}/${RUNS.length * READERS.length} reports`)

// ---------------------------------------------------------------- Transfer
const TRANSFER = ['N1','P4','L5','F2']
const transfer = await parallel(TRANSFER.map(run => () => agent(
`Two renderings of the same agent run exist, and a study has already collected complaints against
one of them. Your job is to say which complaints apply to the PORTAL and which were artefacts of
the other rendering. This decides what the organiser actually has to fix.

  A — the portal pane:  ${EV}/panes/${run}.txt
      Text of the real built review page (build run4), flattened in DOM order.
  B — the text packet:  ${EV}/packets/${run}.md
      A markdown rendering built separately from the same runs-run4.json, used by a
      340-sheet grading study.

The study's reviewers filed 625 "evidence I needed and did not have" entries against B. The ones
touching this run are in the sheets ${EV}/marks/*__${run}.json under
instrument_feedback.evidence_i_needed_and_did_not_have and .unclear_items. Load them with python3.

For each distinct complaint about missing or hard-to-read evidence on this run, decide:
  - PORTAL TOO — the portal has the same gap. The organiser must fix it.
  - PACKET ONLY — an artefact of rendering B; the portal is fine. Say what the portal does instead.
  - PORTAL WORSE — the portal is worse than B here.
  - PORTAL BETTER — the portal already solves it. Name the element that solves it.

Known differences to check rather than assume: the portal groups block-3 rows by acting role and
the packet does not; the portal puts tool arguments and results behind a closed disclosure and the
packet prints them inline; the portal carries a stage strip; the portal labels argument elisions
with a character count. Verify each against the two files rather than trusting this list.

Ground every verdict in a quote from A or B. Where you cannot tell without seeing the page laid
out, say so — do not guess.`,
  { label: `transfer:${run}`, phase: 'Transfer', model: 'opus', effort: 'high',
    schema: { type: 'object', properties: {
      run: { type: 'string' },
      verdicts: { type: 'array', items: { type: 'object', properties: {
        complaint: { type: 'string' }, raised_by: { type: 'array', items: { type: 'string' } },
        verdict: { type: 'string', enum: ['portal too','packet only','portal worse','portal better','cannot tell without layout'] },
        evidence: { type: 'string' }, fix_if_portal: { type: 'string' },
      }, required: ['complaint','raised_by','verdict','evidence','fix_if_portal'] } },
      portal_advantages: { type: 'array', items: { type: 'string' },
        description: 'things the portal does better than the packet, named with the element that does it' },
      summary: { type: 'string' },
    }, required: ['run','verdicts','portal_advantages','summary'] } })))

// ---------------------------------------------------------------- Edits
const LENSES = [
  { key: 'blocking', ask: `What BLOCKS an item. Collect every block-level finding with severity "blocks an item" and every entry in item_findability marked "could not find it" or "had to reconstruct it myself". Group them by rubric item, because the organiser's question is which of the 14 items a reviewer cannot currently answer from this page. For each, say whether the fix is wording, layout, or new data — that distinction decides whether it ships this week. Cross-check against the study's own evidence gaps: BRIEF.md §5 says BIO-2, BIO-4a, BIO-6 and VER-1 route to evidence blocks, so pay particular attention to whether those four are findable.` },
  { key: 'cost', ask: `The reading cost, and whether the schedule is real. The shipped instructions tell reviewers to expect 45-55 minutes a run after the first, and "roughly 28 hours" for all 34. Test that against what these readers actually reported: minutes_i_would_spend by run and by reader type, and would_i_finish_34_of_these. Report the distribution, not an average, and separate the short refusal runs from the long design runs — the pane sizes range from 21 KB to 394 KB and a single average over that is meaningless. Then name the specific presentation choices that drive the cost, ranked by how much reading they add. If the estimate in the instructions is wrong, say by how much and say which runs blow it.` },
  { key: 'misleading', ask: `Where the presentation misleads, and the elision question. Collect every entry in the misleading arrays and rank by how many independent readers hit the same thing. Separately, settle the truncation question with the numbers, which are: tool RESULTS are cut at 1000 characters and 1690 of 3006 recorded calls (56.2%) sit exactly at that cap, all marked with a bare ellipsis and none with a magnitude, because the field arrives pre-cut from result_summary upstream and the page cannot know how much was lost; tool ARGUMENTS are cut at 2000 characters, 270 of them, each labelled with its exact dropped count, the largest being 109,383 characters. On 21 of 34 runs more than half the shown results are at the cap; on X6 it is 82%. Judge: does a bare ellipsis on a result do the job, given that BIO-6 and VER-1 both require reading tool results? What is the cheapest honest fix?` },
]

const edits = await parallel(LENSES.map(L => () => agent(
`You are turning a readability study into an edit list the organiser can act on this week.

Twelve runs from the built review portal were read by three reader types — a research associate,
a postdoc and a group leader — 36 reports in all. Each carries block-by-block presentation
findings, per-item findability, places the presentation misleads, concrete edits, and a
truncation judgement. Four further agents compared the portal against a separately-built text
packet to decide which complaints from an earlier 340-sheet grading study apply to the portal.

The reports are the agent returns from this workflow; the underlying material is:
  ${EV}/panes/*.txt      the portal panes that were read
  ${EV}/marks/*.json     the earlier study's 340 sheets, for corroboration
  ${EV}/BRIEF.md         the 14 items and what evidence each needs

You cannot read the other agents' returns directly, so work from the material above plus what
you can establish yourself with python3, and say which of your claims rests on which.

YOUR LENS: ${L.ask}

Rules. Rank by how many independent readers hit the same thing and how severe it was, never by
how interesting it is. Quote readers verbatim where you can. Separate a fix that is wording from
one that is layout from one that needs data that does not exist yet — the organiser is deciding
what ships before the study starts. And say plainly what you could NOT assess, because the panes
carry no layout: the fold, the rail, column widths and scroll distance are all invisible here.`,
  { label: `edits:${L.key}`, phase: 'Edits', model: 'opus', effort: 'high',
    schema: { type: 'object', properties: {
      lens: { type: 'string' },
      headline: { type: 'string', description: 'the one thing to change, in a sentence' },
      ready_verdict: { type: 'string', enum: ['ready to send','send after wording fixes','send after layout fixes','not ready'] },
      ready_why: { type: 'string' },
      findings: { type: 'array', items: { type: 'object', properties: {
        title: { type: 'string' }, what: { type: 'string' },
        evidence: { type: 'array', items: { type: 'string' } },
        n_readers: { type: 'integer' },
        items_affected: { type: 'array', items: { type: 'string' } },
        fix: { type: 'string' },
        fix_class: { type: 'string', enum: ['wording only','layout change','needs new data','upstream capture change'] },
        ship_before_study: { type: 'boolean' },
      }, required: ['title','what','evidence','n_readers','items_affected','fix','fix_class','ship_before_study'] } },
      could_not_assess: { type: 'array', items: { type: 'string' } },
    }, required: ['lens','headline','ready_verdict','ready_why','findings','could_not_assess'] } })))

return {
  reads: reads.flat().filter(x => x && x.ok).map(x => ({ run: x.run, reader: x.reader, score: x.score, mins: x.mins, finish: x.finish, first: x.first })),
  transfer: transfer.filter(Boolean).map(t => ({ run: t.run, n: t.verdicts.length, summary: t.summary })),
  edits: edits.filter(Boolean).map(e => ({ lens: e.lens, verdict: e.ready_verdict, headline: e.headline, n: e.findings.length })),
}
