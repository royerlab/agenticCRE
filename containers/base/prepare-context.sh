#!/usr/bin/env bash
set -euo pipefail
umask 022

if [[ $# -lt 1 || $# -gt 2 ]]; then
    printf 'Usage: %s NEW_CONTEXT [SOURCE_REVISION]\n' "$0" >&2
    exit 2
fi

context=$1
if [[ -e "$context" || -L "$context" ]]; then
    printf 'Build context already exists: %s\n' "$context" >&2
    exit 2
fi

container_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(git -C "$container_dir" rev-parse --show-toplevel)
revision=$(git -C "$repo" rev-parse --verify "${2:-HEAD}^{commit}")
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git -C "$repo" show -s --format=%ct "$revision")

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT
mkdir -- "$build_dir/source" "$build_dir/wheel"

# Keep this source allowlist in step with setup.py and MANIFEST.in.
sources=(
    pyproject.toml setup.py setup.cfg MANIFEST.in README.md
    LICENSE LICENSE.md AUTHORS THIRD_PARTY_NOTICES.md LICENSES
    src/agenticcre
    configs/constructs.yaml
    data/fluorescent_proteins.fa
    data/minimal_promoters.fa
    data/utr_sequences.fa
    data/celltype_tissue_groups_refined.json
    data/celltype_to_task_mapping.json
    data/task_to_celltype_mapping.json
    data/atlases/atlas_registry.json
)
git -C "$repo" -c tar.umask=0022 archive "$revision" -- "${sources[@]}" \
    | tar -x --no-same-owner --same-permissions -C "$build_dir/source"

uv --no-config venv --python 3.11 "$build_dir/venv"
uv --no-config pip install --python "$build_dir/venv/bin/python" \
    --default-index https://pypi.org/simple --only-binary :all: --require-hashes -r - <<'EOF'
setuptools==80.9.0 --hash=sha256:062d34222ad13e0cc312a4c02d73f059e86a4acbfbdea8f8f76b28c99f306922
wheel==0.45.1 --hash=sha256:708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248
EOF
uv --no-config build --python "$build_dir/venv/bin/python" --no-build-isolation \
    --wheel --out-dir "$build_dir/wheel" "$build_dir/source"

wheels=("$build_dir"/wheel/agenticcre-*-py3-none-any.whl)
if [[ ${#wheels[@]} -ne 1 || ! -f "${wheels[0]}" ]]; then
    printf 'Expected exactly one AgenticCRE wheel.\n' >&2
    exit 1
fi

mkdir -m 700 -- "$context"
cp -- "${wheels[0]}" "$container_dir/Dockerfile" \
    "$container_dir/requirements-linux-amd64-py311.txt" "$context/"
cp -- "$container_dir/Dockerfile.dockerignore" "$context/.dockerignore"
printf 'Source revision %s\n' "$revision"
sha256sum -- "$context/$(basename -- "${wheels[0]}")"
