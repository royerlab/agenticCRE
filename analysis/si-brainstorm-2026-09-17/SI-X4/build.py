"""SI-X4 — k-mer OOD discrimination, rebuilt so that every number is derived at build time.

What changed and why
--------------------
The previous version of this script asserted nothing about the science. It reused the
already-rendered ``ood_discrimination_validation.{pdf,png}`` composite from
``analysis/polygraph-validation/``, hash-checked the two files, and pasted a title and four
hand-typed lines of interpretation around the raster. Not one number on the page was
computed by the build, so nothing on the page could ever disagree with the data.

The per-sequence ``ood_percentile`` arrays that the validation run scored were never
exported; only the rendered composite survives. The composite is vector, so the ROC curves
themselves survive as polylines. This build parses the PDF content stream, lifts the six
ROC curves out of it, calibrates device coordinates against the chance diagonal (whose
endpoints are data (0,0) and (1,1) by construction), and integrates each curve. Every AUROC
printed on the figure comes out of that integration.

Three independent views of the same eight numbers are reconciled on every build:

1. trapezoidal integration of the extracted curve,
2. the two-decimal AUROC the original figure prints in its own legend, read from the same
   content stream,
3. the four-decimal table in the frozen ``data/source_README.md``.

The pooled AUROC is the mean of the three per-type AUROCs. That identity is exact here
because each of the three negative sets is n = 500 scored against the same 500 held-out
positives, so the 750,000 positive-negative pairs the pooled AUROC ranks are the disjoint
union of three equal blocks of 250,000. The build asserts the identity against the run's
own pooled figures, and ``assert_one_shared_positive_set`` proves the precondition out of
the run's own frozen script rather than taking the README's prose for it.

What the figure no longer shows
-------------------------------
The original composite carried two score-distribution panels beside the ROC panels. They
said that the score distributions of positives and composition-matched negatives overlap,
which is the same statement as a ROC curve lying on the chance diagonal. They are dropped.
They also carried the 146-sequence ISM/AutoDesign query set, which is unlabelled and
therefore is not evidence about discrimination; drawing it beside labelled positives and
negatives invites a reader to read it as a third arm. It is dropped too, and the caption
says so.

Regenerate::

    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,  # noqa: E402
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy)

import matplotlib                                                          # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                            # noqa: E402
from matplotlib.lines import Line2D                                        # noqa: E402

P = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_polygraph_ood/SI-X4"

#: sha256 of the audited snapshot of the rendered validation composite. The PNG that the
#: previous build also hash-checked is no longer an input: this build reads the vector PDF
#: only, and a guard over a file nothing reads guards nothing.
SOURCE_PDF_SHA = "4d4fd65a6c7f290d34ac2f8605ca692a29b914dc5a4426d768c75e1841b28fe2"
SOURCE_DIR = P.parents[2] / "analysis/polygraph-validation"

# --------------------------------------------------------------------------------------
# Naming. One term per thing, used on the figure, in the caption and in the asserts.
# --------------------------------------------------------------------------------------

#: Negative-set key in the validation run -> what the figure prints.
NEG_NAME = {
    "gc_matched_random": "GC-matched random",
    "dinuc_shuffle": "dinucleotide-shuffled",
    "homopolymer_lowcomplex": "homopolymer / low complexity",
}

#: Negative-set key -> colour. The two composition-matched negatives are the finding and
#: take two cool Okabe-Ito hues so they read as one family; the degenerate control takes
#: the warm hue. Nothing else on this page uses either map, so there is no collision with
#: the agent colours Figures 1 and 2 carry.
NEG_INK = {
    "gc_matched_random": WONG["blue"],
    "dinuc_shuffle": WONG["purple"],
    "homopolymer_lowcomplex": WONG["amber"],
}

#: Reference key in the validation run -> what the figure prints. ``decima_fullwindow`` is
#: built from DanioDecima training windows; the manuscript spells that oracle DanioDecima.
REF_NAME = {
    "zebrafish_cre_catalog": "CRE catalog",
    "decima_fullwindow": "DanioDecima full-window",
}
REF_ORDER = ["zebrafish_cre_catalog", "decima_fullwindow"]

POOLED_INK = WONG["black"]

#: Rows of panel c, top to bottom: the three negative types by DESCENDING separation, then
#: the pooled value below a rule. Set here rather than sorted from the data, and asserted
#: against the derived order, so that a change in the data breaks the build instead of
#: silently reordering the panel.
#:
#: Descending, not ascending, for a layout reason that is also a reading reason. The longest
#: row name is "homopolymer / low complexity", and its AUROC is ~1.00, so its markers sit at
#: the far right while its name runs from the left edge past 0.80. With that row in the
#: middle, the 0.80 criterion rule had to cross it. Put it at the top and the rule starts
#: below it, so no text and no rule ever touch. Reading downward then also runs from the
#: easiest negative set to the hardest and lands on the pooled value, which is the argument.
ROW_ORDER = ["homopolymer_lowcomplex", "gc_matched_random", "dinuc_shuffle"]

CHECKS: list[str] = []


def finding(msg: str) -> None:
    """Record a derived number for the build log. Findings print; invariants assert."""
    CHECKS.append(msg)
    print("  " + msg)


# --------------------------------------------------------------------------------------
# 1. The frozen source composite
# --------------------------------------------------------------------------------------

def source_pdf() -> Path:
    """The audited vector composite, local copy preferred over the project copy."""
    name = "ood_discrimination_validation.pdf"
    local = P / "data" / name
    path = local if local.is_file() else SOURCE_DIR / name
    if not path.is_file():
        raise FileNotFoundError(
            f"SI-X4 re-derives its numbers from the vector curves of {name}.\n"
            f"  local copy:   {local}\n"
            f"  source panel: {SOURCE_DIR / name}\n"
            f"{SOURCE_DIR} holds the composite and the script that wrote it "
            f"(run_validation.py). Restore that folder, or copy {name} into {P / 'data'}.")
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    assert got == SOURCE_PDF_SHA, (
        f"source composite differs from the audited snapshot: {path}\n"
        f"  expected {SOURCE_PDF_SHA}\n  got      {got}")
    return path


# --------------------------------------------------------------------------------------
# 2. Parse the PDF content stream into ordered stroke and text events
# --------------------------------------------------------------------------------------

_TOK = re.compile(
    rb"(?P<num>-?\d+\.?\d*)"
    rb"|\[(?P<arr>[^\]]*)\]"
    rb"|/(?P<name>[A-Za-z0-9#]+)"
    rb"|\((?P<str>(?:\\.|[^()\\])*)\)"
    rb"|(?P<op>[A-Za-z'\"*]+)")

_ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b",
        b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}


def _unescape(raw: bytes) -> bytes:
    out, i = bytearray(), 0
    while i < len(raw):
        c = raw[i:i + 1]
        if c == b"\\" and i + 1 < len(raw):
            nxt = raw[i + 1:i + 2]
            if nxt in _ESC:
                out += _ESC[nxt]
                i += 2
                continue
            if nxt.isdigit():                      # octal, up to three digits
                j = i + 1
                while j < len(raw) and j < i + 4 and raw[j:j + 1].isdigit():
                    j += 1
                out.append(int(raw[i + 1:j], 8))
                i = j
                continue
        out += c
        i += 1
    return bytes(out)


def parse_stream(data: bytes):
    """Return (strokes, texts), each item carrying its position in the stream.

    A stroke is {seq, clip, colour, pts}; a text is {seq, x, y, s}. matplotlib writes the
    page in device space with no CTM on paths, so path coordinates are page points and only
    text carries a translation matrix.
    """
    strokes, texts = [], []
    state = dict(clip=None, ink=None, cm=(1, 0, 0, 1, 0, 0))
    stack, ops = [], []
    pending_rect = None
    path, cur = [], []
    runs, in_text = [], False
    seq = 0

    for m in _TOK.finditer(data):
        if m.group("num") is not None:
            ops.append(float(m.group("num")))
            continue
        if m.group("str") is not None:
            if in_text:
                runs.append(_unescape(m.group("str")))
            continue
        if m.group("arr") is not None:
            if in_text:
                for s in re.finditer(rb"\((?:\\.|[^()\\])*\)", m.group("arr")):
                    runs.append(_unescape(s.group()[1:-1]))
            ops.append(None)
            continue
        if m.group("name") is not None:
            ops.append(m.group("name").decode())
            continue

        op = m.group("op").decode()
        if op == "q":
            stack.append(dict(state))
        elif op == "Q":
            if stack:
                state = stack.pop()
        elif op == "cm":
            state["cm"] = tuple(ops[-6:])
        elif op == "re":
            pending_rect = tuple(ops[-4:])
        elif op == "W":
            state["clip"] = pending_rect
        elif op == "RG":
            state["ink"] = tuple(round(v, 4) for v in ops[-3:])
        elif op == "G":
            state["ink"] = (round(ops[-1], 4),) * 3
        elif op == "m":
            if cur:
                path.append(cur)
            cur = [tuple(ops[-2:])]
        elif op in ("l", "c"):
            if cur:
                cur.append(tuple(ops[-2:]))
        elif op in ("S", "s", "f", "F", "n", "B", "b", "f*", "B*", "b*"):
            if cur:
                path.append(cur)
                cur = []
            if op in ("S", "s"):
                for sub in path:
                    seq += 1
                    strokes.append(dict(seq=seq, clip=state["clip"],
                                        ink=state["ink"], pts=sub))
            path = []
        elif op == "BT":
            in_text, runs = True, []
        elif op == "ET":
            in_text = False
            seq += 1
            try:
                txt = b"".join(runs).decode("utf-16-be")
            except UnicodeDecodeError:
                txt = b"".join(runs).decode("latin1")
            texts.append(dict(seq=seq, x=state["cm"][4], y=state["cm"][5], s=txt))
            runs = []
        ops = []
    return strokes, texts


# --------------------------------------------------------------------------------------
# 3. Lift the ROC curves and re-derive every AUROC
# --------------------------------------------------------------------------------------

def auroc(fpr: np.ndarray, tpr: np.ndarray) -> float:
    """Trapezoidal area under a ROC curve, written out so the numpy version cannot move it."""
    return float(np.sum(np.diff(fpr) * (tpr[1:] + tpr[:-1]) / 2.0))


def extract_curves(pdf: Path) -> dict:
    """Return {reference_key: {negative_key: dict(fpr, tpr, auroc, printed)}}.

    A ROC axes is found by its chance diagonal: the only two-vertex mid-grey stroke that
    sits inside a clip rectangle. The diagonal's endpoints are data (0,0) and (1,1), which
    is what calibrates the axes; nothing here assumes a margin or an axis limit.
    """
    from pypdf import PdfReader
    strokes, texts = parse_stream(PdfReader(str(pdf)).pages[0].get_contents().get_data())

    diagonals = [s for s in strokes
                 if s["clip"] is not None and len(s["pts"]) == 2
                 and s["ink"] is not None and s["ink"][0] == s["ink"][1] == s["ink"][2]
                 and 0.4 < s["ink"][0] < 0.6]
    assert len(diagonals) == 2, (
        f"expected one chance diagonal per ROC axes, found {len(diagonals)}")

    ink_to_neg = legend_bindings(strokes, texts)
    assert set(ink_to_neg.values()) == set(NEG_NAME), (
        f"legend did not bind all three negative sets: {sorted(ink_to_neg.values())}")
    assert len(ink_to_neg) == len(NEG_NAME), (
        f"a stroke colour binds to more than one negative set: {ink_to_neg}")

    out = {}
    for diag in diagonals:
        clip = diag["clip"]
        (x0, y0), (x1, y1) = diag["pts"]
        assert x1 > x0 and y1 > y0, f"chance diagonal is not increasing: {diag['pts']}"

        ref = axes_reference(texts, clip)
        assert ref not in out, f"two ROC axes resolved to the same reference: {ref}"

        curves = [s for s in strokes
                  if s["clip"] == clip and s["ink"] in ink_to_neg and len(s["pts"]) > 3]
        assert len(curves) == 3, (
            f"{ref}: expected 3 ROC curves inside the axes, found {len(curves)}")

        per_neg = {}
        for c in curves:
            neg = ink_to_neg[c["ink"]]
            pts = np.asarray(c["pts"], dtype=float)
            fpr = (pts[:, 0] - x0) / (x1 - x0)
            tpr = (pts[:, 1] - y0) / (y1 - y0)
            assert abs(fpr[0]) < 1e-6 and abs(tpr[0]) < 1e-6, (
                f"{ref}/{neg}: curve does not start at (0,0): "
                f"({fpr[0]:.2e}, {tpr[0]:.2e})")
            assert abs(fpr[-1] - 1) < 1e-6 and abs(tpr[-1] - 1) < 1e-6, (
                f"{ref}/{neg}: curve does not end at (1,1): "
                f"({fpr[-1]:.6f}, {tpr[-1]:.6f})")
            assert np.all(np.diff(fpr) >= -1e-9), f"{ref}/{neg}: FPR is not monotone"
            assert np.all(np.diff(tpr) >= -1e-9), f"{ref}/{neg}: TPR is not monotone"
            a = auroc(fpr, tpr)
            assert 0.5 < a <= 1.0, f"{ref}/{neg}: AUROC {a:.4f} outside (0.5, 1.0]"
            per_neg[neg] = dict(fpr=fpr, tpr=tpr, auroc=a)
        assert set(per_neg) == set(NEG_NAME), f"{ref}: negative sets {sorted(per_neg)}"
        out[ref] = per_neg

    assert set(out) == set(REF_NAME), f"references resolved: {sorted(out)}"

    # The original figure prints its own AUROC to two decimals in the legend and its pooled
    # AUROC in the axes title. Both are read back and checked against the integration.
    for ref, per_neg in out.items():
        for neg, rec in per_neg.items():
            rec["printed"] = printed_auroc(texts, out_clip(diagonals, ref, texts), neg)
    return out


def legend_bindings(strokes, texts) -> dict:
    """Map stroke colour -> negative-set key, read from the original figure's own legend.

    Each legend row is a three-vertex horizontal sample stroke followed immediately by its
    label. Walking the stream in order binds the two without naming a colour by hand.
    """
    bind, last_ink = {}, None
    events = sorted([("s", s) for s in strokes] + [("t", t) for t in texts],
                    key=lambda e: e[1]["seq"])
    for kind, ev in events:
        if kind == "s":
            ys = {round(p[1], 4) for p in ev["pts"]}
            if ev["clip"] is None and len(ev["pts"]) == 3 and len(ys) == 1:
                last_ink = ev["ink"]
            continue
        label = ev["s"]
        if "auroc=" not in label or last_ink is None:
            continue
        key = label.split("(")[0].strip()
        if key in NEG_NAME:
            if last_ink in bind:
                assert bind[last_ink] == key, (
                    f"colour {last_ink} binds to both {bind[last_ink]} and {key}")
            bind[last_ink] = key
        last_ink = None
    return bind


def axes_reference(texts, clip) -> str:
    """Which reference the axes under *clip* belongs to, read from its own title text."""
    x, y, w, h = clip
    above = [t for t in texts if x <= t["x"] <= x + w and y + h <= t["y"] <= y + h + 24]
    joined = " ".join(t["s"] for t in above)
    hits = [k for k in REF_NAME if k in joined]
    assert len(hits) == 1, (
        f"axes title did not name exactly one reference; title text was {joined!r}")
    return hits[0]


def out_clip(diagonals, ref, texts):
    for d in diagonals:
        if axes_reference(texts, d["clip"]) == ref:
            return d["clip"]
    raise AssertionError(f"no axes for {ref}")


def printed_auroc(texts, clip, neg) -> float:
    """The two-decimal AUROC the original figure printed for *neg* inside *clip*."""
    x, y, w, h = clip
    for t in texts:
        if not (x <= t["x"] <= x + w and y <= t["y"] <= y + h):
            continue
        if t["s"].split("(")[0].strip() == neg and "auroc=" in t["s"]:
            return float(re.search(r"auroc=([\d.]+)", t["s"]).group(1))
    raise AssertionError(f"no printed AUROC for {neg} in axes {clip}")


def pooled_printed(texts, clip) -> float:
    """The pooled AUROC the original figure printed in the axes title."""
    x, y, w, h = clip
    for t in texts:
        if x <= t["x"] <= x + w and y + h <= t["y"] <= y + h + 24 and "pooled" in t["s"]:
            return float(re.search(r"auroc=([\d.]+)", t["s"]).group(1))
    raise AssertionError(f"no printed pooled AUROC in axes {clip}")


# --------------------------------------------------------------------------------------
# 4. The frozen run README: the independent view of the same eight numbers
# --------------------------------------------------------------------------------------

def read_source_table() -> dict:
    """Parse the AUROC table, the per-set sizes and the criterion from the frozen README."""
    md = (P / "data" / "source_README.md").read_text()

    crit = re.search(r'Bar for "discriminates": AUROC > ~?(\d+\.?\d*)', md)
    assert crit, "the frozen README no longer states the discrimination criterion"
    criterion = float(crit.group(1))

    pooled_n = re.search(r"pooled \(all 3, n=(\d+)\)", md)
    assert pooled_n, "the frozen README no longer states the pooled sample size"

    rows = {}
    for ref in REF_ORDER:
        pat = (rf"\(`{ref}`\) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| \*\*([\d.]+)\*\*")
        m = re.search(pat, md)
        assert m, f"the frozen README no longer carries an AUROC row for {ref}"
        rows[ref] = dict(zip(["gc_matched_random", "dinuc_shuffle",
                              "homopolymer_lowcomplex"], map(float, m.groups()[:3])))
        rows[ref]["pooled"] = float(m.group(4))

    sizes = set()
    for ref in REF_ORDER:
        m = re.search(rf"^\|[^|\n]*\|\s*`{ref}`\s*\|[^\n]*?\|\s*(\d+)\s*\|\s*$",
                      md, re.MULTILINE)
        assert m, f"the frozen README no longer states a positive-set size for {ref}"
        sizes.add(int(m.group(1)))
    assert len(sizes) == 1, f"the two references hold different positive-set sizes: {sizes}"
    n_pos = sizes.pop()
    assert re.search(r"N = #positives per tool", md), (
        "the frozen README no longer states that each negative set is matched N-for-N to "
        "the positives; the pooled AUROC may no longer be the mean of the three")
    return dict(auroc=rows, criterion=criterion,
                n_pos=n_pos, n_neg=n_pos, n_pooled=int(pooled_n.group(1)))


def assert_one_shared_positive_set() -> str:
    """Prove from the run's own code that all four AUROCs share one positive-score array.

    Round 1 printed this as an unresolved CHECK on the page, because the README states the
    design in prose and prose is not proof. The run's script is frozen under ``data/`` and
    settles it: ``pos_scores`` is computed once per reference and is the first argument of
    every per-type AUROC and of the pooled AUROC. Three negative sets of equal size ranked
    against one positive set make the pooled AUROC the exact mean of the three, because the
    pooled pair set is the disjoint union of three equal blocks. The build reads the lines
    rather than trusting the memory of them, so if the frozen script is ever replaced by one
    that re-draws positives per negative type, this fails instead of the figure quietly
    printing a mean that is no longer an identity.
    """
    src = (P / "data" / "original_run_validation.py").read_text()
    per_type = re.search(
        r"per_negtype_auroc\s*=\s*\{[^}]*?auroc\(\s*(\w+)\s*,", src)
    pooled = re.search(r"pooled_auroc\s*=\s*auroc\(\s*(\w+)\s*,\s*(\w+)\s*\)", src)
    one_pass = re.search(r"^\s*(\w+)\s*=\s*fast_ood_percentiles\(\s*positives\s*,", src,
                         re.MULTILINE)
    assert per_type and pooled and one_pass, (
        "the frozen run script no longer shows how the AUROCs were computed; the pooled "
        "value can no longer be presented as the mean of the three per-type values")
    name = one_pass.group(1)
    assert per_type.group(1) == name == pooled.group(1), (
        f"per-type AUROC ranks against {per_type.group(1)!r} and pooled against "
        f"{pooled.group(1)!r}, but the positives were scored into {name!r}; the three "
        f"negative sets are no longer ranked against one shared positive set")
    assert re.search(r"all_neg_scores\s*=\s*np\.concatenate\(list\(neg_scores\.values\(\)\)\)",
                     src), (
        "the pooled negative set is no longer the concatenation of the three negative "
        "sets, so the pooled AUROC is no longer their equal-weight mean")
    assert re.search(r"def build_negatives\(positives[^)]*\)", src) and re.search(
        r"n,\s*length\s*=\s*len\(positives\),", src), (
        "the frozen run script no longer sizes every negative set to the positive set; "
        "unequal blocks would make the pooled AUROC a weighted mean, not a plain one")
    return name


# --------------------------------------------------------------------------------------
# 5. Reconcile, then hand the drawing a record it cannot argue with
# --------------------------------------------------------------------------------------

def build_record() -> dict:
    pdf = source_pdf()
    curves = extract_curves(pdf)
    doc = read_source_table()
    shared = assert_one_shared_positive_set()

    assert doc["n_neg"] * len(NEG_NAME) == doc["n_pooled"], (
        f"three negative sets of {doc['n_neg']} do not pool to {doc['n_pooled']}; "
        f"the pooled AUROC may no longer be the mean of the three")

    rec = {}
    for ref in REF_ORDER:
        per_neg = curves[ref]
        vals = {}
        for neg, c in per_neg.items():
            derived, printed, documented = c["auroc"], c["printed"], doc["auroc"][ref][neg]
            assert abs(round(derived, 2) - printed) < 1e-9, (
                f"{ref}/{neg}: integrated AUROC {derived:.4f} does not round to the "
                f"{printed:.2f} the original figure printed")
            assert abs(derived - documented) < 2e-4, (
                f"{ref}/{neg}: integrated AUROC {derived:.4f} disagrees with the run's "
                f"own table value {documented:.4f}")
            vals[neg] = derived
        pooled = float(np.mean([vals[k] for k in NEG_NAME]))
        assert abs(pooled - doc["auroc"][ref]["pooled"]) < 2e-4, (
            f"{ref}: pooled AUROC as the mean of three is {pooled:.4f}, the run reported "
            f"{doc['auroc'][ref]['pooled']:.4f}")
        rec[ref] = dict(curves=per_neg, auroc=vals, pooled=pooled)
        finding(f"{REF_NAME[ref]:<24s} " +
                "  ".join(f"{NEG_NAME[k].split(' /')[0]} {vals[k]:.4f}" for k in ROW_ORDER) +
                f"  |  pooled {pooled:.4f}")

    for ref in REF_ORDER:
        order = sorted(ROW_ORDER, key=lambda k: -rec[ref]["auroc"][k])
        assert order == ROW_ORDER, (
            f"panel c lays its rows out {ROW_ORDER}, but {ref} now ranks them {order} by "
            f"descending AUROC")

    strong = {ref: [k for k in NEG_NAME if rec[ref]["auroc"][k] >= doc["criterion"]]
              for ref in REF_ORDER}
    assert all(strong[r] == strong[REF_ORDER[0]] for r in REF_ORDER), (
        f"the two references no longer clear the criterion on the same negative sets: "
        f"{strong}")
    rec["_strong"] = strong[REF_ORDER[0]]
    rec["_doc"] = doc
    finding(f"criterion AUROC > {doc['criterion']:.2f}; cleared by "
            f"{len(rec['_strong'])} of {len(NEG_NAME)} negative sets on both references")
    finding(f"n = {doc['n_pos']} held-out positives vs {doc['n_neg']} per negative set; "
            f"pooled n = {doc['n_pooled']}")
    finding(f"per-type and pooled AUROC both rank against the same {shared!r} array in the "
            f"frozen run script, so pooled = mean of three is an identity, not an "
            f"assumption")
    return rec


# --------------------------------------------------------------------------------------
# 6. Draw
# --------------------------------------------------------------------------------------

W = width_in("full")

#: Layout in inches from the top-left of the page, written out so the page can be checked
#: against the print without arithmetic.
#:
#: The author ruled on 2026-11-08 that a supplementary figure carries no title and no
#: sentence. Three panel titles and a two-line note strip left this figure on that ruling,
#: and they are what the old page was 3.06 in tall to hold: 0.66 in above the axes for a
#: two-line title, and 0.68 in below for the notes. The only type above the axes now is the
#: panel letters, so the page is as short as the three panels allow.
MARGIN = 0.05                 #: left page margin, to the first panel letter
LETTER_TOP = 0.06             #: top of a panel letter, from the page top
LETTER_DX = 0.10              #: a letter stands this far left of its panel's leftmost ink
GUTTER = 0.30                 #: y-axis label and tick labels, left of a ROC axes
#: Panel c carries no y axis, so its letter would otherwise sit almost against its axes and
#: the b-to-c plot boxes would read as a narrower gutter than the a-to-b pair, which is what
#: the round-1 referee saw. This pushes panel c's axes right until the two plot-box gutters
#: are within 2.5 mm of each other, while the white it opens between the letter and the
#: "chance" tick label stays well under the column gap (checker S2).
GUTTER_C = 0.27
COL_GAP = 0.22                #: one panel's axes box to the next panel's letter
#: Clear of the page edge beyond panel c's axes: the "1.0" tick label overhangs the axes by
#: about 1.1 mm and the AUROC-1.00 marker by about 0.6 mm, and the round-1 referee asked for
#: 2 mm of paper past all ink.
RIGHT_RESERVE = 0.15
AX_TOP = 0.26
A_W = B_W = 1.68
AX_H = A_W                    #: the ROC axes are square, so their height follows their width

#: Columns, derived so that a change to one width moves everything downstream. The three
#: measured column gaps come out equal, which is what checker S1 and S3 ask for; each is
#: wider than any white space inside a panel, which is S2.
LET_A = MARGIN
A_X = LET_A + LETTER_DX + GUTTER
LET_B = A_X + A_W + COL_GAP
B_X = LET_B + LETTER_DX + GUTTER
LET_C = B_X + B_W + COL_GAP
C_X = LET_C + GUTTER_C
C_W = W - RIGHT_RESERVE - C_X

H = AX_TOP + AX_H + 0.44               # 0.44 holds two-line x ticks and the axis label

#: ROC axes run a little past the unit square so that the near-perfect curve, which traces
#: the left and top edges, is not drawn on top of a spine. The margin is identical on every
#: curve and on both panels, and the ticks still read 0, 0.5 and 1.
PAD = 0.035

#: Panel c's vertical layout, in the arbitrary data units of its y axis. The key sits at the
#: top, the three negative rows run down in ROW_ORDER, and the pooled row sits under a faint
#: rule. One data unit is AX_H / (Y_HI - Y_LO) inches, so these move together if the panel
#: height changes.
Y_LO, Y_HI = -0.15, 5.55
KEY_Y = 5.35
ROW_TOP, ROW_STEP = 4.30, 1.10
SEP_Y = 1.58
POOLED_Y = 0.64

#: Key spacing, in the x data units of panel c (0.5 to 1.0 across C_W inches): marker centre
#: to the start of its label, and one label's right edge to the next marker's centre. The
#: second is wider because it has to clear the marker's own radius.
KEY_X0 = 0.502
KEY_PAD = 0.016
KEY_GAP = 0.020

#: Width of a six-character 6 pt value label, in data units of panel c's AUROC axis
#: (0.5 to 1.0 across C_W inches). Used only to choose a side before the page is rendered;
#: check_page measures the real box afterwards and fails if the choice was wrong. Derived
#: from C_W rather than typed, because the restyle narrowed panel c and a hard-typed figure
#: in data units would have gone quietly stale.
VALUE_W = 0.28 / C_W * 0.5

#: Direct labels, collected as they are placed and gated in check_page: each must sit
#: inside its own axes and must not collide with another label in that axes.
LABELS: list = []

#: The three panel letters, collected so that check_page can prove they are the only type
#: on the page set at 8 pt.
LETTERS: list = []

#: (axes, x_data, y_data) for every marker in panel c. Markers are drawn with clip_on off,
#: so the pair at AUROC 1.00 overhangs its axes and is the rightmost ink on the page.
MARKS: list = []

#: (axes, panel width) for every axes carrying an x-axis label, gated the same way.
AXIS_LABELS: list = []

#: The criterion rule in panel c, recorded as (axes, x_data, y_lo, y_hi) when it is drawn.
#: Round 1 let the rule run through a row name and through both pooled values, which are
#: the two numbers the panel's conclusion rests on. check_page now measures it.
RULE: list = []


def placed(ax, *args, **kw):
    t = ax.text(*args, **kw)
    LABELS.append((ax, t))
    return t


def roc_panel(fig, x_in, w_in, ref, rec):
    ax = ax_at(fig, x_in, AX_TOP, w_in, AX_H, frame=True)
    ax.set_xlim(-PAD, 1 + PAD)
    ax.set_ylim(-PAD, 1 + PAD)
    ax.set_aspect("equal", adjustable="box")
    ax.plot([0, 1], [0, 1], lw=0.4, ls=(0, (1.6, 1.6)), color=GREY["rule"], zorder=1)
    ax.text(0.68, 0.635, "chance", fontsize=SMALL, color=GREY["text"],
            rotation=45, rotation_mode="anchor", ha="center", va="bottom", zorder=2)
    for neg in ROW_ORDER:
        c = rec[ref]["curves"][neg]
        ax.plot(c["fpr"], c["tpr"], lw=1.0, color=NEG_INK[neg],
                solid_joinstyle="round", zorder=3)
    ax.set_xticks([0, 0.5, 1.0])
    ax.set_yticks([0, 0.5, 1.0])
    ax.set_xticklabels(["0", "0.5", "1"])
    ax.set_yticklabels(["0", "0.5", "1"])
    ax.set_xlabel("false positive rate", fontsize=SMALL, labelpad=1.5)
    ax.set_ylabel("true positive rate", fontsize=SMALL, labelpad=1.5)
    # Panels a and b used to name their own reference in the lower right, as "CRE catalog
    # reference" and "DanioDecima full-window reference". Two rounds of independent review
    # read that line as a panel title, which the author's 2026-11-08 ruling removes from a
    # supplementary figure, and both readings were fair: the line names the panel rather
    # than any one of the three curves in it. It is in the legend now, as "a, CRE catalog;
    # b, DanioDecima full-window". Panel c's key still prints both names, so a reader still
    # meets them on the page; what the legend now supplies is which panel is which.
    AXIS_LABELS.append((ax, w_in))
    return ax


def summary_panel(fig, rec):
    """One AUROC axis. Each row carries both references, so 'the two agree' is visible."""
    doc = rec["_doc"]
    ax = ax_at(fig, C_X, AX_TOP, C_W, AX_H, frame=True)
    ax.set_xlim(0.5, 1.0)
    ax.set_ylim(Y_LO, Y_HI)
    ax.set_yticks([])
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    # The criterion is named on the scale, under its own tick, the way chance is. That
    # removes a floating grey label from the middle of the panel and ties the rule to the
    # number it marks: the rule now rises from this tick.
    ax.set_xticklabels(["0.5\nchance", "0.6", "0.7", "0.8\ncriterion", "0.9", "1.0"])
    # "(label 1 = negative)" is a definition, so it left the axis for the legend. What the
    # axis still has to say is which score the scale measures, and it says that.
    ax.set_xlabel("AUROC, k-mer OOD score", fontsize=SMALL, labelpad=1.0)
    tidy(ax, keep=("bottom",))

    # The criterion rule rises from the axis, so it reads off the 0.80 tick, and stops
    # below the top row's markers. The top row is the near-perfect one at ~1.00: it needs
    # no rule to be read as above 0.80, and its name is the one long enough to reach past
    # 0.80. Stopping there is what keeps every piece of type clear of the rule.
    crit = doc["criterion"]
    #: The rule rises from the 0.80 tick and stops under the top row's name, which is the
    #: one long enough to reach past 0.80. check_page re-measures every label against it.
    rule_hi = 4.57
    ax.plot([crit] * 2, [Y_LO, rule_hi], lw=0.4, color=GREY["rule"], zorder=1)
    RULE.append((ax, crit, Y_LO, rule_hi))

    # A row's name sits nearer its own markers than the row above, so the eye groups the
    # label with the pair it names rather than with the pair above it.
    #
    # The four rows and the rule between them were pitched for a panel whose bottom quarter
    # held two lines of sample size. That text is in the legend now, and the restyle spreads
    # the rows into the space it left rather than leaving the panel bottom-heavy in white.
    rows = [(k, ROW_TOP - ROW_STEP * i, NEG_INK[k], NEG_NAME[k])
            for i, k in enumerate(ROW_ORDER)]
    # The row is named, not sized. Every sample size on this page moved to the legend.
    rows.append(("pooled", POOLED_Y, POOLED_INK, "pooled"))
    ax.plot([0.5, 1.0], [SEP_Y, SEP_Y], lw=0.4, color=GREY["faint"], zorder=1)

    for key, y, ink, name in rows:
        vals = [rec[r]["pooled"] if key == "pooled" else rec[r]["auroc"][key]
                for r in REF_ORDER]
        ax.plot(vals, [y + 0.16, y - 0.16], lw=0.4, color=GREY["rule"], zorder=2)
        marker(ax, vals[0], y + 0.16, ink, filled=True)
        marker(ax, vals[1], y - 0.16, ink, filled=False)
        placed(ax, 0.505, y + 0.34, name, fontsize=SMALL, color=ink,
               ha="left", va="bottom")
        # A value sits to the right of its marker only where the whole label still fits
        # between the marker and the criterion rule. The pooled pair at 0.75-0.76 does not,
        # so it reads leftward; round 1 printed it rightward and the rule ran through both
        # digits. VALUE_W is a 6 pt six-character label measured in data units of this
        # axes, and check_page re-measures the rendered box against the rule.
        right = max(vals) + 0.016 + VALUE_W < crit
        for v, dy in zip(vals, (0.16, -0.16)):
            placed(ax, v + (0.016 if right else -0.016), y + dy, f"{v:.4f}",
                   fontsize=SMALL, color=STRUCT["text"],
                   ha="left" if right else "right", va="center")

    # Frameless key, drawn with the marks it explains, ABOVE the rows: a reader meets the
    # filled/open convention before meeting the first pair that uses it. The three negative
    # rows share one denominator, so it is stated once rather than four times.
    #
    # The second entry is placed from the MEASURED right edge of the first label, not from
    # a second typed x. Both positions were typed until the restyle, and when panel c
    # narrowed, the open marker of the second entry landed on the last letter of
    # "CRE catalog". A measured position survives the next width change as well.
    kx = KEY_X0
    for i, (ref, filled) in enumerate(((REF_ORDER[0], True), (REF_ORDER[1], False))):
        marker(ax, kx, KEY_Y, STRUCT["text"], filled=filled)
        t = placed(ax, kx + KEY_PAD, KEY_Y, REF_NAME[ref], fontsize=SMALL,
                   color=STRUCT["text"], ha="left", va="center")
        if i == 0:
            fig.canvas.draw()
            x1 = t.get_window_extent(fig.canvas.get_renderer()).x1
            kx = float(ax.transData.inverted().transform((x1, 0))[0]) + KEY_GAP
    # The sample sizes used to sit here, on two lines. They are in the legend now, with
    # every other sentence the figure carried.
    AXIS_LABELS.append((ax, C_W))
    return ax


def align_axis_labels(fig):
    """Put the three x-axis labels on one baseline.

    Panel c's scale names its two landmarks, chance and the criterion, on a second tick
    line, so its axis label starts one line lower than the labels of panels a and b. Three
    axis labels in a row on three baselines is the same defect as three panel letters on
    three baselines, and the round-2 referee read it that way.

    The labels of a and b are padded down to meet panel c's rather than the other way
    round, and that costs no height: the page bottom is panel c's either way. The drop is
    measured on the rendered page and applied once, which is exact, because labelpad moves
    a label by the points it is given.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    ys = {ax: ax.xaxis.label.get_window_extent(r).y0 for ax, _ in AXIS_LABELS}
    floor = min(ys.values())
    for ax, _ in AXIS_LABELS:
        drop = (ys[ax] - floor) / fig.dpi * 72.0
        if drop > 0.05:
            ax.xaxis.labelpad += drop
    fig.canvas.draw()


