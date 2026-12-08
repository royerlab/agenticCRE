#!/usr/bin/env python3
"""Install Figure 2 into the paper repository, with provenance.

The paper repository takes four files per figure: a vector PDF, an editable
SVG, a 300 dpi PNG and a `<name>.provenance.json` record with checksums. Its rule for a
figure pull request also asks for a second render that matches the first byte for byte.
This script does all of that in one run, so the record is written by the build it describes.

What it does, in order:

1. Renders the figure twice, each render in its own directory and its own processes, with
   `SOURCE_DATE_EPOCH` fixed so that matplotlib writes the same date into both.
2. Composes one SVG from the three panel SVGs at the positions the composer recorded. The
   composer (`compose_figure.py`) writes a PDF only. Text stays text in the SVG.
3. Replaces the trailer `/ID` of the composed PDF with a digest of the file's content.
   PyMuPDF draws that identifier at random, and it is the only byte range that differs
   between two renders.
4. Requires the PDF, the SVG and the PNG of the two renders to be identical.
5. Runs `test_fig2.py` on the first render and requires it to pass.
6. Writes the provenance record, and with `--apply` copies the four files to `--dest`.

It writes no `.tex` file and reads none.

    python install_fig2.py                           # build and check, copy nothing
    python install_fig2.py --dest DIR --apply        # and copy the four files into DIR

The colour scheme is pinned here to ``strata`` (scheme A, the author's choice on 2026-12-08),
whatever ``AGCRE_FIG2_COLOUR`` says in the calling shell.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

#: 2026-12-08T00:00:00Z. matplotlib writes this date into every PDF and SVG it saves, so
#: two renders of one tree are the same bytes.
BUILD_EPOCH = 1796688000
BUILD_ID = "FIG2"
NAME = "Fig_agent_eval"
COMPOSED = "Figure2"
COLOUR = "strata"
MM = 72 / 25.4                                # points per millimetre
FONT_STYLE = "'Avenir Light', 'Avenir', 'Nunito Sans Light', 'Arial', 'DejaVu Sans'"

SCRIPTS = ["panel_fig2_bench.py", "panel_fig2_strata.py", "panel_fig2_items.py",
           "fig2data.py", "fig2canvas.py", "agstyle.py", "compose_figure.py", "assemble.py",
           "fig2_layout.json", "extract_fig1_glyphs.py", "test_fig2.py", "install_fig2.py"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(cmd, env):
    r = subprocess.run(cmd, cwd=HERE, env=env, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


# ------------------------------------------------------------------------- render

def render(figdir, env):
    """One full render into `figdir`: the three panels, then the composed PDF and PNG."""
    for panel in ("panel_fig2_bench.py", "panel_fig2_strata.py", "panel_fig2_items.py"):
        run([sys.executable, panel, str(figdir)], env)
    run([sys.executable, "assemble.py", "--only", "fig2", "--figdir", str(figdir)], env)
    return figdir


def content_id(pdf_in, pdf_out):
    """Copy a PDF with its trailer /ID replaced by a digest of everything else in the file.

    The two identifiers keep their lengths, so no byte offset in the file moves.
    """
    raw = Path(pdf_in).read_bytes()
    hits = list(re.finditer(rb"/ID\s*\[\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\]", raw))
    assert len(hits) == 1, f"{pdf_in}: expected one trailer /ID, found {len(hits)}"
    m = hits[0]
    n1, n2 = len(m.group(1)), len(m.group(2))
    assert n1 + n2 <= 128, "the identifiers are longer than two digests"
    blank = raw[:m.start(1)] + b"0" * n1 + raw[m.end(1):m.start(2)] + b"0" * n2 + raw[m.end(2):]
    digest = (hashlib.sha256(blank).hexdigest() + hashlib.sha256(blank[::-1]).hexdigest()).upper()
    out = (raw[:m.start(1)] + digest[:n1].encode() + raw[m.end(1):m.start(2)]
           + digest[n1:n1 + n2].encode() + raw[m.end(2):])
    assert len(out) == len(raw)
    Path(pdf_out).write_bytes(out)
    return pdf_out


# ---------------------------------------------------------------------------- svg

def _panel_body(svg_text, prefix):
    """The drawing inside one matplotlib SVG, with every id made unique to its panel."""
    body = svg_text[svg_text.index(">", svg_text.index("<svg")) + 1:svg_text.rindex("</svg>")]
    body = re.sub(r"<metadata>.*?</metadata>", "", body, flags=re.S)
    body, n = re.subn(r"<defs>\s*<style[^>]*>[^<]*</style>\s*</defs>", "", body, count=1)
    assert n == 1, "the panel SVG has no style block"
    body = re.sub(r'\bid="([^"]+)"', rf'id="{prefix}_\1"', body)
    body = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}_\1)", body)
    body = re.sub(r'xlink:href="#([^"]+)"', rf'xlink:href="#{prefix}_\1"', body)
    return body.strip("\n")


def compose_svg(figdir, out):
    """One SVG of the whole figure, from the panel SVGs and the composer's own layout record."""
    plan = json.loads((Path(figdir) / f"{COMPOSED}.layout.json").read_text())
    w_mm, h_mm = plan["page_mm"]["width"], plan["page_mm"]["height"]
    letters = plan["letters"]
    parts = [
        '<?xml version="1.0" encoding="utf-8" standalone="no"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w_mm:g}mm" height="{h_mm:g}mm" viewBox="0 0 {w_mm * MM:.6f} {h_mm * MM:.6f}" '
        f'version="1.1">',
        " <defs>",
        '  <style type="text/css">*{stroke-linejoin: round; stroke-linecap: butt}</style>',
        " </defs>",
    ]
    n_text = 0
    for p in plan["panels"]:
        assert p["scale"] == 1.0 and p["clip_mm"] is None and not p["removed_text"], \
            f"panel {p['letter']} is scaled, clipped or edited; this composer places panels as drawn"
        svg = (Path(figdir) / (Path(p["file"]).stem + ".svg")).read_text()
        size = re.search(r'<svg[^>]*\bwidth="([\d.]+)pt" height="([\d.]+)pt"', svg)
        assert size, f"panel {p['letter']}: no size in points"
        assert abs(float(size.group(1)) - p["w_mm"] * MM) < 0.05, f"panel {p['letter']}: width"
        assert abs(float(size.group(2)) - p["h_mm"] * MM) < 0.05, f"panel {p['letter']}: height"
        n_text += svg.count("<text")
        parts.append(f' <g id="panel_{p["letter"]}" '
                     f'transform="translate({p["x_mm"] * MM:.6f} {p["y_mm"] * MM:.6f})">')
        parts.append(_panel_body(svg, p["letter"]))
        parts.append(" </g>")
    parts.append(' <g id="panel_letters">')
    for p in plan["panels"]:
        y = p["letter_baseline_mm"] * MM
        for x_mm, size, s in ((p["letter_x_mm"], letters["size_pt"], p["letter"]),
                              (p["label_x_mm"], letters["label_size_pt"], p["label"])):
            parts.append(f'  <text style="fill: #000000; font: {size:g}px {FONT_STYLE}; '
                         f'text-anchor: start" x="{x_mm * MM:.6f}" y="{y:.6f}">{escape(s)}</text>')
            n_text += 1
    parts += [" </g>", "</svg>", ""]
    Path(out).write_text("\n".join(parts))
    ElementTree.parse(out)                    # well-formed, or this raises
    assert Path(out).read_text().count("<text") == n_text
    return n_text


