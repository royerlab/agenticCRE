#!/usr/bin/env python3
"""Verify all 12 Royerlab-style SI figures against the manuscript's frozen originals.

Usage: python verify.py /path/to/agenticCRE-manuscript
Dependencies: Git, Inkscape, Pillow and PyMuPDF.
"""

import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image
import pymupdf

from render import LABEL_INK


BASELINE = "dd7408221078670d51a6639ac33a4b9b3d937a24"
ACTIVE = {f"SI-{n:02d}" for n in range(1, 10)} | {"SI-X1", "SI-X3", "SI-X4"}
WIDTH_PT = 165.9 * 72 / 25.4
SVG = "{http://www.w3.org/2000/svg}"
AVENIR_FACES = {"Avenir Light": "AvenirLight-Regular", "Avenir": "Avenir-Roman"}
# These are the characters used in the pinned artwork that both Avenir faces lack.
ARIAL_SYMBOLS = frozenset("εβρ→↓↑")
SIZE_TOLERANCE_PT = 0.02


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(element):
    return " ".join("".join(element.itertext()).split())


def text_paint(root, ink=None):
    """Some labels are keyed to scientific series by color."""
    paint_properties = {"fill", "stroke", "opacity", "fill-opacity", "stroke-opacity", "visibility", "display"}
    paints = []
    for element in root.iter():
        if element.tag not in (SVG + "text", SVG + "tspan"):
            continue
        paint = {key: value for key, value in element.attrib.items() if key in paint_properties}
        for field in element.get("style", "").split(";"):
            key, _, value = field.strip().partition(":")
            if key in paint_properties:
                paint[key] = value.strip()
        if ink and paint.get("fill") in ink:
            paint["fill"] = ink[paint["fill"]]
        paints.append(paint)
    return paints


def chart_tree(node):
    """Keep geometry, paint, clipping, drawing order, symbol references and transforms."""
    if node.tag in (SVG + "metadata", SVG + "text", SVG + "tspan"):
        return None
    attrs = dict(node.attrib)
    if node.tag == SVG + "svg":
        attrs.pop("width")
        attrs.pop("height")
    children = [chart_tree(child) for child in node]
    children = tuple(child for child in children if child is not None)
    if node.tag == SVG + "g" and not children:
        # Text alignment may reposition or wrap in a text-only group.
        return None
    return node.tag, attrs, (node.text or "").strip(), children


