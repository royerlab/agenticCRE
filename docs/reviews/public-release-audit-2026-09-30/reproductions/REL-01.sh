audit_dir=$(mktemp -d)
git archive HEAD | tar -x -C "$audit_dir"
python -m pip wheel --no-deps --no-build-isolation "$audit_dir" -w "$audit_dir/wheels"
python - "$audit_dir" <<'CHECK'
import pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(next((root / "wheels").glob("*.whl"))) as wheel:
    wheel.extractall(root / "installed")
sys.path.insert(0, str(root / "installed"))
import agenticcre
print("imported:", agenticcre.__file__)
from agenticcre.skills import list_skills, load_skill
from agenticcre.construct import get_fp_sequence
print(list_skills())
print(len(load_skill("decima")))
print(len(get_fp_sequence("EBFP")))
CHECK