def words(svg=None, pdf=None):
    """The words of an SVG or a PDF, sorted, for comparing the two."""
    if svg:
        ns = "{http://www.w3.org/2000/svg}"
        texts = ["".join(t.itertext()) for t in ElementTree.parse(svg).iter(f"{ns}text")]
        return sorted(w for t in texts for w in t.split())
    out = subprocess.run(["pdftotext", "-q", str(pdf), "-"], capture_output=True, text=True)
    return sorted(out.stdout.split())


# --------------------------------------------------------------------- provenance

def record(outdir, checks, outputs, test_tail):
    import fig2data as d
    import panel_fig2_strata as b
    from provenance import Provenance

    prov = Provenance(
        BUILD_ID,
        title="CRE-DesignBench: how the benchmark is built and how the experts graded the agent",
        claim=("Thirty-four expert-authored prompts over nine strata (26 design tests, 8 refusal "
               "tests) each ran once through AgenticCRE, and five experts graded every trace on "
               "15 rubric items. The experts passed 85.4% of 1,988 judged marks: 84.7% for "
               "biology, 87.0% for decisions and 80.0% for verification."))
    for s in SCRIPTS:
        prov.script(HERE / s)
    prov.data(d.RUNS, note="the 34 run4b tasks and their strata")
    prov.data(b.TASKS, note="the 37 prompts; panel b's excerpts are asserted verbatim against it")
    prov.data(d.STATS, note="expert panel statistics; the per-item rates and intervals of panel c")
    prov.data(d.RUBRIC, note="the 15 rubric items, their short labels and their hints")
    glyphs = HERE.parent / "assets" / "fig1_glyphs"
    source = (glyphs / "SOURCE.txt").read_text().split("\n")[0]
    for f in ("glyphs.json", "user.png", "orchestrator.png"):
        prov.reused_art(glyphs / f, source=source,
                        note="the author's Figure 1 art, placed unchanged; panel a only")
    for text in checks:
        prov.assertion(text, passed=True)
    prov.assertion("test_fig2.py passes", passed=True, value=test_tail)
    for text in (
        "Panel b colours each stratum, Paul Tol's muted scheme, with the temporal sand darkened "
        "to #C2AE4E. The colours name strata only; every dot is one graded prompt at one size.",
        "Panel c colours each rubric family with agstyle.FAMILY (Okabe-Ito). Biology #0072B2 is "
        "close to the AI/ML Scientist's ink in Figure 1 (#007BC0), and the decisions text "
        "#9E5E81 is close to the Comp Biologist's (#A36185).",
        "Two stratum colours are close to Figure 1's role inks: lineage #117733 to the "
        "Biologist's #008762, false premise #AA4499 to the Comp Biologist's #A36185.",
        "The experts' per-item intervals are the ones stats.json stores (2,000 resamples). The "
        "family and overall intervals use 4,000 resamples, seed 20261005.",
        "Which items apply only to some runs is read from the rubric hints. No field in the "
        "data states it.",
        "Panel a reuses raster and vector glyphs from the author's hand-assembled Figure 1.",
    ):
        prov.caveat(text)
    prov.check_needed("The Figure 2 caption in sections/results.tex does not describe the "
                      "colours or the dot key yet. The author edits the caption.")
    prov.check_needed("FigS_simulated_eval mirrors panel c's rows and does not carry the "
                      "family colours yet.")
    plan = json.loads((Path(outputs["render"]) / f"{COMPOSED}.layout.json").read_text())
    prov.record["status_from_metadata"] = "REAL_DATA"
    prov.record["presentation"] = {
        "composer": "compose_figure.py through assemble.py --only fig2",
        "layout": "fig2_layout.json",
        "colour_scheme": f"AGCRE_FIG2_COLOUR={COLOUR}",
        "font": "Avenir Light",
        "label_pt": 6,
        "panel_letter_pt": plan["letters"]["size_pt"],
        "width_mm": plan["page_mm"]["width"],
        "height_mm": plan["page_mm"]["height"],
        "png_dpi": 300,
        "source_date_epoch": BUILD_EPOCH,
        "pdf_id": "the trailer /ID is a digest of the file's content, set by install_fig2.py",
        "svg": "composed by install_fig2.py from the three panel SVGs; text is live text",
        "output_sha256": {ext: sha256(outputs[ext]) for ext in ("pdf", "svg", "png")},
    }
    return prov.write(outdir, stem=NAME)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dest", help="the figure's folder in a checkout of the paper repository")
    ap.add_argument("--apply", action="store_true", help="copy the four files into --dest")
    ap.add_argument("--keep", help="keep the two renders in this directory")
    a = ap.parse_args()
    if a.apply and not a.dest:
        ap.error("--apply needs --dest")

    env = dict(os.environ, SOURCE_DATE_EPOCH=str(BUILD_EPOCH), AGCRE_FIG2_COLOUR=COLOUR)
    work = Path(a.keep) if a.keep else Path(tempfile.mkdtemp(prefix="fig2_install_"))
    work.mkdir(parents=True, exist_ok=True)
    final = []
    for name in ("render1", "render2"):
        figdir = work / name
        shutil.rmtree(figdir, ignore_errors=True)
        figdir.mkdir(parents=True)
        render(figdir, env)
        out = {"render": figdir}
        out["pdf"] = content_id(figdir / f"{COMPOSED}.pdf", figdir / f"{NAME}.pdf")
        out["png"] = shutil.copyfile(figdir / f"{COMPOSED}.png", figdir / f"{NAME}.png")
        out["svg"] = figdir / f"{NAME}.svg"
        out["n_text"] = compose_svg(figdir, out["svg"])
        final.append(out)
        print(f"  rendered   {name}")

    a1, a2 = final
    checks = []
    for ext in ("pdf", "svg", "png"):
        assert sha256(a1[ext]) == sha256(a2[ext]), f"the two renders differ in the {ext}"
    checks.append("two renders, each in its own processes with SOURCE_DATE_EPOCH fixed, give the "
                  "same PDF, SVG and PNG byte for byte")
    print("  identical  pdf, svg, png across the two renders")

    info = subprocess.run(["pdfinfo", str(a1["pdf"])], capture_output=True, text=True).stdout
    w_pt, h_pt = map(float, re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info).groups())
    assert abs(w_pt - 170 * MM) < 0.5, f"the PDF is {w_pt / MM:.2f} mm wide"
    checks.append(f"the PDF page is {w_pt / MM:.1f} x {h_pt / MM:.1f} mm")
    ws, wp = words(svg=a1["svg"]), words(pdf=a1["pdf"])
    assert ws == wp, f"SVG and PDF words differ: {sorted(set(ws) ^ set(wp))[:8]}"
    checks.append(f"the SVG and the PDF hold the same {len(ws)} words; the SVG has "
                  f"{a1['n_text']} text elements")
    print(f"  words      {len(ws)} in the SVG and in the PDF")

    test = run([sys.executable, "test_fig2.py", str(a1["render"])], env)
    tail = " | ".join(test.strip().splitlines()[-2:])
    print(f"  tests      {tail}")
    checks += [
        "graded prompts per stratum equal the literals P5 C4 L6 T4 X4 Z3 S3 N2 F3, read from the runs file",
        "block totals: 26 design tests and 8 refusal tests",
        "printed pooled rates equal the literals 85.4 (all), 84.7 (biology), 87.0 (decisions), 80.0 (verification)",
        "panel b's PDF holds one dot per graded prompt in its stratum's colour, plus the key's grey dot: 35 dots",
        "nine distinct stratum colours, none equal to a rubric family colour; family text at 4.5:1 contrast or more",
        "every panel-b excerpt is a verbatim substring of its prompt in tasks.jsonl",
    ]
    rec = record(a1["render"], checks, a1, tail)
    dirty = [x["path"] for x in json.loads(rec.read_text())["assets"] if x.get("uncommitted_changes")]
    if dirty:
        print(f"  WARNING    uncommitted changes in: {[Path(x).name for x in dirty]}")

    files = [a1["pdf"], a1["svg"], a1["png"], rec]
    for f in files:
        print(f"  {sha256(f)[:16]}  {Path(f).name}  {Path(f).stat().st_size} bytes")
    if not a.apply:
        print(f"  dry run: nothing copied. Renders are in {work}")
        return
    assert not dirty, "refusing to install from a tree with uncommitted changes"
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for f in files:
        target = dest / Path(f).name
        assert not target.exists() or sha256(target) == sha256(f), \
            f"{target} exists and differs; archive it by hand first"
        shutil.copyfile(f, target)
    print(f"  installed  {len(files)} files into {dest}")


if __name__ == "__main__":
    main()
