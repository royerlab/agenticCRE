export const meta = {
  name: 'designbench-portal-parseability',
  description: 'The ten study reviewers each read two portal panes, one inside their expertise and one outside it, and judge only one thing: can this be parsed, and could they do thirty-four of them',
  phases: [
    { title: 'Parse', detail: 'R1-R10 x 2 panes each: what did you misread, where did you re-read, could you do 34' },
    { title: 'Verdict', detail: 'two lenses: is it parseable, and what is the smallest edit set that makes it so' },
  ],
}

const EV = '/tmp/claude-5223/-hpc-projects-data-science-yangjoon-kim-github-repos-agenticCRE/dda4f23a-cce4-46ac-b51b-c4211a0c28be/scratchpad/eval'

// each reviewer gets one run inside their expertise and one outside it
const ASSIGN = [
  { p: 'R1',  model: 'haiku',  effort: 'low',    inn: 'P1', out: 'X2' },
  { p: 'R2',  model: 'haiku',  effort: 'medium', inn: 'P2', out: 'L2' },
  { p: 'R3',  model: 'sonnet', effort: 'low',    inn: 'C1', out: 'X1' },
  { p: 'R4',  model: 'sonnet', effort: 'medium', inn: 'C1', out: 'P4' },
  { p: 'R5',  model: 'sonnet', effort: 'high',   inn: 'P4', out: 'P5' },
  { p: 'R6',  model: 'sonnet', effort: 'high',   inn: 'C2', out: 'T4' },
  { p: 'R7',  model: 'opus',   effort: 'medium', inn: 'N1', out: 'Z2' },
  { p: 'R8',  model: 'opus',   effort: 'medium', inn: 'T1', out: 'L4' },
  { p: 'R9',  model: 'opus',   effort: 'high',   inn: 'S5', out: 'L3' },
  { p: 'R10', model: 'opus',   effort: 'xhigh',  inn: 'L4', out: 'F1' },
]

const S = {
  type: 'object',
  properties: {
    reviewer: { type: 'string' },
    per_run: {
      type: 'array',
      items: { type: 'object', properties: {
        run: { type: 'string' },
        in_my_expertise: { type: 'boolean' },
        parse_difficulty_1_5: { type: 'integer', description: '1 = I could not tell what I was looking at, 5 = I always knew where I was and what it was' },
        minutes: { type: 'integer' },
        what_i_misread_first_time: {
          type: 'array',
          description: 'Things you took to mean one thing on the first pass and something else on the second. This is the single most valuable field here — be exact, and quote.',
          items: { type: 'object', properties: {
            what: { type: 'string' }, quote: { type: 'string' },
            i_first_thought: { type: 'string' }, it_actually_is: { type: 'string' },
            would_a_tired_reviewer_catch_it: { type: 'boolean' },
          }, required: ['what','quote','i_first_thought','it_actually_is','would_a_tired_reviewer_catch_it'] },
        },
        where_i_had_to_reread: { type: 'array', items: { type: 'string' } },
        what_i_skipped: { type: 'array', items: { type: 'string' }, description: 'be honest — what did you skim or skip, and why' },
        block_by_block: {
          type: 'array',
          items: { type: 'object', properties: {
            heading_as_printed: { type: 'string' },
            content_i_actually_found_under_it: { type: 'string' },
            matches: { type: 'boolean' },
            parse: { type: 'string', enum: ['clear at a glance','clear after a beat','had to work at it','could not parse'] },
          }, required: ['heading_as_printed','content_i_actually_found_under_it','matches','parse'] },
        },
      }, required: ['run','in_my_expertise','parse_difficulty_1_5','minutes','what_i_misread_first_time',
                    'where_i_had_to_reread','what_i_skipped','block_by_block'] },
    },
    expertise_effect: { type: 'string', description: 'Was the out-of-expertise run harder to PARSE, or only harder to judge? These are different and the answer matters.' },
    could_i_do_34: { type: 'string', enum: ['yes','yes but the quality would drop','no'] },
    could_i_do_34_why: { type: 'string' },
    single_worst_parsing_problem: { type: 'string' },
    smallest_edit_that_would_help_me_most: { type: 'string' },
    anything_that_reads_well: { type: 'string', description: 'name what already works — do not be diplomatic, name it only if true' },
  },
  required: ['reviewer','per_run','expertise_effect','could_i_do_34','could_i_do_34_why',
             'single_worst_parsing_problem','smallest_edit_that_would_help_me_most','anything_that_reads_well'],
}

const parsed = await parallel(ASSIGN.map(a => () => agent(
`You are one of the ten reviewers on this study. Your profile is the entry keyed "${a.p}" in
${EV}/personas.json — read it and be that person, including the limits it states.

You are NOT grading the agent runs today. You are judging ONE thing: **can this page be parsed?**
Is it easy or hard to read, to follow, and to know what you are looking at.

READ, in this order:
1. ${EV}/BRIEF.md sections 4 and 5, so you know the five blocks the page is supposed to have and
   the 14 items you would be scoring.
2. These two panes, in this order:
   - ${EV}/panes/${a.inn}.txt  (a run inside your expertise)
   - ${EV}/panes/${a.out}.txt  (a run outside it)

These are the text of two panes from the real built portal, flattened in DOM order, including
disclosure widgets (marked "[DISCLOSURE, closed by default]") and elision markers ("[[TRIM]]").
They faithfully record WHAT is on the page and in WHAT ORDER.

**They cannot show you layout** — no columns, no fold, no colour, no sticky headers, no scoring
rail, no sense of how much scrolling anything takes. If a judgement needs one of those, say so and
do not guess.

WHAT TO REPORT

**The most valuable field is \`what_i_misread_first_time\`.** Read each pane once at your natural
pace, form your impression, then go back and check it. Anything you took to mean one thing and
then found meant another goes in that field, with the quote. Be exact. If you find nothing, say
so — do not invent.

Then, block by block: write down the heading exactly as printed, and write down what you actually
found underneath it. Say whether they match. Do this mechanically, by reading, rather than by
assuming the page is built the way the brief describes.

Also report honestly what you skimmed or skipped and why — an inflated account of your own
attention is worse than none, because someone is about to commit seven biologists to roughly 28
hours each on the strength of this.

Finally: could you do thirty-four of these, and what is the single smallest edit that would help
you most? And name anything that already reads well — only if it genuinely does.`,
  { label: `parse:${a.p}`, phase: 'Parse', model: a.model, effort: a.effort, schema: S })))

