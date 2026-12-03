"""Lift the author's cartoon glyphs out of the hand-assembled Figure 1, for Figure 2 panel a.

    python extract_fig1_glyphs.py <Fig_agent_architecture.pdf> [outdir]

The author draws Figure 1 by hand (Illustrator, since 2026-11-07). On 2026-11-08 they asked
that Figure 2 use the same cartoon glyphs, so this script copies them instead of redrawing
them. It writes, into ``assets/fig1_glyphs/``:

  user.png           the user (Figure 1a, top left): the 600 ppi image with its soft mask,
                     pixel for pixel
  orchestrator.png   the orchestrator's face (Figure 1a, in the Orchestrator box): likewise
  glyphs.json        the speech bubble and the report sheet as vector paths in mm, with the
                     author's stroke widths and colours, plus where each came from
  SOURCE.txt         the sha256 of the Figure 1 file the glyphs came from

What is copied, and what is left behind:

* bubble   Figure 1a's "?" bubble: its outline (drawing 19) and tail (35, 44, 45). The "?"
           is text and is not copied, because in Figure 1 the two bubbles stand for the
           clarification and approval gates, and the benchmark ran with both gates off.
* sheet    the report sheet beside the Comp Biologist (Figure 1b): its page (358), two
           rules (403, 404) and the inner box (405). It is pink there, the Comp Biologist's
           colour; Figure 2 recolours it, since a trace belongs to the whole agent.
* arrow    the head (41) and shaft (39) of Figure 1a's dialogue arrow: an open chevron in
           a dark grey 0.6 pt stroke. Figure 2 draws its arrows with that head and stroke.

Each glyph is found by its position and shape, and the script stops if Figure 1 has moved
it, so a new hand edit of Figure 1 cannot hand Figure 2 the wrong art in silence.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import fitz

PT = 72 / 25.4

#: Raster glyphs: name -> (xref, bbox in mm on the Figure 1 page), as measured on 2026-11-08.
RASTERS = {
    "user": (780, (1.4, 10.4, 8.5, 19.5)),
    "orchestrator": (781, (23.6, 10.9, 32.1, 19.3)),
}
#: Vector glyphs: name -> list of (drawing index, expected bbox in mm).
VECTORS = {
    "bubble": [(19, (8.86, 10.84, 12.67, 13.65)), (35, (9.55, 13.5, 11.0, 14.92)),
               (44, (9.55, 13.65, 10.31, 14.92)), (45, (10.31, 13.65, 11.0, 14.92))],
    "sheet": [(358, (137.54, 59.88, 144.22, 67.14)), (403, (138.61, 61.33, 143.15, 61.33)),
              (404, (138.61, 62.78, 143.15, 62.78)), (405, (138.74, 64.09, 143.01, 65.98))],
    # The right-pointing head of Figure 1a's dialogue arrow, and its shaft (one stroke).
    "arrowhead": [(41, (20.11, 14.21, 21.04, 15.63))],
    "arrowshaft": [(39, (8.35, 14.92, 21.21, 14.92))],
}


def close(a, b, tol=0.06):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def mm(r):
    return tuple(round(v / PT, 2) for v in r)


def path_items(drawing, ox, oy):
    """A drawing's items as [op, points...] in mm, relative to the glyph's top-left."""
    out = []
    f = lambda q: [round(q.x / PT - ox, 4), round(q.y / PT - oy, 4)]
    for it in drawing["items"]:
        op = it[0]
        if op == "l":
            out.append(["l", f(it[1]), f(it[2])])
        elif op == "c":
            out.append(["c", f(it[1]), f(it[2]), f(it[3]), f(it[4])])
        elif op == "re":
            r = it[1]
            out.append(["re", f(r.tl), f(r.br)])
        else:
            raise SystemExit(f"unexpected path operator {op!r}")
    return out


def main(src: Path, outdir: Path):
    data = src.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    doc = fitz.open(stream=data, filetype="pdf")
    page = doc[0]
    outdir.mkdir(parents=True, exist_ok=True)
    meta = {"source_sha256": sha, "rasters": {}, "vectors": {}}

    placed = {i["xref"]: fitz.Rect(i["bbox"]) for i in page.get_image_info(xrefs=True)}
    for name, (xref, box) in RASTERS.items():
        assert xref in placed and close(mm(placed[xref]), box), \
            f"{name}: Figure 1 no longer places image {xref} at {box}; re-measure"
        info = doc.extract_image(xref)
        pix = fitz.Pixmap(doc, xref)
        if info.get("smask"):
            pix = fitz.Pixmap(pix, fitz.Pixmap(doc, info["smask"]))
        if pix.colorspace and pix.colorspace.n != 3:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        pix.save(outdir / f"{name}.png")
        r = placed[xref]
        meta["rasters"][name] = {"xref": xref, "bbox_mm": mm(r),
                                 "size_mm": [round(r.width / PT, 3), round(r.height / PT, 3)],
                                 "pixels": [pix.width, pix.height], "alpha": bool(pix.alpha)}

    drawings = page.get_drawings()
    for name, parts in VECTORS.items():
        rects = []
        for idx, box in parts:
            assert close(mm(drawings[idx]["rect"]), box), \
                f"{name}: drawing {idx} moved from {box} to {mm(drawings[idx]['rect'])}"
            rects.append(drawings[idx]["rect"])
        ox = min(r.x0 for r in rects) / PT
        oy = min(r.y0 for r in rects) / PT
        w = max(r.x1 for r in rects) / PT - ox
        h = max(r.y1 for r in rects) / PT - oy
        paths = []
        for idx, _ in parts:
            g = drawings[idx]
            paths.append({"drawing": idx, "type": g["type"],
                          "stroke": g.get("color"), "fill": g.get("fill"),
                          "width_pt": g.get("width"), "items": path_items(g, ox, oy)})
        meta["vectors"][name] = {"size_mm": [round(w, 3), round(h, 3)], "paths": paths}

    (outdir / "glyphs.json").write_text(json.dumps(meta, indent=1) + "\n")
    (outdir / "SOURCE.txt").write_text(
        f"Lifted from {src.name}, sha256 {sha}, by extract_fig1_glyphs.py.\n"
        "Re-run that script after the author edits Figure 1; do not edit these files.\n")
    print(f"wrote {outdir} from {src.name} ({sha[:12]})")


if __name__ == "__main__":
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else \
        Path(__file__).resolve().parent.parent / "assets" / "fig1_glyphs"
    main(src, out)