MARK_MS = 3.4


def marker(ax, x, y, ink, filled):
    ax.plot([x], [y], marker="o", ms=MARK_MS, ls="none", color=ink, clip_on=False,
            mfc=ink if filled else "white", mec=ink,
            mew=0.6 if filled else 0.8, zorder=4)
    MARKS.append((ax, x, y))


def draw(rec):
    """Draw the three panels. The figure carries no title and no sentence.

    Until 2026-11-08 each panel wore a two-line title written from the derived record, and
    a two-line note strip ran under the page. The author ruled that a supplementary figure
    carries letters, axis labels, tick labels, direct labels, keys and its headline numbers,
    and that everything else goes to the legend. Every removed string is reproduced verbatim
    in ``legend.md`` beside this file's packet.

    The three claims those titles made are still claims this figure is responsible for, so
    the assertions that guarded them stay. They now guard the legend instead of a printed
    line: if the data moves, the build fails rather than leaving the legend wrong.
    """
    doc = rec["_doc"]
    weak = [k for k in NEG_NAME if k not in rec["_strong"]]

    # Two earlier titles for panel a were both wrong, in opposite directions. "Only
    # homopolymer negatives leave the chance line" denied the 0.61 and 0.68 bows
    # altogether. "Separate weakly at every cutoff" denied them too, more quietly: the blue
    # curve reaches a true-positive rate of about 0.82 at a false-positive rate of 0.50, so
    # there are cutoffs at which it is not weak. The claim the figure can carry is the one
    # about the amber curve, where "cleanly" is a bar that 0.68 plainly does not meet, and
    # the two composition-matched values are printed in panel c beside the chance tick.
    assert len(weak) == 2, f"the legend claims two weak negative sets, not {len(weak)}"
    assert len(rec["_strong"]) == 1, (
        f"the legend names a single clean negative set, the data now clears the "
        f"criterion on {len(rec['_strong'])}")
    clean = rec["_strong"][0]
    assert clean == ROW_ORDER[0], f"the top row of panel c is not the clean set {clean}"
    # The printed title used to say "below" or "at or above" according to the data. The
    # legend cannot branch, so the build asserts the branch the legend took. This figure's
    # one caveat is that both pooled values sit under the run's own bar; a build that no
    # longer shows that must stop rather than ship a legend that still says it does.
    pooled_txt = ", ".join("{:.4f}".format(rec[r]["pooled"]) for r in REF_ORDER)
    assert all(rec[r]["pooled"] < doc["criterion"] for r in REF_ORDER), (
        f"a pooled AUROC now reaches the {doc['criterion']:.2f} criterion ({pooled_txt}); "
        f"the legend states that both fall below it")
    finding(f"legend claims: {NEG_NAME[clean]} alone clears the criterion; both pooled "
            f"values fall below {doc['criterion']:.2f}")

    fig = plt.figure(figsize=(W, H))

    roc_panel(fig, A_X, A_W, REF_ORDER[0], rec)
    roc_panel(fig, B_X, B_W, REF_ORDER[1], rec)
    summary_panel(fig, rec)

    align_axis_labels(fig)

    for x_in, letter in ((LET_A, "a"), (LET_B, "b"), (LET_C, "c")):
        LETTERS.append(panel_letter(fig, letter, x=x_in / W, y=1 - LETTER_TOP / H))
    return fig