log(`Parse phase: ${parsed.filter(Boolean).length}/10 reviewers`)

const LENSES = [
  { key: 'parseable', ask: `Is this page parseable, and by whom? Work from the ten reviewers' block_by_block tables first: for each of the five printed headings, how many of the ten reviewers found content under it that does NOT match what the heading promises? Report that as a count out of ten per heading, because it is the cleanest measure of whether the page's own map is trustworthy. Then take what_i_misread_first_time across all twenty pane-readings, group the misreadings that more than one reviewer made independently, and for each say whether a tired reviewer would catch it — that field is on every entry. Finally, settle the expertise question: was the out-of-expertise pane harder to PARSE or only harder to JUDGE? Every reviewer answered that directly. Those are different problems with different fixes and the answer decides whether the fix is the page or the reviewer assignment.` },
  { key: 'smallest-fix', ask: `The smallest edit set that makes this sendable. Every reviewer named one smallest edit and one worst problem. Collect them, merge duplicates, and rank by how many of the ten named something equivalent — weighting nothing by seniority, because parseability is not a matter of expertise. Then classify each: does it need a code change in make_review_v2.py, a wording change, or nothing but a line in the instructions? Separately, collect anything_that_reads_well and report it honestly, including if it is thin: the organiser needs to know what NOT to touch while fixing the rest. Finally, take could_i_do_34 and could_i_do_34_why across the ten and state plainly whether this page can carry a 34-run study as it stands.` },
]

const verdicts = await parallel(LENSES.map(L => () => agent(
`You are summarising a parseability review of a grading portal for the organiser, who is deciding
today whether to send it to seven zebrafish biologists.

Ten reviewers each read two panes from the built page — one inside their expertise, one outside —
and reported only on whether the page can be parsed: what they misread on a first pass, where they
had to re-read, what they skipped, and a block-by-block record of each printed heading against the
content actually found under it.

You cannot read their returns directly. Establish what you can yourself from:
  ${EV}/panes/*.txt        the panes they read
  ${EV}/BRIEF.md           the five blocks and 14 items the page is supposed to deliver
  ${EV}/personas.json      who the ten reviewers are
and say which of your claims rests on your own reading versus on theirs.

YOUR LENS: ${L.ask}

Ground every claim in a quote or a count. Say plainly what you could not assess — the panes carry
no layout, so the fold, the rail, column widths and scroll distance are invisible.`,
  { label: `verdict:${L.key}`, phase: 'Verdict', model: 'opus', effort: 'high',
    schema: { type: 'object', properties: {
      lens: { type: 'string' },
      verdict: { type: 'string', enum: ['parseable as is','parseable after wording fixes','parseable only after code fixes','not parseable'] },
      headline: { type: 'string' },
      heading_mismatch_counts: { type: 'array', items: { type: 'object', properties: {
        heading: { type: 'string' }, n_reviewers_finding_mismatch: { type: 'integer' }, note: { type: 'string' },
      }, required: ['heading','n_reviewers_finding_mismatch','note'] } },
      shared_misreadings: { type: 'array', items: { type: 'object', properties: {
        what: { type: 'string' }, n_reviewers: { type: 'integer' },
        tired_reviewer_catches_it: { type: 'string' }, fix: { type: 'string' },
      }, required: ['what','n_reviewers','tired_reviewer_catches_it','fix'] } },
      ranked_edits: { type: 'array', items: { type: 'object', properties: {
        edit: { type: 'string' }, n_reviewers_asking: { type: 'integer' },
        kind: { type: 'string', enum: ['code change','wording change','instructions only'] },
      }, required: ['edit','n_reviewers_asking','kind'] } },
      reads_well: { type: 'array', items: { type: 'string' } },
      could_not_assess: { type: 'array', items: { type: 'string' } },
    }, required: ['lens','verdict','headline','heading_mismatch_counts','shared_misreadings','ranked_edits','reads_well','could_not_assess'] } })))

return {
  reviewers: parsed.filter(Boolean).map(r => ({
    reviewer: r.reviewer,
    difficulty: r.per_run.map(x => `${x.run}:${x.parse_difficulty_1_5}`),
    mins: r.per_run.map(x => x.minutes),
    mismatched_blocks: r.per_run.map(x => x.block_by_block.filter(b => !b.matches).length),
    misreads: r.per_run.reduce((n, x) => n + x.what_i_misread_first_time.length, 0),
    could_do_34: r.could_i_do_34,
    worst: r.single_worst_parsing_problem,
    smallest_edit: r.smallest_edit_that_would_help_me_most,
  })),
  verdicts: verdicts.filter(Boolean).map(v => ({ lens: v.lens, verdict: v.verdict, headline: v.headline })),
}
