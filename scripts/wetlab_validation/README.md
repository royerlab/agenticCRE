# Wet-lab validation imaging pipeline

This directory holds the scripts that process wet-lab imaging of reporter
constructs. Each stage is a numbered script. Read the module docstring of a
stage for its method and its limits.

## Inputs that are not distributed

The repository does not contain the imaging data. Stages 01 and later need
inputs that you must supply:

- the raw Leica `.lif` acquisitions (stages 07, 08 and 09) or the raw
  Micro-Manager OME-TIFF tree (stages 01 to 06),
- the curation CSV that stage 00 writes from the wet-lab tracker,
- `manifest.csv`, which stage 01 writes and stages 02 to 06 read,
- `orientation.json`, which stage 04 writes and stages 05 and 06 read.

Stage 00 needs the wet-lab tracker spreadsheet. None of these files ships with
the repository, so you cannot rerun the stages from a clean clone.

## Stages in order

| Stage | Script | Purpose | Environment |
|-------|--------|---------|-------------|
| 00 | `00_curate.py` | Turn the tracker into a curation CSV and an override file. | `viscy` conda environment (as used by `run_pipeline.py`) |
| 01 | `01_probe.py` | Probe the raw tree and write the field-of-view manifest. | Python standard library plus the helpers in this directory |
| 02 | `02_to_zarr.py` | Convert OME-TIFF fields of view to multiscale OME-Zarr. | Needs numpy, tifffile, zarr and iohub |
| 03 | `03_serve.py` | Serve an OME-Zarr store to a browser. | `viscy` environment plus the `neuroglancer` package on `PYTHONPATH` |
| 04 | `04_orient.py` | Propose an orientation transform for each embryo. | Needs numpy, scipy, scikit-image, tifffile, zarr and matplotlib |
| 05 | `05_qc_render.py` | Render QC panels in the oriented frame. | Same packages as stage 04 |
| 06 | `06_quantify.py` | Measure the within-embryo specificity ratio. | `viscy` environment |
| 07 | `07_render_lif.py` | Render Leica `.lif` series to panels. | `viscy` environment; needs `readlif` |
| 08 | `08_specificity.py` | Compute the within-embryo specificity ratio for `.lif` data. | Needs numpy, scipy, scikit-image and `readlif` |
| 09 | `09_render_clean.py` | Render background-subtracted panels and composites. | Needs `readlif`, numpy, scipy and Pillow |

`run_pipeline.py` is one entry point that drives stages 00 and 07 and writes an
index of the output tree. The helpers `_ingest.py`, `_io.py` and `_tracker.py`
support the stages.

I wrote the environment column from the import lines and usage notes in each
script. I did not run the stages.
