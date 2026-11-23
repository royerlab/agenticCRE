# Regenerating the zebrafish notochord report figure

Run from the root of the agenticCRE checkout at the commit recorded in the paper's provenance file. The CPU build reads the figure inputs in `analysis/notochord-report-si/data/` and the curated campaign records in `analysis/scaffold-campaigns/sequences/`. The renderer writes a single 165.9 × 146 mm PDF with two embedded files, the five-page DanioCell atlas and the five-record FASTA. It also writes those files separately. The editable caption is `notochord-report-caption.tex` alongside the renderer.

```bash
figure_dir=analysis/notochord-report-si
build_dir=$(mktemp -d)
figure_python="$HOME/.conda/envs/litemind_env/bin/python"
"$figure_python" "$figure_dir/render_report.py" --output-dir "$build_dir"
```

The reference environment uses Python 3.9.21, Matplotlib 3.9.4, NumPy 2.0.2, pandas 2.2.3, PyMuPDF 1.25.3 and the Avenir Light and Avenir Roman fonts. The machine record includes the font hashes. Set `figure_python` to an equivalent interpreter on another machine.

## Verify a manuscript copy

Set `reference_pdf` to the figure PDF to check. The verifier compares the single page at 300 dpi, its text and geometry, and the bytes of both embedded files. It records the SHA-256 of the reference and rebuild separately because PDF timestamps and document identifiers can vary. The caption file is tracked separately so that manuscript edits can be distinguished from figure changes.

```bash
reference_pdf=/path/to/manuscript/figure.pdf
"$figure_python" "$figure_dir/record.py" --reference "$reference_pdf" \
    --rebuilt "$build_dir/notochord-report.pdf" --output "$build_dir/notochord-report.provenance.json"
"$figure_python" analysis/manuscript-figs/harness/provenance.py "$build_dir/notochord-report.provenance.json"
```

## Where the predictions came from

The original Zebrahub design run was Slurm job 34667012, session `session_20260703_105455_2e82a7ed`. The figure snapshot retains the logged prompt excerpt, reported candidate scores, named 16 hpf cell-type predictions and sequence identities needed for the plate. The original session FASTA was empty. The extractor reconciles the sequences in the ML prediction report with the curated campaign FASTA. Starts 42 and 777 yield the same 200 bp insert.

With access to the July session archive, run `"$figure_python" "$figure_dir/run_data.py" check` to re-extract the original values and compare the projection and source-file hashes with `data/notochord_run.json`.

The independent DanioCell forward pass used the same five inserts and July reporter input. The frozen CSV contains 5,235 predictions (five inserts × 1,047 model outputs). `data/daniocell_provenance.json` identifies the checkpoint, scaffold and GPU job 38332285. It also records agreement with 60 archived target and background control values. Replaying that step requires the archived inputs and a GPU. On the lab cluster, run the following inside a GPU allocation to produce a separate comparison copy.

```bash
source scripts/activate_grelu.sh
python "$figure_dir/rescore_heads.py" --output "$build_dir/replayed-daniocell"
```
