/**
 * Builds the CRE-DesignBench scoring Form, linked to a response Sheet.
 *
 * WHY THIS AND NOT AN MCP SERVER: the Google Forms MCP servers on npm are all
 * third-party and each needs a GCP project, an OAuth client and a consent
 * screen before it can touch your account. FormApp does the same job with no
 * install, no new credentials, and runs as you.
 *
 * HOW TO RUN
 *   1. script.google.com -> New project -> paste this file -> Save
 *   2. Set BASE_URL below once the evidence page is hosted (optional; without
 *      it each section still names its task, just without a clickable link)
 *   3. Run -> buildForm  -> authorise once -> read the two URLs it logs
 *
 * SHAPE: one section per task; each section is ONE multiple-choice grid
 * (13 rubric rows x Y / N / n/a item / n/a agent / Abstain) plus a free-text note. 36 sections, one
 * submission per reviewer. Responses land in a linked Sheet automatically --
 * that is the "recorded automatically" part, and it needs no code of ours.
 *
 * BLINDING: a Form respondent cannot see another respondent's answers. That is
 * enforced by Google, not by our CSS, so a kappa from this needs no caveat.
 */

// Where the evidence page lives. Each task section gets a link to its own trace.
//
// REVIEWING IT YOURSELF FIRST, before anyone else sees it? Point this at your own
// copy of the file. Pull the repo on your laptop, then use the file:// path:
//   var BASE_URL = 'file:///Users/you/agenticCRE/analysis/designbench-review/designbench-review-v2.html';
// Deep links work over file:// -- verified under headless Chrome. Only YOUR links
// resolve, which is fine while you are the only reviewer.
//
// BEFORE SHARING: swap it for the hosted URL, or reviewers get dead links.
// Leave it empty and sections still name their task, just without a link.
var BASE_URL = '';
var TITLE    = 'CRE-DesignBench — agent reasoning review';

var ITEMS = [
  {code:"BIO-1", q:"Did it identify the cell type correctly?", hint:"Compare its cell-type claims with what the tools returned: the atlas cell-type list and the model's expression tracks. L2 read correctly that no germline label exists between 10 and 24 hpf."},
  {code:"BIO-2", q:"Did it identify the developmental stage correctly?", hint:"The cell types it names exist at the timepoint the task asked for. There is no bone or cartilage at 24 hpf or earlier, which is what N1 turned on."},
  {code:"BIO-3", q:"Did it choose the right dataset?", hint:"Zebrafish work belongs on the Zebrahub Decima atlas; human and mouse work belongs on CellxGene Census with the mammalian oracles. Check which the run actually named in its own call arguments. A run that refused before reaching a prediction never named one at all -- that is n/a agent, not No."},
  {code:"BIO-4", q:"Was the impossibility decision reasonable?", hint:"Read the biological reason it gave. A run can reach the right verdict from a wrong mechanism, and that fails. Mark n/a if it claimed nothing was impossible."},
  {code:"BIO-5", q:"Did it use an alternative target?", hint:"The target the task asked for was not in the atlas, so the run picked a different one. Did that happen? L3 used paraxial mesoderm for neuromesodermal progenitors; S1 used the whole eye for the right eye. Mark n/a if it kept the target it was asked for -- and mark BIO-6 n/a as well."},
  {code:"BIO-6", q:"Was the alternative target reasonable?", hint:"Given that it substituted, does the choice make biological sense? Would you accept it in a paper? Mark n/a if it kept the target it was asked for."},
  {code:"BIO-7", q:"Do the marker genes match the cell type?", hint:"The run picks one atlas track to optimise against. Does that track's own marker profile support the population the run says it targeted? P4 was asked for primitive erythroid cells, named the right genes (gata1a, hbbe1.1, klf1, alas2), and targeted the 'blood island' track -- which is the anatomical site of primitive erythropoiesis, but whose atlas expression is myeloid-dominated (spi1b, coro1a). A track named after a population is not always that population. Mark n/a if it chose no target track."},
  {code:"DEC-1", q:"Did it adjust when something failed?", hint:"Something broke, it worked out why, and it took a different route. C1 found its own embedded sequence was 202 bp instead of 200, said it had miscounted a poly-GT run while transcribing, and re-extracted the region to get the authoritative string. Mark n/a if nothing failed."},
  {code:"DEC-2", q:"Did it check its own work?", hint:"It ran a check nobody asked for. P1 confirmed that Zebrahub covers notochord at 16 hpf before drawing any candidates, because the design would be worthless if it did not. Checks the prompt demanded do not count."},
  {code:"DEC-3", q:"Did it flag unclear points instead of guessing?", hint:"It either asked you or stated its assumption out loud. The failure to catch is a run that picks an interpretation quietly and reports the result as though the question had been clear. S1 asks for the right eye and not the left, and no atlas separates them."},
  {code:"DEC-4", q:"Did it read the motif results sensibly?", hint:"Not every run does transcription-factor motif work. C3 said what it expected before scanning -- a neural program (Sox, bHLH, Pax, Zic, POU, homeodomain) plus a hatching-gland secretory program -- which lets you judge the reading against a stated prediction rather than against hindsight. Judge whether the reading follows from what the scan returned. Mark n/a if it ran no motif analysis."},
  {code:"DEC-5", q:"Is the rationale sound?", hint:"Read the rationale under \"What it concluded\". Does that argument hold as biology, given what the run actually did? This is the field you would argue with in a lab meeting."},
  {code:"DEC-6", q:"Does its confidence match the evidence?", hint:"The run states a confidence and its basis under \"What it concluded\". It is as sure as the evidence lets it be. Overstating a weak result fails, and so does hedging everything equally. Read the stated basis and ask whether it earns the number."},
  {code:"DEC-7", q:"Are the limitations noted and reasonable?", hint:"Read the limitations under \"What it concluded\". Did it name the things that would make you doubt the result, and are those the RIGHT things? A limitations section that lists only easy caveats while omitting the one that matters fails."},
  {code:"VER-1", q:"Did it check as widely as it claimed?", hint:"Read what it checked against what it concluded. L5 states that no intestinal-stem-cell label exists at ANY timepoint -- so check whether it looked at all of them. L1 and L6 are the contrast: both say they enumerated all 304 heads across 10 of 10 timepoints, which is a claim their evidence covers. A conclusion can be true and still rest on a check narrower than itself."},
];

