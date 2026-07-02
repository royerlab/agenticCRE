# Zebrafish Fluorescence Mockups

This workflow creates fake 24 hpf zebrafish fluorescence microscopy mockups for
manuscript planning and experimental discussion. These images are not experimental
data and should not be used as evidence.

## Scope

Use this workflow when planning expected lightsheet/confocal-style readouts for
agenticCRE-designed reporters. Keep generated PNGs out of git; commit only the
scripts, prompt/specification files, and provenance notes.

Default visual contract:

- 24 hpf lateral embryo.
- Head left, tail right, belly/yolk down.
- Grayscale transmitted-light or brightfield embryo.
- Single green GFP-like fluorescence overlay.
- Tissue-specific signal, not whole-embryo green fill.
- No labels, arrows, watermarks, color bars, or model-drawn scale bars.
- Deterministic unlabeled white scale bar added after generation.

For 24 hpf planning figures, a 200 um scale bar is visually plausible. ZFIN lists
24 hpf/Prim-5 embryo length around 1.9 mm, so 200 um is about 10.5% of embryo
length. Treat the scale bar as approximate unless calibrated against real pixel
size from a microscope acquisition.

## Files

- `scripts/visualization/zebrafish_mockups/tissue_targets.yaml` contains marker and
  localization guidance for tissue-specific prompts.
- `scripts/visualization/zebrafish_mockups/png_scale_bar.py` adds or checks the
  standard bottom-right scale bar in PNG files.
- `scripts/visualization/zebrafish_mockups/validate_mockup_set.py` validates an
  output directory with one subdirectory per tissue.

## Suggested Generation Procedure

1. Inspect local reference images and the current preferred mockups.
2. Select one or more tissue slugs from `tissue_targets.yaml`.
3. Generate one raw PNG per tissue or variant with image generation tooling.
4. Prompt the model to leave the bottom-right background clear and to draw no scale bar.
5. Reject outputs with wrong orientation, generic green fill, cartoon anatomy, or
   signal inconsistent with the requested tissue.
6. Add the scale bar with `png_scale_bar.py`.
7. Save final PNGs under a local or document-bound `imagegen/<tissue>/` directory.
8. Validate the output folder with `validate_mockup_set.py`.

Recommended filename shape:

```text
zebrafish_<stage>_<tissue>_gfp_mockup_v##_brightfield_overlay_scalebar.png
```

Example prompt scaffold:

```text
Use case: scientific-educational
Asset type: fake zebrafish embryo fluorescence microscopy mockup for publication planning
Primary request: create a realistic synthetic microscopy-style image of a 24 hpf zebrafish embryo with GFP-labeled <tissue>.
Subject: single intact 24 hpf zebrafish embryo in lateral view, head left, tail right, belly and yolk down; plausible eye, yolk, somites, trunk, and curved tail.
Fluorescence target: <specific anatomical localization from tissue_targets.yaml>.
Style/medium: restrained grayscale brightfield/transmitted-light embryo with realistic green fluorescence overlay, light-sheet/confocal-like, publication-quality but clearly fake.
Composition/framing: landscape image, embryo fills most of frame, bottom-right background left clear for a scale bar added later.
Constraints: no labels, no arrows, no text, no watermark, no model-drawn scale bar; avoid blue/purple/rainbow colors and cartoon styling.
```

## Commands

Add a scale bar:

```bash
python scripts/visualization/zebrafish_mockups/png_scale_bar.py add \
  raw.png \
  zebrafish_24hpf_heart_gfp_mockup_v01_brightfield_overlay_scalebar.png
```

Check a scale bar:

```bash
python scripts/visualization/zebrafish_mockups/png_scale_bar.py check \
  zebrafish_24hpf_heart_gfp_mockup_v01_brightfield_overlay_scalebar.png
```

Validate a set of generated files:

```bash
python scripts/visualization/zebrafish_mockups/validate_mockup_set.py \
  --root /path/to/imagegen \
  --require-subdirs heart vasculature somites retina neural_crest CNS_neurons pronephros \
  --only-required-subdirs \
  --check-scale-bars
```

## Git Hygiene

Generated mockup PNGs are planning artifacts. Store them locally, in a document
workspace, or under ignored `imagegen/` folders. Do not commit generated mockup
images unless a PI explicitly promotes a final figure asset and records provenance.