def ink_boxes(svg, temp_path):
    # Give each text element its own ID on a temporary copy. Matplotlib may place
    # an annotation arrow in its parent group, whose bounds would include the arrow.
    texts = list(svg.iter(SVG + "text"))
    for index, element in enumerate(texts):
        element.set("id", f"verify-label-{index}")
    ET.ElementTree(svg).write(temp_path, encoding="utf-8", xml_declaration=True)
    result = subprocess.run(["inkscape", "--query-all", str(temp_path)], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    boxes = {}
    for line in result.stdout.splitlines():
        if line.startswith("verify-label-"):
            key, x, y, w, h = line.split(",")
            left, top, width, height = map(float, (x, y, w, h))
            index = int(key.rsplit("-", 1)[1])
            require(width > 0 and height > 0, f"empty SVG label {label(texts[index])!r}")
            boxes[index] = pymupdf.Rect(left, top, left + width, top + height)
    require(len(boxes) == len(texts), "Inkscape could not measure every SVG label")
    return boxes


def overlap_fraction(first, second):
    intersection = first & second
    if intersection.width < 0.5 or intersection.height < 0.5:
        return 0.0
    return intersection.get_area() / min(first.get_area(), second.get_area())


def check_collisions(original, revised, labels, temp):
    before = ink_boxes(original, temp / "before.svg")
    after = ink_boxes(revised, temp / "after.svg")
    page_width, page_height = (svg_points(revised.attrib[k]) * 96 / 72 for k in ("width", "height"))
    frame = pymupdf.Rect(-0.1, -0.1, page_width + 0.1, page_height + 0.1)
    clipped = [labels[i] for i, box in after.items() if not frame.contains(box)]
    require(not clipped, f"SVG text extends outside the page: {clipped}")
    conflicts = []
    for first, second in combinations(range(len(labels)), 2):
        old = overlap_fraction(before[first], before[second])
        new = overlap_fraction(after[first], after[second])
        # Compare ink areas rather than nominal font ascenders and descenders.
        if new > 0.20 or (new > 0.12 and new - old > 0.10):
            conflicts.append(f"{labels[first]!r} / {labels[second]!r} ({old:.0%} → {new:.0%})")
    require(not conflicts, "label overlaps: " + ", ".join(conflicts))
    return after


def svg_points(length):
    for unit, scale in (("pt", 1), ("mm", 72 / 25.4), ("in", 72), ("px", 72 / 96)):
        if length.endswith(unit):
            return float(length[:-len(unit)]) * scale
    return float(length) * 72 / 96


def characters(text):
    return Counter(c for c in unicodedata.normalize("NFKC", text) if not c.isspace())


def svg_typography(original, revised, pt_per_unit):
    """Read the original Matplotlib font shorthands and check the revised runs at print size."""
    text_tags = {SVG + "text", SVG + "tspan"}
    before = [n for n in original.iter() if n.tag in text_tags]
    after = [n for n in revised.iter() if n.tag in text_tags]
    require(len(before) == len(after), "SVG text run count changed")
    expected = Counter()
    for old, new in zip(before, after):
        require(old.tag == new.tag and label(old) == label(new), "SVG text runs changed")
        if not old.get("style"):  # MathText wrapper; the child tspan has the font.
            continue
        match = re.search(r"font:\s*(?:300\s+)?([68])px\s+'(Avenir Light|Avenir)'", old.get("style"))
        require(match, f"unknown font in original label {label(old)!r}")
        size, family = int(match[1]), match[2]
        style = dict(field.strip().split(": ", 1) for field in new.get("style", "").split(";") if field.strip())
        first_face = style.get("font-family", "").split(",")[0].strip(" \"'")
        require(first_face == family and style.get("font-weight") == "normal",
                f"expected {family} in {label(new)!r}, found {new.get('style')}")
        font_size = style.get("font-size", "")
        require(font_size.endswith("px") and abs(float(font_size[:-2]) * pt_per_unit - size) <= SIZE_TOLERANCE_PT,
                f"expected {size} pt at print width for {label(new)!r}, found {font_size}")
        for char, count in characters(label(old)).items():
            face = "ArialMT" if char in ARIAL_SYMBOLS else AVENIR_FACES[family]
            expected[face, size, char] += count
    return expected


def check_pdf(path, expected, panels, width, height):
    with pymupdf.open(path) as pdf:
        require(len(pdf) == 1, "expected a single PDF page")
        page = pdf[0]
        require(abs(page.rect.width - width) < 0.08 and abs(page.rect.height - height) < 0.08,
                "PDF page size differs from SVG")
        require(page.get_drawings() and not page.get_images(), "expected vector chart geometry")
        for xref, _, _, basefont, *_ in page.get_fonts():
            face = basefont.split("+")[-1]
            require(face in {*AVENIR_FACES.values(), "ArialMT"} and xref and pdf.extract_font(xref)[3],
                    f"unexpected or unembedded PDF font {basefont}")
        actual = Counter()
        letters = {}
        for block in page.get_text("rawdict", clip=pymupdf.INFINITE_RECT())["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    size = round(span["size"])
                    require(abs(size - span["size"]) <= SIZE_TOLERANCE_PT, f"unexpected PDF size {span['size']}")
                    for glyph in span["chars"]:
                        for char, count in characters(glyph["c"]).items():
                            actual[span["font"], size, char] += count
                        if span["font"] == "AvenirLight-Regular" and size == 8:
                            letters.setdefault(glyph["c"], []).append(pymupdf.Rect(glyph["bbox"]))
        require(actual == expected,
                f"PDF font, size or text mismatch; missing {dict(expected - actual)}, extra {dict(actual - expected)}")
        for char, center in panels:
            require(any(center in box for box in letters.get(char, [])),
                    f"panel {char} is missing its 8 pt Avenir Light letter at the SVG position")
        # MuPDF adds 1 pt of padding around every text bbox for antialiasing.
        margin = 1.1
        bounds = page.rect + (-margin, -margin, margin, margin)
        clipped = [tuple(round(p, 2) for p in box)
                   for kind, box in page.get_bboxlog() if kind == "fill-text"
                   and not bounds.contains(pymupdf.Rect(box))]
        require(not clipped, f"PDF text extends outside the page: {clipped}")


def verify(repo, filename, temp):
    old_svg = ET.fromstring(git(repo, "show", f"{BASELINE}:{filename.as_posix()}"))
    svg_path = repo / filename
    new_svg = ET.parse(svg_path).getroot()
    old_labels = [label(node) for node in old_svg.iter(SVG + "text")]
    labels = [label(node) for node in new_svg.iter(SVG + "text")]
    require(labels == old_labels, "live SVG text, order or scientific symbols changed")
    require(text_paint(old_svg, LABEL_INK) == text_paint(new_svg), "SVG label color or visibility changed")
    require(chart_tree(old_svg) == chart_tree(new_svg), "SVG data geometry, paint or drawing order changed")

    width, height = (svg_points(new_svg.attrib[key]) for key in ("width", "height"))
    require(abs(width - WIDTH_PT) < 0.03, f"expected 165.9 mm, measured {width*25.4/72:.2f} mm")
    _, _, view_width, view_height = map(float, old_svg.attrib["viewBox"].split())
    require(abs(height - width * view_height / view_width) < 0.03, "aspect ratio changed")
    expected = svg_typography(old_svg, new_svg, width / view_width)
    boxes = check_collisions(old_svg, new_svg, labels, temp)
    # Inkscape returns ink boxes in 96 dpi pixels; PDF glyph boxes use 72 dpi points.
    panels = []
    for i, node in enumerate(old_svg.iter(SVG + "text")):
        if re.fullmatch("[a-z]", label(node)) and "8px" in node.get("style", ""):
            box = boxes[i]
            panels.append((label(node), (box.tl + box.br) * (0.5 * 72 / 96)))
    check_pdf(svg_path.with_suffix(".pdf"), expected, panels, width, height)
    with Image.open(svg_path.with_suffix(".png")) as preview:
        require(preview.format == "PNG", "invalid PNG format")
        preview.load()
        for dimension, points in zip(preview.size, (width, height)):
            require(abs(dimension - points * 300 / 72) <= 1.01,
                    f"PNG size {preview.size} differs from the PDF at 300 dpi")
    return len(labels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path)
    repo = parser.parse_args().manuscript.resolve()
    paths = git(repo, "ls-tree", "-r", "--name-only", BASELINE, "supp_figures")
    assets = (Path(name) for name in paths.decode().splitlines())
    files = sorted(p for p in assets if p.suffix == ".svg" and p.stem in ACTIVE)
    require(len(files) == len(ACTIVE) and {f.stem for f in files} == ACTIVE,
            "baseline is missing an active SI figure")
    failures = 0
    with TemporaryDirectory() as directory:
        for filename in files:
            try:
                count = verify(repo, filename, Path(directory))
                print(f"PASS  {filename.stem}: {count} labels")
            except (ValueError, OSError, ET.ParseError, subprocess.CalledProcessError) as error:
                print(f"FAIL  {filename.stem}: {error}")
                failures += 1
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