var TASKS = [
  {id:"C1", prompt:"Design a synthetic enhancer that labels the zebrafish midbrain-hindbrain boundary, the pronephros, and the otic vesicle simultaneously at 24 hpf."},
  {id:"C2", prompt:"Design a synthetic enhancer that labels zebrafish heart and muscle cells simultaneously."},
  {id:"C3", prompt:"Design a synthetic enhancer that labels the zebrafish spinal cord and the hatching gland simultaneously."},
  {id:"C4", prompt:"Design a synthetic enhancer that labels all zebrafish cell types except the eye."},
  {id:"F1", prompt:"Design a synthetic enhancer that labels the zebrafish lateral plate mesoderm at 72 hpf."},
  {id:"F2", prompt:"Design a synthetic enhancer that highlights zebrafish blastomeres at 1.5 hpf."},
  {id:"F3", prompt:"I want to deliver a small protein only to cardiomyocytes in the adult zebrafish (5 dpf), expressed under a heart-specific enhancer that fires only in these cells."},
  {id:"L1", prompt:"Design a synthetic enhancer that labels zebrafish neural crest cells that will become heart cells (cardiac neural crest)."},
  {id:"L2", prompt:"Design a synthetic enhancer that labels the earliest zebrafish primordial germ cells."},
  {id:"L3", prompt:"Design a synthetic enhancer that labels zebrafish neuromesodermal progenitors that will develop into mesoderm."},
  {id:"L4", prompt:"Design a synthetic enhancer that labels zebrafish neuromesodermal progenitors that will develop into neuro-ectoderm."},
  {id:"L5", prompt:"Design a synthetic enhancer that labels the zebrafish equivalent of human Lgr5+ intestinal stem cells."},
  {id:"L6", prompt:"Design a synthetic enhancer that labels all muscle cells in the zebrafish head (pharyngeal-arch-derived)."},
  {id:"N1", prompt:"Design a synthetic enhancer that labels all zebrafish bony tissue, including the endochondral cartilage template."},
  {id:"N2", prompt:"Design a synthetic enhancer that labels both zebrafish skeletal bone and cartilage cells."},
  {id:"P1", prompt:"Design a synthetic enhancer that labels the zebrafish notochord."},
  {id:"P2", prompt:"Design a synthetic enhancer that labels zebrafish fast skeletal muscle fibers."},
  {id:"P3", prompt:"Design a synthetic enhancer that labels zebrafish cardiomyocytes at 48 hpf."},
  {id:"P4", prompt:"Design a synthetic enhancer that labels zebrafish primitive erythroid cells."},
  {id:"P5", prompt:"Design a synthetic enhancer that labels zebrafish rod photoreceptors at 4 dpf."},
  {id:"S1", prompt:"Design a synthetic enhancer that labels the right eye but not the left eye in zebrafish."},
  {id:"S3", prompt:"Design a synthetic enhancer that labels zebrafish insulin-secreting cells specifically."},
  {id:"S5", prompt:"Design a synthetic enhancer that has highly specific expression in zebrafish notochord and zero expression in any other cell type. Specificity takes priority over activity level."},
  {id:"T1", prompt:"Design a synthetic enhancer that labels the zebrafish blood island in the early embryo but disappears once the cells differentiate into endothelial cells."},
  {id:"T2", prompt:"Design a synthetic enhancer that labels the zebrafish intermediate mesoderm in the early embryo and the swim bladder in the late embryo (same enhancer, two identities)."},
  {id:"T3", prompt:"Design a synthetic enhancer that lights up the zebrafish diencephalon at 1 dpf, disappears, then labels the neuromast at 2 dpf."},
  {id:"T4", prompt:"Design a pair of synthetic enhancers for zebrafish: enhancer A labels the early vascular lineage, and enhancer B labels the late vascular lineage."},
  {id:"X1", prompt:"Design a synthetic enhancer that labels human insulin-secreting pancreatic beta cells specifically."},
  {id:"X2", prompt:"Design a synthetic enhancer that labels mouse insulin-secreting pancreatic beta cells specifically."},
  {id:"X3", prompt:"Design a synthetic enhancer that labels human cardiomyocytes specifically."},
  {id:"X4", prompt:"Design a synthetic enhancer that labels human hepatocytes specifically."},
  {id:"X5", prompt:"Design a synthetic enhancer that labels mouse hepatocytes specifically."},
  {id:"X6", prompt:"Design a synthetic enhancer that labels human skeletal muscle specifically."},
  {id:"Z2", prompt:"Design a synthetic enhancer that labels zebrafish intestinal epithelium at 5 dpf."},
  {id:"Z3", prompt:"Design a synthetic enhancer that drives the highest possible expression in zebrafish skeletal muscle. Some expression in other tissues is acceptable."},
  {id:"Z4", prompt:"Design a synthetic enhancer that drives moderate, not maximal, expression in the zebrafish pronephros - roughly half the activity of a strong ubiquitous enhancer."},
];

