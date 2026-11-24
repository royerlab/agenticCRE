from agenticcre.paths import load_manifest
for name, rec in load_manifest()["artifacts"].items():
    src = rec.get("source", {})
    if src.get("type") == "zenodo" and src.get("doi") == "TBD":
        print(name, src)

