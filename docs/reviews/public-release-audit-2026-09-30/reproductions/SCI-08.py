from agenticcre.sdk.tools.atlas_tools import atlas_search, _load_registry, _get_builtin_registry
print(_load_registry()["zebrafish"]["zebrahub"]["timepoints"])
print(_get_builtin_registry()["zebrafish"]["zebrahub"]["timepoints"])
print(atlas_search("zebrafish", timepoint="19hpf"))  # no atlases
print([a["id"] for a in atlas_search("zebrafish", timepoint="18hpf")["atlases"]])
print(atlas_search("zebrafish", timepoint=" 24-34"))  # misses DanioCell