# --------------------------------------------------------------------------------------
# 7. Gate the rendered page
# --------------------------------------------------------------------------------------

def live_text(obj):
    """Every Text on *obj* that actually prints: non-empty, visible, not whitespace."""
    return [t for t in obj.findobj(matplotlib.text.Text)
            if t.get_visible() and t.get_text().strip()]


def check_page(fig):
    """Type, word budget, label placement and page width, measured on the rendered page.

    Two gates left with the 2026-11-08 restyle, because the type they measured left with
    it: the width of a note-strip line against the text column, and the width of a panel
    title against its own panel. The two gates below replace them and encode the author's
    rulings instead of the old style.
    """
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()

    # Type. 8 pt for a panel letter, 6 pt for everything else, and nothing between or
    # beyond: the author ruled out 7 and 9 pt, and this figure needs no 5 pt.
    by_pt: dict = {}
    for t in live_text(fig):
        by_pt.setdefault(round(t.get_fontsize(), 2), []).append(t)
    assert set(by_pt) <= {float(SMALL), float(BODY)}, (
        f"the page sets type at {sorted(by_pt)} pt; the rulings allow "
        f"{float(BODY)} pt for a panel letter and {float(SMALL)} pt for the rest")
    for t in by_pt.get(float(BODY), []):
        assert any(t is let for let in LETTERS), (
            f"{BODY} pt type that is not a panel letter: {t.get_text()[:40]!r}")
    assert len(LETTERS) == 3, f"expected three panel letters, placed {len(LETTERS)}"

    # Word budget. Explanation belongs in the legend, and a budget is how that ruling stays
    # true after the next edit. The caps are the shared brief's: 102 words on the figure and
    # 41 in any one panel.
    per_panel = {}
    for ax, w_in in AXIS_LABELS:
        per_panel[ax] = sum(len(t.get_text().split()) for t in live_text(ax))
    total = sum(len(t.get_text().split()) for t in live_text(fig))
    assert total <= 102, f"the figure carries {total} words; the ruling allows 102"
    worst = max(per_panel.values())
    assert worst <= 41, f"a panel carries {worst} words; the ruling allows 41"
    finding(f"{total} words on the page, at most {worst} in one panel "
            f"(ruling: 102 and 41)")

    # Paper past the last ink on the right. The round-1 referee read the "1.0" tick label
    # and the AUROC-1.00 markers as touching the page edge, and both overhang panel c's
    # axes: the tick label by half its width, the markers by half their diameter.
    page_r = W * fig.dpi
    right = max([t.get_window_extent(renderer).x1 for t in live_text(fig)]
                + [ax.transData.transform((x, y))[0] + MARK_MS / 2 / 72 * fig.dpi
                   for ax, x, y in MARKS])
    clear_mm = (page_r - right) / fig.dpi * 25.4
    assert clear_mm >= 2.0, (
        f"the rightmost ink stands {clear_mm:.2f} mm from the page edge; raise "
        f"RIGHT_RESERVE until it clears 2 mm")
    finding(f"{clear_mm:.1f} mm of paper right of the last ink")

    for ax, w_in in AXIS_LABELS:
        got = ax.xaxis.label.get_window_extent(renderer).width / fig.dpi
        assert got <= w_in + 0.04, (
            f"x-axis label is {got:.2f} in wide inside a {w_in:.2f} in panel: "
            f"{ax.get_xlabel()!r}")

    # The three x-axis labels share one baseline, on the same reading as the three panel
    # letters: a row of labels on three baselines looks like an accident. align_axis_labels
    # sets it; this holds it to the 0.3 mm the checker allows a row of letters.
    base = [ax.xaxis.label.get_window_extent(renderer).y0 for ax, _ in AXIS_LABELS]
    spread = (max(base) - min(base)) / fig.dpi * 25.4
    assert spread <= 0.3, (
        f"the three x-axis labels sit on baselines {spread:.2f} mm apart")
    finding(f"x-axis labels share a baseline to {spread:.2f} mm")

    # Nothing may be read across the criterion rule. This is the defect round 1 shipped:
    # the rule ran through the end of a row name and through both pooled values, which are
    # the two numbers the panel's conclusion rests on.
    for ax, x_data, y_lo, y_hi in RULE:
        x_px = ax.transData.transform((x_data, 0))[0]
        lo_px, hi_px = (ax.transData.transform((x_data, y))[1] for y in (y_lo, y_hi))
        for lab_ax, t in LABELS:
            if lab_ax is not ax:
                continue
            bb = t.get_window_extent(renderer)
            if bb.y1 < lo_px or bb.y0 > hi_px:
                continue
            assert bb.x1 <= x_px - 2 or bb.x0 >= x_px + 2, (
                f"the {x_data:.2f} criterion rule runs through "
                f"{t.get_text()[:40]!r}")

    # Direct labelling only works if the labels land where they were meant to. Each one is
    # measured on the rendered page: inside its own axes, and clear of its neighbours.
    # Glyph ink sits well inside a text bbox, so a collision is called at a third of the
    # smaller box rather than at first contact.
    boxes = [(ax, t, t.get_window_extent(renderer)) for ax, t in LABELS]
    for ax, t, bb in boxes:
        ab = ax.get_window_extent(renderer)
        assert (bb.x0 >= ab.x0 - 1 and bb.x1 <= ab.x1 + 1
                and bb.y0 >= ab.y0 - 1 and bb.y1 <= ab.y1 + 1), (
            f"label {t.get_text()[:40]!r} leaves its axes by "
            f"{max(ab.x0 - bb.x0, bb.x1 - ab.x1, ab.y0 - bb.y0, bb.y1 - ab.y1):.0f} px")
    for i, (ax_i, t_i, b_i) in enumerate(boxes):
        for ax_j, t_j, b_j in boxes[i + 1:]:
            if ax_i is not ax_j:
                continue
            ov = (max(0, min(b_i.x1, b_j.x1) - max(b_i.x0, b_j.x0))
                  * max(0, min(b_i.y1, b_j.y1) - max(b_i.y0, b_j.y0)))
            small = min(b_i.width * b_i.height, b_j.width * b_j.height)
            assert ov <= 0.33 * small, (
                f"labels collide ({100 * ov / small:.0f}% of the smaller box): "
                f"{t_i.get_text()[:34]!r} and {t_j.get_text()[:34]!r}")

    allowed = {c.lower() for c in list(WONG.values()) + list(GREY.values())
               + list(STRUCT.values())} | {"white", "none", "#ffffff"}
    for line in fig.findobj(Line2D):
        if not line.get_visible():        # gridlines exist even with the grid switched off
            continue
        for col in (line.get_color(), line.get_markeredgecolor()):
            if isinstance(col, str) and col.lower() not in allowed:
                raise AssertionError(f"colour {col} is outside the locked palette")

    w_mm = fig.get_size_inches()[0] * 25.4
    assert abs(w_mm - 170.0) < 0.2, f"page is {w_mm:.2f} mm wide, not the 170 mm full width"
    return w_mm, fig.get_size_inches()[1] * 25.4


if __name__ == "__main__":
    font = apply()
    print(f"SI-X4  font={font['font']}  avenir={font['avenir']}")
    record = build_record()
    figure = draw(record)
    w_mm, h_mm = check_page(figure)
    paths = save_all(figure, OUT)
    plt.close(figure)
    print(f"  page {w_mm:.1f} x {h_mm:.1f} mm")
    for ext, path in paths.items():
        print(f"  wrote {path}")
