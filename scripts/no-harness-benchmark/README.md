# No-Harness Baseline Matrix Runner

Runs `{harness on/off} × {model}` over one fixed design task and writes
comparable per-condition artifacts. No scoring (see the spec for the
separate eval). Design:
`docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md`.

## Env
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-no-harness-baseline
source scripts/activate_grelu.sh   # module + conda + PYTHONPATH shadow (this worktree's src)
```
Pass the proxy config via CLI args (preferred) so it is applied only to
non-Claude conditions. The runner **scrubs** `ANTHROPIC_BASE_URL` /
`ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_SMALL_FAST_MODEL` / `ANTHROPIC_MODEL` from
its own environment at startup, so a Claude-native condition can never
accidentally route through the proxy even if you have those vars exported.

## Run
```bash
# Claude harness on/off only (v1 validated path):
python scripts/no-harness-benchmark/run_matrix.py \
  --task "Design an enhancer specific to myotome at 16hpf in zebrafish." \
  --models claude-opus-4-8 --harness on,off --out results/no-harness/run1

# Add baseline-only non-Claude arms (harness-on for non-Opus is auto-skipped;
# non-Claude requires --proxy-url/--proxy-token):
python scripts/no-harness-benchmark/run_matrix.py \
  --task @my_task.txt --models claude-opus-4-8,gpt-5,gemini-2.5-pro \
  --harness on,off --out results/no-harness/run2 \
  --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything

# Inspect the matrix without running (writes a 'planned' manifest):
python scripts/no-harness-benchmark/run_matrix.py --task "..." \
  --models claude-opus-4-8,gpt-5 --harness on,off --out /tmp/x --dry-run \
  --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything
```

Artifacts per condition: `<out>/<id>/{final_text.txt, design_result.json,
run_meta.json, error.txt?}` + session log dir; index in
`<out>/manifest.{json,csv}`. The manifest rows and `run_meta.json` never contain
the auth token (only `auth_token_present`); the stderr tail (on failure) lives in
`run_meta.json`, not the manifest.

Rules enforced by the runner:
- harness-on is allowed only for `claude-opus-4-8` (the production Opus harness);
  any other model + harness-on is skipped and logged.
- non-Claude models require proxy config, else they are skipped and logged.

Available registry keys: `claude-opus-4-8`, `gpt-5`, `gemini-2.5-pro`, `qwen`.
