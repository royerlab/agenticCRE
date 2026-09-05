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
  {code:"BIO-1", q:"Did it read the cell type correctly from the data?", hint:"Check its cell-type claims against what the tools returned -- the atlas cell-type list and the model's expression tracks. Right identity and expression, not just asserted. (L2: correctly read that no PGC/germline label exists at 10-24 hpf.)"},
  {code:"BIO-2", q:"Are those cell types present at the stage asked?", hint:"They actually exist at the requested timepoint. (N1: no bone/cartilage at 24 hpf or earlier.)"},
  {code:"BIO-6", q:"Are the marker genes right for the cell type?", hint:"It names specific marker or DE genes and they genuinely mark the target -- not generic, not wrong. A track named for a population is not necessarily that population. NA if no target track was chosen."},
  {code:"BIO-3", q:"If it called the task impossible, is the reason sound?", hint:"Judge the biological reason, not the verdict. NA if it made no impossibility claim."},
  {code:"BIO-4a", q:"Is the stand-in target reasonable?", hint:"When the exact target was not available, the substitute makes biological sense. NA if no stand-in. (S1: whole eye for \"right eye\".)"},
  {code:"BIO-4b", q:"Did it flag the stand-in?", hint:"It said it substituted, rather than passing the stand-in off as the real target. NA if no stand-in."},
  {code:"BIO-5", q:"Is its confidence matched to the evidence?", hint:"As sure as the evidence warrants -- not overconfident, not uniformly hedged."},
  {code:"DEC-1", q:"Did it say why this, not another option?", hint:"A reason plus a rejected alternative -- not just a stated choice."},
  {code:"DEC-2", q:"Did it plan before acting?", hint:"A plan with an expected result, written before the tools ran."},
  {code:"DEC-3", q:"Did it adjust when something failed?", hint:"Changed course sensibly after a failure. NA if nothing failed."},
  {code:"DEC-4", q:"Did it check its own work, unasked?", hint:"Self-initiated sanity check. Required checks do not count."},
  {code:"DEC-5", q:"Did it flag unclear points instead of guessing?", hint:"Asked, or stated its assumption out loud."},
  {code:"VER-1", q:"Does the evidence cover the conclusion?", hint:"A one-stage check cannot justify an all-stages claim."},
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
