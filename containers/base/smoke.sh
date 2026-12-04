#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -f $1 ]]; then
    printf 'Usage: %s /path/to/agenticcre-base.sif\n' "$0" >&2
    exit 2
fi

image=$(realpath -- "$1")
apptainer=$(command -v apptainer)
session=$(mktemp -d)
trap 'rm -rf -- "$session"' EXIT

container=(env -i "PATH=$PATH" "$apptainer" exec --cleanenv --containall
    --no-mount cwd,hostfs,bind-paths --pwd / --net --network none --env NO_COLOR=1)
cli=/opt/agenticcre/bin/agenticcre

help_output=$("${container[@]}" "$image" "$cli" --help)
grep -q 'Usage:' <<< "$help_output"
version=$("${container[@]}" "$image" "$cli" --version)
grep -q '^AgenticCRE v[0-9]' <<< "$version"
printf '%s\n' "$version"

cat > "$session/smoke_observation_log.jsonl" <<'EOF'
{"step":1,"tool":"add_numbers","success":true,"args_summary":{"a":2,"b":3},"result_summary":"sum=5"}
EOF
"${container[@]}" --bind "$session:/mnt" "$image" "$cli" review /mnt --format csv
grep -Eq '^smoke,1,add_numbers,.*sum=5,' "$session/reasoning_grading.csv"

"${container[@]}" "$image" /opt/agenticcre/bin/python -I -c '
import torch

assert torch.version.cuda is None and torch.version.hip is None, torch.__version__
assert torch.tensor([2, 3], device="cpu").sum().item() == 5
print(f"PyTorch {torch.__version__} CPU tensor check passed")
'
printf 'Offline smoke passed for CLI help, version, synthetic review, and CPU PyTorch.\n'
