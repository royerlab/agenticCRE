# UI dashboard check — terminal capture and demo media

Capture and replay tooling for the redesigned terminal UI (`agenticcre.cli.dashboard`).
The scripts render the dashboard to asciinema casts, then convert those casts to GIF,
MP4, and PNG stills.

These scripts came from the `ui-redesign` worktree, where they were untracked. They are
committed here so the media they produce stays regenerable after that worktree is removed.

## Scripts

| Script | What it does | Needs a GPU |
|--------|--------------|-------------|
| `ui_capture.py` | Renders the dashboard at several terminal widths. `--record` writes `replay.cast`. `--mode live` drives a real agent run; `--mode synthetic` uses a fixture. | Only for `--mode live` |
| `mhb_replay.py` | Replays a finished optimization as a cast, from an `optimization_history.csv` plus a session `tool_calls.jsonl`. | No |
| `mhb_movie.py` | Builds a 4-phase movie (discovery, ISM, candidates, top-3) from a session directory plus an ISM trajectory CSV. `--render` also writes per-phase PNG stills. | No |
| `cast_to_gif.py` | Rasterizes a cast to an animated GIF. Pillow only. | No |
| `cast_to_mp4.py` | Rasterizes a cast to MP4 via the ffmpeg concat demuxer, reusing `cast_to_gif`'s renderer. Falls back from libx264 to mpeg4. | No |
| `run_capture.slurm` | Submits `ui_capture.py` as a GPU job, then converts the cast to GIF. | Yes |

`cast_to_mp4.py` here is **not** the same program as `scripts/utils/cast_to_mp4.py`. That
one uses pyte and moviepy across 383 lines. This one is 68 lines and needs only Pillow and
an `ffmpeg` binary. Both are kept; pick by which dependencies you have.

Third-party imports across the five scripts: `rich`, `PIL`, `matplotlib.font_manager`,
and `agenticcre.cli.{dashboard,theme}`.

## Media (not committed)

The media is heavy and regenerable, so it is not in git. It lives at:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/ui-dashboard-check/outputs/
```

The `analysis/*/outputs/` rule in `.gitignore` excludes that path. Contents, 46 files
totalling 14.81 MB, measured with `find … -printf '%s\n' | awk`:

| Group | Files | Size | Regenerable from |
|-------|-------|------|------------------|
| `.cast` masters | 4 | 6.99 MB | see per-cast table below |
| `.gif` | 4 | 5.26 MB | the matching `.cast`, via `cast_to_gif.py` |
| `.mp4` | 3 | 1.41 MB | the matching `.cast`, via `cast_to_mp4.py` |
| PNG stills | 9 | 0.89 MB | `mhb_movie.py --render`, or a cast frame |
| Width-sweep `.txt` / `.svg` | 20 | 0.10 MB | `ui_capture.py --widths` |
| SLURM job stdout | 2 | 0.14 MB | not regenerable; job records only |
| Inputs, config, job-id dotfiles | 4 | 0.02 MB | copies of inputs, see below |

The GIFs and MP4s are pure derivatives of the casts. Regenerating them costs seconds and
no GPU. The casts are the artifacts worth keeping.

### Per-cast provenance

| Cast | Size | How to regenerate | Cost |
|------|------|-------------------|------|
| `replay.cast` | 4.38 MB | `sbatch run_capture.slurm` (live agent run) | GPU + API |
| `mhb_replay.cast` | 1.38 MB | `python mhb_replay.py` | seconds |
| `mhb_movie.cast` | 1.13 MB | `python mhb_movie.py --render` | seconds |
| `replay_synth.cast` | 0.10 MB | `python ui_capture.py --mode synthetic --record --out <dir>` | seconds |

`replay.cast` is the only one that needs a GPU and a live agent run. Treat it as the
expensive artifact.

## Regeneration inputs

`mhb_movie.py` reads a session directory that **is** tracked:
`examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_random_seed42_log_gap.csv`.

`mhb_replay.py` reads `results/directed_evo_celltypes_16hpf/designs/midbrain_hindbrain_boundary_weighted/optimization_history.csv`,
which is **not** tracked. A copy sits in `outputs/_regen_inputs/optimization_history.csv`
(md5 `660bba3ec27a81593355703d1dfab627`, 15,615 bytes) so the bundle stands alone.

Both scripts hardcode absolute paths into sibling worktrees under
`/hpc/projects/data.science/yangjoon.kim/github_repos/`. Point `--session` and `CSV_PATH`
at the tracked `examples/` copies before rerunning, or the paths will break once those
worktrees are gone.

`outputs/_worktree_config/paths.yaml` is the gitignored `configs/paths.yaml` from the
`ui-redesign` worktree, kept because a missing `paths.yaml` has silently failed headless
runs before.