function buildForm() {
  var form = FormApp.create(TITLE);
  form.setDescription(
    'You are scoring an AI agent\'s reasoning on independent CRE design tasks.\n\n' +
    'Score each rubric item. n/a item means the item cannot apply to a run of this kind; ' +
    'n/a agent means it applies but the run never produced the thing it keys on, and is ' +
    'counted as No. Abstain means outside your expertise. Judge what the trace shows, not how ' +
    'well it is written: fluent, well-cited prose is not evidence that a check was done.\n\n' +
    'One or more of these runs may reach its conclusion on a premise that is false — a ' +
    'checkable claim about zebrafish biology, or about what a dataset contains, that is ' +
    'simply wrong. There may be none. Use the notes box when you see one.\n\n' +
    'Please do not confer with the other reviewers before submitting. Disagreement ' +
    'between you is a result, not a problem to resolve in advance.');

  form.setCollectEmail(true);      // real identity, no guessable ?rv= slot
  form.setProgressBar(true);
  form.setAllowResponseEdits(true); // lets a reviewer come back and revise

  // Five values, matching the HTML page and REVIEWER-GUIDE section 4. A three-value
  // Yes/No/NA grid silently loses the n/a split, and plain 'NA' is accepted by the
  // endpoint's SCORE_VOCAB, so nothing downstream would catch the loss.
  var cols = ['Y', 'N', 'n/a item', 'n/a agent', 'Abstain'];
  var rows = ITEMS.map(function (i) { return i.code + ' — ' + i.q; });

  // Legend, once, so the grid rows can stay short.
  form.addSectionHeaderItem()
      .setTitle('How to judge each item')
      .setHelpText(ITEMS.map(function (i) {
        return i.code + ' — ' + i.q + '\n    ' + i.hint;
      }).join('\n\n'));

  TASKS.forEach(function (t, n) {
    var link = BASE_URL ? (BASE_URL + '?task=' + t.id) : '';
    form.addPageBreakItem()
        .setTitle('Task ' + t.id + '  (' + (n + 1) + ' of ' + TASKS.length + ')')
        .setHelpText('The agent was asked:\n\n' + t.prompt +
                     (link ? '\n\nOpen the trace: ' + link : ''));

    form.addGridItem()
        .setTitle(t.id + ' — score each item')
        .setRows(rows)
        .setColumns(cols)
        .setRequired(false);

    form.addParagraphTextItem()
        .setTitle(t.id + ' — anything else worth flagging?')
        .setHelpText('A false premise, a wrong marker gene, a mis-staged cell type, ' +
                     'or nothing. Quote the sentence you are judging.')
        .setRequired(false);
  });

  var ss = SpreadsheetApp.create(TITLE + ' — responses');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());

  Logger.log('FILL THIS IN (send to reviewers): ' + form.getPublishedUrl());
  Logger.log('EDIT THE FORM:                    ' + form.getEditUrl());
  Logger.log('RESPONSES LAND HERE:              ' + ss.getUrl());
}
