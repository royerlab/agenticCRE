"""Typeset the active supplementary plates from the manuscript's pinned, editable SVGs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from xml.sax.saxutils import quoteattr

from lxml import etree
from pypdf import PdfWriter

import layout_architecture
import layout_evaluation

# This is the manuscript revision that contains the final scientific artwork.
BASE = "dd7408221078670d51a6639ac33a4b9b3d937a24"
WIDTH_MM = 165.9
SVG = "{http://www.w3.org/2000/svg}"
FONT = "Avenir Light"
ROMAN = "Avenir"
FONT_SIZE = re.compile(r"(\d+(?:\.\d+)?)px")
DPI = 300
# Darker ink variants of bright data colours for short labels on white paper.
# Points, lines, swatches and the text inside filled bars retain their colours.
LABEL_INK = {
    "#e69f00": "#875d00",
    "#56b4e9": "#337699",
    "#d55e00": "#b44e00",
    "#cc79a7": "#995477",
}
ARCHITECTURE = {"SI-01", "SI-02", "SI-03", "SI-04", "SI-05", "SI-06"}


def git_blob(repo, path):
    return subprocess.check_output(["git", "-C", repo, "show", f"{BASE}:{path}"])


def plates(repo):
    source = git_blob(repo, "sections/supplementary.tex").decode()
    source = re.sub(r"\\begin\{comment\}.*?\\end\{comment\}", "", source, flags=re.S)
    source = re.sub(r"(?m)^\s*%.*$", "", source)
    return [Path(stem) for stem in re.findall(
        r"\\includegraphics\[width=\\textwidth\]\{(supp_figures/[^}]+)\}", source
    )]


def restyle(content, stem):
    root = etree.fromstring(content)
    _, _, width, height = map(float, root.get("viewBox").split())
    root.set("width", f"{WIDTH_MM}mm")
    root.set("height", f"{WIDTH_MM * height / width:.7f}mm")
    pt_per_unit = WIDTH_MM * 72 / (25.4 * width)

    layout = layout_architecture if stem in ARCHITECTURE else layout_evaluation
    for node in root.iter(f"{SVG}text", f"{SVG}tspan"):
        css = dict(field.strip().split(": ", 1) for field in node.get("style", "").split(";") if field.strip())
        if "font" not in css:  # MathText puts the fonts on the individual runs.
            continue
        old = css.pop("font")
        old_size = float(FONT_SIZE.search(old).group(1))
        label = "".join(node.itertext())
        # The source uses Avenir Roman for a small set of emphasized labels.
        # Light is a separate font family, with its own regular face.
        family = re.search(r"'([^']+)'", old).group(1)
        if family not in (FONT, ROMAN) or old_size not in (6, 8):
            raise ValueError(f"Unexpected original type on {stem}: {old}")
        layout.adjust(stem, node, label)
        if css.get("fill") in LABEL_INK:
            css["fill"] = LABEL_INK[css["fill"]]
        css.update({
            "font-family": f"'{family}', Arial, sans-serif",
            "font-weight": "normal",
            "font-size": f"{old_size / pt_per_unit:.5f}px",
        })
        node.set("style", "; ".join(f"{key}: {value}" for key, value in css.items()))
        # These five MathText runs contain ordinary text with per-glyph offsets
        # measured at the source scale. Let the face at print size set its advances.
        if node.tag == f"{SVG}tspan" and node.get("x"):
            node.set("x", node.get("x").split()[0])
    # Serializing the entire DOM folds thousands of original path coordinates
    # onto new lines. Replace only the opening text tags and page dimensions so
    # reviewers see the artwork changes in the manuscript diff.
    nodes = iter(root.iter(f"{SVG}text", f"{SVG}tspan"))

    def text_tag(match):
        node = next(nodes)
        name = etree.QName(node).localname
        if name != match[1]:
            raise ValueError("SVG text nodes and original markup differ")
        attributes = "".join(f" {k}={quoteattr(v)}" for k, v in node.attrib.items())
        return f"<{name}{attributes}>"

    def page_tag(match):
        return re.sub(r'(width|height)="[^"]*"', lambda m: f'{m[1]}="{root.get(m[1])}"', match[0])

    xml = re.sub(r"<svg\s[^>]+>", page_tag, content.decode(), count=1)
    return re.sub(r"<(text|tspan)\b[^>]*>", text_tag, xml).encode()


def digest(content):
    return hashlib.sha256(content).hexdigest()


def render(repo, stem, stage, renderer):
    source = git_blob(repo, stem.with_suffix(".svg"))
    path = stage / stem
    path.parent.mkdir(parents=True, exist_ok=True)
    svg, pdf, png = [path.with_suffix(ext) for ext in (".svg", ".pdf", ".png")]
    svg.write_bytes(restyle(source, stem.name))
    subprocess.run(["inkscape", str(svg), f"--export-filename={pdf}", "--export-area-page"], check=True)
    # Older Cairo versions always write the wall-clock time to the PDF.
    writer = PdfWriter(clone_from=str(pdf))
    writer.metadata = {k: v for k, v in writer.metadata.items() if k not in ("/CreationDate", "/ModDate")}
    clean_pdf = path.with_suffix(".normalized.pdf")
    writer.write(str(clean_pdf))
    writer.close()
    clean_pdf.replace(pdf)
    subprocess.run(["pdftocairo", "-png", "-r", str(DPI), "-singlefile", pdf, path], check=True)
    record = json.loads(git_blob(repo, stem.with_suffix(".provenance.json")))
    record["presentation"] = {
        "source_revision": BASE,
        "source_svg": str(stem.with_suffix(".svg")),
        "source_sha256": digest(source),
        "script": "royerlab/agenticCRE:analysis/manuscript-si-royer/render.py",
        "code_sha256": {
            name: digest(Path(__file__).with_name(name).read_bytes())
            for name in ("render.py", "layout_architecture.py", "layout_evaluation.py")
        },
        "font": FONT,
        "emphasis_font": "Avenir Roman",
        "label_pt": 6,
        "panel_letter_pt": 8,
        "width_mm": WIDTH_MM,
        "png_dpi": DPI,
        "pdf_renderer": renderer,
        "output_sha256": {p.suffix[1:]: digest(p.read_bytes()) for p in (svg, pdf, png)},
    }
    metadata = path.with_suffix(".provenance.json")
    metadata.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    print(stem.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="local agenticCRE-paper Git checkout")
    parser.add_argument("--output", type=Path, required=True, help="root to receive supp_figures/")
    parser.add_argument("--figure", action="append", help="render only this asset, e.g. SI-01")
    args = parser.parse_args()
    items = plates(args.manuscript)
    if len(items) != 12 or len(set(items)) != 12:
        parser.error("expected 12 distinct active SI figure includes at the source revision")
    if args.figure:
        if set(args.figure) - {p.name for p in items}:
            parser.error("unknown or unpublished figure")
        items = [p for p in items if p.name in args.figure]
    for family, postscript_name in ((FONT, "AvenirLight-Regular"), (ROMAN, "Avenir-Roman")):
        match = subprocess.check_output(["fc-match", "-f", "%{postscriptname}", family], text=True)
        if match != postscript_name:
            parser.error(f"{family} requires {postscript_name} (fontconfig found {match})")
    renderer = subprocess.check_output(["inkscape", "--version"], text=True).strip()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".royer-si-", dir=args.output) as directory:
        stage = Path(directory)
        for item in items:
            render(args.manuscript, item, stage, renderer)
        # Publish after every export succeeds. Readers always see complete files.
        # The sidecar with all three artifact checksums is installed last.
        for item in items:
            target = args.output / item
            target.parent.mkdir(parents=True, exist_ok=True)
            for suffix in (".svg", ".pdf", ".png", ".provenance.json"):
                (stage / item).with_suffix(suffix).replace(target.with_suffix(suffix))


if __name__ == "__main__":
    main()
